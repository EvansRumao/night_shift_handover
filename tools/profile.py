"""Find the wrong dictionary line.  python tools/profile.py data/kpi_5min.csv"""
import csv, os, sys
from collections import defaultdict

path = sys.argv[1]
num = defaultdict(list)
text = defaultdict(set)
empty = defaultdict(int)
vendors = {}  # the KPI file has no vendor column, so take it from cells.csv
cells = os.path.join(os.path.dirname(path), "cells.csv")
if os.path.exists(cells):
    with open(cells, newline="", encoding="utf-8-sig") as f:
        vendors = {c["cell_id"]: c["vendor"] for c in csv.DictReader(f)}
with open(path, newline="", encoding="utf-8-sig") as f:
    r = csv.DictReader(f)
    vcol = next((h for h in r.fieldnames if h.lower() == "vendor"), None)
    for n, row in enumerate(r):
        if n < 3:
            print(row)
        v = row.get(vcol) or vendors.get(row.get("cell_id"), "all")
        for k, x in row.items():
            if x in ("", None):
                empty[(k, v)] += 1
                continue
            try:
                num[(k, v)].append(float(x))
            except ValueError:
                if len(text[(k, v)]) < 4:
                    text[(k, v)].add(x)
print("\ncolumn / vendor : min  median  max  (count)")
for key in sorted(k for k in num if num[k]):
    a = sorted(num[key])
    print(f"{key[0]:20} {key[1]:8} {a[0]:>16g} {a[len(a)//2]:>16g} {a[-1]:>16g}  ({len(a)})")
print("\ntext samples:", {f"{k}/{v}": sorted(s) for (k, v), s in sorted(text.items())})
print("\nempty values:", {f"{k}/{v}": c for (k, v), c in sorted(empty.items())})