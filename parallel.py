"""Bounded page-level parallelism. Only the parent touches SQLite."""

import multiprocessing as mp
import os
from collections import deque
from concurrent.futures import FIRST_COMPLETED, ProcessPoolExecutor, wait
from dataclasses import dataclass, field
from pathlib import Path
from time import monotonic

from library import digest, extract, pdf
from structure import stamp


def worker_count():
    cores = os.cpu_count() or 2
    return min(8, max(1, cores - 2))


# Each spawned interpreter owns a single open document. Never share MuPDF
# objects between processes or pass open handles through the queue.
_cached = None
_identity = None


def read_page(path, signature, number):
    global _cached, _identity
    if (path, signature) != _identity:
        _identity = None
        if _cached is not None:
            _cached.close()
            _cached = None
        _cached = pdf.open(path)
        _identity = path, signature
    start = monotonic()
    result = extract(_cached[number])
    return (*result, monotonic() - start, os.getpid())


@dataclass
class Plan:
    path: Path
    signature: str
    key: str
    total: int
    jobs: deque = field(default_factory=deque)
    submitted: int = 0
    bytes_per_page: float = 0

    def cancel(self):
        for job in self.jobs:
            job.cancel()


def prepare(db, path, queue):
    signature = stamp(path)
    cached = db.execute(
        "select doc from originals where path=? and stamp=?",
        (str(path), signature),
    ).fetchone()
    key = cached[0] if cached else digest(path)
    known = db.execute("select 1 from documents where id=?", (key,)).fetchone()
    plan = Plan(path, signature, key, 0)
    if not known and not any(isinstance(p, Plan) and p.key == key for p in queue):
        with pdf.open(path) as doc:
            if doc.needs_pass or not doc.is_pdf or not len(doc):
                raise ValueError("PDF leer, ungültig oder passwortgeschützt")
            plan.total = len(doc)
        plan.bytes_per_page = path.stat().st_size / plan.total
    return plan


class Scheduler:
    """Keep workers busy while the writer waits for an earlier page."""

    def __init__(self, db, paths, pool, workers, check):
        self.db = db
        self.paths = paths
        self.pool = pool
        self.workers = workers
        self.check = check
        self.offset = 0
        self.queue = deque()
        self.pending = set()

    def refill(self):
        self.check()
        self.pending = {job for job in self.pending if not job.done()}
        slots = 2 * self.workers - len(self.pending)
        if slots <= 0 and self.queue:
            return
        # Cap retained results even when the first page takes several seconds.
        buffered = sum(len(p.jobs) for p in self.queue if isinstance(p, Plan))
        budget = 16 * self.workers - buffered
        if budget <= 0:
            return
        available = sum(
            p.total - p.submitted for p in self.queue if isinstance(p, Plan)
        )
        while (
            available < 4 * self.workers
            and self.offset < len(self.paths)
            and len(self.queue) < 16 * self.workers
        ):
            self.check()
            path = self.paths[self.offset][0]
            self.offset += 1
            try:
                plan = prepare(self.db, path, self.queue)
            except Exception as exc:  # noqa: BLE001 - report each PDF error in source order
                self.queue.append(exc)
            else:
                self.queue.append(plan)
                available += plan.total
                if len(self.paths) == 1 and plan.total == 1:
                    plan.total = 0
                    return

        # Give the writer's document precedence, then start likely scans early.
        # Reserve room for the oldest remaining page to prevent starvation.
        candidates = [
            p for p in self.queue if isinstance(p, Plan) and p.submitted < p.total
        ]
        if not candidates:
            return
        first = candidates[0]
        candidates.sort(key=lambda p: (p is first, p.bytes_per_page), reverse=True)
        slots = min(slots, budget)
        for plan in candidates:
            while slots and plan.submitted < plan.total:
                job = self.pool.submit(
                    read_page, plan.path, plan.signature, plan.submitted
                )
                plan.jobs.append(job)
                self.pending.add(job)
                plan.submitted += 1
                slots -= 1
            if not slots:
                break

    def next_page(self, plan):
        while not plan.jobs or not plan.jobs[0].done():
            self.refill()
            if plan.jobs and plan.jobs[0].done():
                break
            wait(self.pending, timeout=0.15, return_when=FIRST_COMPLETED)
        result = plan.jobs.popleft().result()
        self.refill()
        return result


def plans(db, paths, workers, check):
    pool = ProcessPoolExecutor(max_workers=workers, mp_context=mp.get_context("spawn"))
    scheduler = Scheduler(db, paths, pool, workers, check)
    try:
        while scheduler.offset < len(paths) or scheduler.queue:
            scheduler.refill()
            plan = scheduler.queue[0]
            try:
                yield plan, scheduler
            finally:
                scheduler.queue.popleft()
                if isinstance(plan, Plan):
                    plan.cancel()
    finally:
        pool.shutdown(wait=True, cancel_futures=True)
