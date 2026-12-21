"""Manual import telemetry. No PDF names, paths or contents leave the importer."""

import math
import os
import platform
from time import monotonic

from updates import VERSION


def duration(seconds):
    h, rest = divmod(math.ceil(seconds), 3600)
    m, s = divmod(rest, 60)
    return f"{h:d}:{m:02d}:{s:02d}" if h else f"{m:02d}:{s:02d}"


def cpu_seconds():
    usage = os.times()
    return usage.user + usage.system + usage.children_user + usage.children_system


class Metrics:
    def __init__(self, emit=lambda percent, eta: None, clock=monotonic):
        self.emit = emit
        self.clock = clock
        self.started = clock()
        self.cpu_start = cpu_seconds()
        self.ready = None
        self.report = ""
        self.samples = []
        self.reviews = []
        self.pending_reviews = []
        self.current = []
        self.completed = 0
        self.last = None
        self.total = 0
        self.files = 0
        self.workers = 0
        self.processes = set()
        self.file_weight = 0
        self.keep = True

    def begin(self, weights, workers, keep):
        self.total = sum(weights)
        self.files = len(weights)
        self.ready = self.clock()
        self.workers = workers
        self.keep = keep
        self.emit(0, None)

    def start_file(self, weight):
        self.file_weight = weight
        self.file_start = self.clock()

    def page(self, method, elapsed, pid, review=("", "", "")):
        self.pending_reviews.append(tuple(bool(x) for x in review))
        self.current.append((method, elapsed))
        self.processes.add(pid)
        self.update(self.completed + len(self.current))

    def update(self, done):
        if not self.total or not done:
            return
        now = self.clock()
        elapsed = now - self.ready
        percent = min(99, int(done * 100 / self.total))
        left = max(0, self.total - done)
        current_left = (
            max(0, self.file_weight - len(self.current)) if self.current else 0
        )
        # The current document may be a scan after a run of digital PDFs.
        remaining = None
        if elapsed >= 0.5:
            seconds = (left - current_left) * elapsed / done
            if current_left:
                seconds += current_left * (now - self.file_start) / len(self.current)
            remaining = max(0, round(seconds))
        state = (percent, remaining)
        if self.last != state:
            self.emit(*state)
            self.last = state

    def finish_file(self, weight, added):
        if added:
            self.samples.extend(self.current)
            self.reviews.extend(self.pending_reviews)
        self.pending_reviews.clear()
        self.current.clear()
        self.completed += weight
        self.update(self.completed)

    def finish(self, status, added, duplicates, errors, cancelled=False):
        end = self.clock()
        elapsed = end - self.started
        if not cancelled and self.total:
            self.emit(100, 0)
        n = len(self.samples)
        system = platform.system()
        system_version = platform.mac_ver()[0] or platform.release()
        lines = [
            f"Kambium {VERSION} · {status}",
            f"{system} {system_version} · {platform.machine()} · {os.cpu_count()} logische Kerne",
            f"Prozesse   Limit {self.workers} · {len(self.processes)} an Seiten beteiligt",
            "Ablage   " + ("Kopie" if self.keep else "Verknüpfung"),
            "",
            f"Gesamtdauer   {elapsed:.2f} s",
            f"Davon Vorbereitung   {(self.ready if self.ready is not None else end) - self.started:.2f} s",
            f"PDFs   {self.files} gefunden · {added} neu/aktualisiert · {duplicates} identisch",
            f"Fehler   {errors}",
            f"Indexierte Seiten   {n}",
        ]
        cpu = max(0, cpu_seconds() - self.cpu_start)
        if elapsed > 0:
            lines.append(
                f"CPU-Zeit   {cpu:.2f} s · Ø {cpu / elapsed:.2f} ausgelastete Kerne"
            )
        if n and elapsed > 0:
            lines.append(
                f"Durchsatz   {n * 60 / elapsed:.1f} Seiten/min · {elapsed / n:.3f} s/Seite"
            )
        lines += [
            "",
            "Qualitätsprüfung",
            f"Seiten mit Warnung   {sum(x[0] for x in self.reviews)}",
            f"Stift oder Stempel   {sum(x[1] for x in self.reviews)} Seiten · {sum(x[2] for x in self.reviews)} Vorschläge",
            "",
            "Extraktionszeiten pro Seite",
        ]
        for code, name in [
            ("PDF", "Digital"),
            ("OCR", "OCR"),
            ("PDF + OCR", "Digital mit Grafik-OCR"),
        ]:
            times = sorted(t for m, t in self.samples if m == code)
            line = f"{name}   {len(times)} Seiten"
            if times:
                line += f" · Ø {sum(times) / len(times):.3f} s · P95 {times[math.ceil(0.95 * len(times)) - 1]:.3f} s · max. {times[-1]:.3f} s"
            lines.append(line)
        lines += [
            "",
            "P95 bedeutet, dass 95 % der Seiten höchstens so lange brauchten.",
            "Die CPU-Zeit umfasst die App und beendete Hilfsprozesse.",
            "Durchsatz und Seitenzahlen zählen nur vollständig übernommene PDFs.",
        ]
        self.report = "\n".join(lines)
