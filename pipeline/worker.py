"""One worker: owns a set of sites. Dedupes late/duplicate rows (R1, R2) and
computes traffic (R3) as soon as an interval can no longer change."""
import heapq
from . import config as C


def to_float(s):
    try:
        return float(s)
    except ValueError:
        return None


class Worker:
    def __init__(self, idx):
        self.idx = idx           # column positions: dict
        self.pending = {}        # (time, cell) -> (seq, bytes, avail, prb, vendor)
        self.heap = []
        self.newest = 0
        self.prev = {}           # cell -> (time, counter)
        self.cells = {}          # cell -> {"vendor", "rows": [(t, vol, gap, avail, prb)]}
        self.stats = {"rows": 0, "duplicates": 0, "bad_rows": 0, "too_late": 0, "restarts": 0}
        self.done_until = 0

    def feed(self, lines):
        ix = self.idx
        for line in lines:
            self.stats["rows"] += 1
            f = line.rstrip("\r\n").split(",")
            try:
                cell = f[ix["cell"]].strip()
                t = C.parse_time(f[ix["time"]])
                t -= t % C.INTERVAL
                seq = int(f[ix["seq"]])
                row = (seq, to_float(f[ix["bytes"]]), to_float(f[ix["avail"]]),
                       to_float(f[ix["prb"]]) if ix["prb"] is not None else None,
                       f[ix["vendor"]].strip() if ix["vendor"] is not None else "")
            except (ValueError, IndexError):
                self.stats["bad_rows"] += 1
                continue
            key = (t, cell)
            old = self.pending.get(key)
            if old:
                self.stats["duplicates"] += 1
                if seq > old[0]:
                    self.pending[key] = row
            elif t < self.done_until:
                self.stats["too_late"] += 1
            else:
                self.pending[key] = row
                heapq.heappush(self.heap, key)
                self.newest = max(self.newest, t)
        self.flush(self.newest - C.LATENESS)

    def flush(self, until):
        """Finalise, in time order, everything older than `until`."""
        while self.heap and self.heap[0][0] < until:
            key = heapq.heappop(self.heap)
            self.finalise(key, self.pending.pop(key))
        self.done_until = max(self.done_until, until)

    def finalise(self, key, row):
        t, cell = key
        _, counter, avail, prb, vendor = row
        vol, gap = None, 1
        if counter is not None:
            if cell not in self.prev:
                vol = 0.0
            else:
                pt, pc = self.prev[cell]
                gap = max(1, (t - pt) // C.INTERVAL)
                if counter < pc:
                    vol = counter
                    self.stats["restarts"] += 1
                else:
                    vol = counter - pc
            self.prev[cell] = (t, counter)
        c = self.cells.setdefault(cell, {"vendor": vendor, "rows": []})
        c["rows"].append((t, vol, gap, avail, prb))

    def finish(self):
        self.flush(float("inf"))
        return {"cells": self.cells, "stats": self.stats}


def run(idx, inbox, outbox):
    w = Worker(idx)
    while True:
        batch = inbox.get()
        if batch is None:
            break
        w.feed(batch)
    outbox.put(w.finish())
