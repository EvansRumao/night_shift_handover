"""python -m pipeline.main --data DIR --workers 4"""
import argparse, csv, json, multiprocessing as mp, os, time, zlib
from . import config as C, detect, worker


def load_table(path):
    if not path or not os.path.exists(path):
        print(f"WARNING: {path} not found, continuing without it")
        return [], []
    with open(path, newline="", encoding="utf-8-sig") as f:
        rows = list(csv.reader(f))
    return rows[0], [r for r in rows[1:] if r]


def load_windows(path):
    header, rows = load_table(path)
    out = {}
    if header:
        s, a, b = (C.find(header, k) for k in ("site", "start", "end"))
        shift = [C.IST_OFFSET if header[i].strip().lower().endswith("_ist") else 0 for i in (a, b)]
        for r in rows:
            out.setdefault(r[s].strip(), []).append(
                (C.parse_time(r[a]) - shift[0], C.parse_time(r[b]) - shift[1]))
    return out


def load_cells(path):
    """Inventory: cell -> vendor, and decommission time for decommissioned cells."""
    header, rows = load_table(path)
    vendors, decom = {}, {}
    if header:
        cell, ven, when = (C.find(header, k) for k in ("cell", "vendor", "decom"))
        for r in rows:
            vendors[r[cell].strip()] = r[ven].strip()
            if r[when].strip():
                decom[r[cell].strip()] = C.parse_time(r[when])
    return vendors, decom


def process(path, n):
    with open(path, encoding="utf-8-sig") as f:
        header = next(csv.reader([f.readline()]))
        idx = {k: C.find(header, k) for k in ("cell", "time", "seq", "bytes", "avail")}
        idx["prb"], idx["vendor"] = C.find(header, "prb", False), C.find(header, "vendor", False)
        print("columns:", {k: header[v] if v is not None else None for k, v in idx.items()})

        outbox = mp.Queue()
        inboxes = [mp.Queue(maxsize=8) for _ in range(n)]   # bounded = backpressure
        procs = [mp.Process(target=worker.run, args=(idx, q, outbox), daemon=True) for q in inboxes]
        for p in procs:
            p.start()
        batches = [[] for _ in range(n)]
        route, ci = {}, idx["cell"]
        for line in f:                                       # one row at a time
            if not line.strip():
                continue
            parts = line.split(",", ci + 1)
            cell = parts[ci] if len(parts) > ci else ""
            w = route.get(cell)
            if w is None:
                w = route[cell] = zlib.crc32(C.site_of(cell.strip()).encode()) % n
            batches[w].append(line)
            if len(batches[w]) >= C.BATCH:
                inboxes[w].put(batches[w])
                batches[w] = []
        for q, b in zip(inboxes, batches):
            if b:
                q.put(b)
            q.put(None)
        results = [outbox.get() for _ in procs]
        for p in procs:
            p.join()

    cells, stats = {}, {}
    for r in results:
        cells.update(r["cells"])
        for k, v in r["stats"].items():
            stats[k] = stats.get(k, 0) + v
    return cells, stats


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--data", default="data", help="folder with the CSV files")
    ap.add_argument("--kpi", default="kpi_5min.csv")
    ap.add_argument("--windows", default="maintenance.csv")
    ap.add_argument("--cells", default="cells.csv")
    ap.add_argument("--workers", type=int, default=4)
    ap.add_argument("--out", default="out/results.json")
    a = ap.parse_args()

    start = time.perf_counter()
    cells, stats = process(os.path.join(a.data, a.kpi), a.workers)
    if not cells:
        raise SystemExit(f"No usable rows. Stats: {stats}")
    secs = time.perf_counter() - start
    vendors, decom = load_cells(os.path.join(a.data, a.cells))
    for cell, c in cells.items():
        c["vendor"] = vendors.get(cell, c["vendor"])
    result = detect.build(cells, load_windows(os.path.join(a.data, a.windows)), decom)
    stats.update(workers=a.workers, seconds=round(secs, 2), rows_per_sec=int(stats["rows"] / secs))
    result["stats"] = stats
    os.makedirs(os.path.dirname(a.out) or ".", exist_ok=True)
    with open(a.out, "w") as f:
        json.dump(result, f, separators=(",", ":"))
    print(json.dumps(result["summary"], indent=2))
    print(stats)


if __name__ == "__main__":
    main()
