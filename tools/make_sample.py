"""Made-up data for testing only.  python tools/make_sample.py sample"""
import csv, math, os, random, sys
from datetime import datetime, timedelta, timezone

random.seed(7)
out = sys.argv[1] if len(sys.argv) > 1 else "sample"
os.makedirs(out, exist_ok=True)
T0 = datetime(2026, 12, 12, tzinfo=timezone.utc)
ts = lambda i: (T0 + timedelta(minutes=5 * i)).strftime("%Y-%m-%dT%H:%M:%SZ")
sites = [f"MH{4400 + i}" for i in range(160)]
down = {}
def off(site, cell, a, b):
    for i in range(a, b):
        down[(f"{site}-{cell}", i)] = True
for c in (1, 2, 3): off("MH4401", c, 320, 340)          # unplanned, whole site
off("MH4402", 1, 100, 108); off("MH4402", 2, 104, 112)  # overlap = one incident
off("MH4403", 1, 400, 412)                              # planned
off("MH4404", 1, 200, 201)                              # single interval: not an incident
asleep = {"MH4410-2": (400, 460), "MH4420-1": (430, 500)}

rows = []
for s, site in enumerate(sites):
    for c in (1, 2, 3):
        cell, counter = f"{site}-{c}", random.randrange(10**9)
        for i in range(576):
            load = 0.55 - 0.45 * math.cos(2 * math.pi * (i % 288 - 36) / 288)
            vol = int(load * 3e8 * random.uniform(.8, 1.2))
            is_down = (cell, i) in down
            a = asleep.get(cell)
            if is_down or (a and a[0] <= i < a[1]): vol = 0
            if random.random() < 0.0002: counter = 0
            counter += vol
            if random.random() < 0.002: continue          # missing row
            prb = "" if random.random() < 0.01 else 0 if vol == 0 else round(load * 70 / (100 if s % 3 == 2 else 1), 4)
            arrive = i + (random.randrange(1, 24) if random.random() < 0.03 else 0)
            row = [ts(i), cell, counter, 0 if is_down else 300, prb]
            rows.append((arrive, random.random(), row))
            if random.random() < 0.01:
                rows.append((arrive + 1, random.random(), row))
rows.sort()
with open(f"{out}/kpi_5min.csv", "w", newline="") as f:
    w = csv.writer(f)
    w.writerow(["ts", "cell_id", "dl_bytes_total", "avail_sec", "prb_util", "ingest_seq"])
    for n, (_, _, r) in enumerate(rows):
        w.writerow(r + [n + 1])
ist = lambda i: (T0 + timedelta(minutes=5 * i + 330)).strftime("%Y-%m-%d %H:%M")
with open(f"{out}/maintenance.csv", "w", newline="") as f:
    csv.writer(f).writerows([["ticket", "site_id", "start_ist", "end_ist"], ["CHG-1", "MH4403", ist(396), ist(420)]])
with open(f"{out}/cells.csv", "w", newline="") as f:
    w = csv.writer(f)
    w.writerow(["cell_id", "vendor", "decommissioned_at"])
    for s, site in enumerate(sites):
        for c in (1, 2, 3):
            w.writerow([f"{site}-{c}", ["ALPHA", "BRAVO", "CHARLIE"][s % 3], ""])
print(len(rows), "rows written to", out)
