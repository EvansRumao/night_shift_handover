"""All rules, thresholds and column names live here."""
from datetime import datetime, timezone

INTERVAL = 300                 # seconds
LATENESS = 2 * 3600 + INTERVAL # R2 plus one interval of safety
BATCH = 1000

# Data finding: CHARLIE reports PRB as a fraction (0-1), not 0-100 (R7).
PRB_SCALE = {"CHARLIE": 100}
IST_OFFSET = 19800             # columns named *_ist are UTC+05:30

# R5
MIN_DOWN_RUN = 2

# Sleeping cells (our own method, tune on real data)
SLEEP_RATIO = 0.05     # today < 5% of same time yesterday
SLEEP_MIN_REF = 0.25   # yesterday must be >= 25% of the cell's median
SLEEP_MIN_REF_BYTES = 20e6   # ...and average >= 20 MB per interval over the period
SLEEP_MIN_RUN = 6      # 30 minutes

# First matching header wins. Edit if your file uses other names.
COLUMNS = {
    "cell": ["cell_id", "cell", "cellid", "cell_name"],
    "time": ["interval_start", "ts", "timestamp", "interval", "time", "period_start"],
    "seq": ["ingest_seq"],
    "bytes": ["dl_bytes_total"],
    "avail": ["avail_sec"],
    "prb": ["prb_util", "prb_utilisation", "prb_dl_util", "prb_pct", "prb"],
    "vendor": ["vendor"],
    "site": ["site_id", "site"],
    "start": ["start", "start_time", "start_ist", "window_start", "from"],
    "end": ["end", "end_time", "end_ist", "window_end", "to"],
    "decom": ["decommissioned_at", "decommission_date", "decommissioned"],
}


def find(header, key, required=True):
    low = [h.strip().lower() for h in header]
    for name in COLUMNS[key]:
        if name in low:
            return low.index(name)
    if required:
        raise SystemExit(f"No '{key}' column in {header}. Edit COLUMNS in pipeline/config.py")
    return None


def parse_time(text):
    """Epoch seconds (UTC) from epoch or ISO text. No timezone means UTC."""
    text = text.strip()
    if text.isdigit():
        n = int(text)
        return n // 1000 if n > 10**11 else n
    d = datetime.fromisoformat(text.replace("Z", "+00:00"))
    if d.tzinfo is None:
        d = d.replace(tzinfo=timezone.utc)
    return int(d.timestamp())


def site_of(cell):
    return cell.rsplit("-", 1)[0]
