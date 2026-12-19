"""Bounded page-level parallelism. Only the parent touches SQLite."""

import multiprocessing as mp
import os
from collections import deque
from concurrent.futures import ProcessPoolExecutor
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

    def fill(self, pool, limit):
        while self.submitted < self.total and len(self.jobs) < limit:
            self.jobs.append(
                pool.submit(read_page, self.path, self.signature, self.submitted)
            )
            self.submitted += 1

    def next_page(self, pool, limit):
        result = self.jobs.popleft().result()
        self.fill(pool, limit)
        return result

    def cancel(self):
        for job in self.jobs:
            job.cancel()


def plans(db, paths, workers, check):
    """Look ahead across short documents without buffering whole large files."""
    limit = workers * 2
    queue = deque()
    offset = 0
    pool = ProcessPoolExecutor(max_workers=workers, mp_context=mp.get_context("spawn"))
    try:
        while offset < len(paths) or queue:
            budget = limit - sum(
                max(1, len(p.jobs)) if isinstance(p, Plan) else 1 for p in queue
            )
            while offset < len(paths) and budget > 0:
                check()
                path = paths[offset][0]
                offset += 1
                try:
                    signature = stamp(path)
                    cached = db.execute(
                        "select doc from originals where path=? and stamp=?",
                        (str(path), signature),
                    ).fetchone()
                    key = cached[0] if cached else digest(path)
                    known = db.execute(
                        "select 1 from documents where id=?", (key,)
                    ).fetchone()
                    plan = Plan(path, signature, key, 0)
                    if not known and not any(
                        isinstance(p, Plan) and p.key == key for p in queue
                    ):
                        with pdf.open(path) as doc:
                            if doc.needs_pass or not doc.is_pdf or not len(doc):
                                raise ValueError(
                                    "PDF leer, ungültig oder passwortgeschützt"
                                )
                            plan.total = len(doc)
                        if plan.total > 1 or len(paths) > 1:
                            plan.fill(pool, budget)
                    queue.append(plan)
                    budget -= max(1, len(plan.jobs))
                except Exception as exc:
                    queue.append(exc)
                    budget -= 1
            plan = queue.popleft()
            try:
                yield plan, pool, limit
            finally:
                if isinstance(plan, Plan):
                    plan.cancel()
    finally:
        pool.shutdown(wait=True, cancel_futures=True)
