"""Incidents (R4-R6), sleeping cells (our method), PRB (R7) and the console data."""
from statistics import median
from . import config as C

DAY = 86400 // C.INTERVAL


def down_runs(rows, decom):
    """Runs of consecutive down intervals as (start, end_exclusive).
    A missing row breaks the run: it is not 'down' (R4)."""
    runs, start, last = [], None, None
    for t, _, _, avail, _ in rows:
        down = avail == 0 and not (decom is not None and t >= decom)
        if down and start is not None and t == last + C.INTERVAL:
            last = t
            continue
        if start is not None:
            runs.append((start, last + C.INTERVAL))
            start = None
        if down:
            start = last = t
    if start is not None:
        runs.append((start, last + C.INTERVAL))
    return [(a, b) for a, b in runs if (b - a) // C.INTERVAL >= C.MIN_DOWN_RUN]


def incidents(cells, windows, decom):
    by_site = {}
    for cell, c in cells.items():
        for a, b in down_runs(c["rows"], decom.get(cell)):
            by_site.setdefault(C.site_of(cell), []).append((a, b, cell))
    out = []
    for site, runs in by_site.items():
        merged = []
        for a, b, cell in sorted(runs):
            if merged and a < merged[-1][1]:          # overlap, not just touching
                merged[-1][1] = max(merged[-1][1], b)
                merged[-1][2].add(cell)
            else:
                merged.append([a, b, {cell}])
        for a, b, who in merged:
            planned = any(s <= a and b <= e for s, e in windows.get(site, []))
            out.append({"site": site, "start": a, "end": b, "minutes": (b - a) // 60,
                        "cells": sorted(who), "planned": planned})
    return sorted(out, key=lambda i: (i["planned"], -len(i["cells"]) * i["minutes"]))


def sleeping(cells, t0, windows, decom):
    """Day 2 compared with the same time on day 1. A slot with no evidence
    (missing row, or yesterday was quiet) neither extends nor breaks a run."""
    out = []
    for cell, c in cells.items():
        rate = {t: vol / gap for t, vol, gap, avail, _ in c["rows"]
                if vol is not None and avail}
        if not rate:
            continue
        floor = C.SLEEP_MIN_REF * median(rate.values())
        dec, wins = decom.get(cell), windows.get(C.site_of(cell), [])
        run, found = [], []

        def close():
            if len(run) >= C.SLEEP_MIN_RUN and sum(r for _, r in run) / len(run) >= C.SLEEP_MIN_REF_BYTES:
                found.append((run[0][0], run[-1][0] + C.INTERVAL,
                              sum(r for _, r in run)))
            run.clear()

        for t, vol, gap, avail, _ in c["rows"]:
            if t < t0 + DAY * C.INTERVAL:
                continue
            excluded = (not avail or (dec is not None and t >= dec)
                        or any(s <= t < e for s, e in wins))
            if excluded:
                close()
                continue
            ref = rate.get(t - 86400)
            if vol is None or ref is None or ref <= 0 or ref < floor:
                continue
            if vol / gap < C.SLEEP_RATIO * ref:
                run.append((t, ref))
            else:
                close()
        close()
        if found:
            lost = sum(x[2] for x in found)
            out.append({"cell": cell, "vendor": c["vendor"],
                        "periods": [{"start": a, "end": b} for a, b, _ in found],
                        "minutes": sum(b - a for a, b, _ in found) // 60,
                        "expected_gb": round(lost / 1e9, 3)})
    return sorted(out, key=lambda s: -s["expected_gb"])


def build(cells, windows, decom):
    times = [r[0] for c in cells.values() for r in (c["rows"][0], c["rows"][-1])]
    t0, t1 = min(times), max(times)
    n = (t1 - t0) // C.INTERVAL + 1
    inc = incidents(cells, windows, decom)
    sus = sleeping(cells, t0, windows, decom)

    asleep = {(s["cell"], t) for s in sus for p in s["periods"]
              for t in range(p["start"], p["end"], C.INTERVAL)}
    planned = {(cell, t) for i in inc if i["planned"] for cell in i["cells"]
               for t in range(i["start"], i["end"], C.INTERVAL)}

    total, vendors, grid, series = 0.0, {}, {}, {}
    prb_sum, prb_n = 0.0, 0
    for cell in sorted(cells):
        c = cells[cell]
        v = vendors.setdefault(c["vendor"] or "?", {"gb": 0.0, "prb_sum": 0.0, "prb_n": 0, "cells": 0})
        v["cells"] += 1
        dec = decom.get(cell)
        line = ["x" if dec is not None and t0 + k * C.INTERVAL >= dec else "." for k in range(n)]
        ser = [None] * n
        scale = C.PRB_SCALE.get(c["vendor"], 1)
        for t, vol, gap, avail, prb in c["rows"]:
            i = (t - t0) // C.INTERVAL
            if vol is not None:
                total += vol
                v["gb"] += vol / 1e9
                ser[i] = round(vol / gap / 1e6, 2)      # MB per interval
            if prb is not None:
                prb *= scale
                prb_sum += prb
                prb_n += 1
                v["prb_sum"] += prb
                v["prb_n"] += 1
            if dec is not None and t >= dec:
                line[i] = "x"
            elif avail == 0:
                line[i] = "p" if (cell, t) in planned else "d"
            elif (cell, t) in asleep:
                line[i] = "s"
            else:
                line[i] = "u"
        grid[cell] = "".join(line)
        series[cell] = ser

    for v in vendors.values():
        s, k = v.pop("prb_sum"), v.pop("prb_n")
        v["gb"] = round(v["gb"], 3)
        v["prb_avg"] = round(s / k, 2) if k else None

    return {
        "t0": t0, "intervals": n,
        "summary": {
            "total_gb": round(total / 1e9, 3),
            "prb_avg": round(prb_sum / prb_n, 2) if prb_n else None,
            "cells": len(cells),
            "incidents": len(inc),
            "planned": sum(i["planned"] for i in inc),
            "unplanned": sum(not i["planned"] for i in inc),
            "sleeping_suspects": len(sus),
        },
        "vendors": vendors, "incidents": inc, "suspects": sus,
        "grid": grid, "series": series,
    }
