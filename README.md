RECEIPT: <paste your receipt here>

# Night shift handover

A pipeline and web console for 48 hours of 5-minute KPIs from 480 cells.
Python 3.9+, standard library only. Nothing to install.

## Run

Put `kpi_5min.csv`, `cells.csv` and `maintenance.csv` in `data/`, then:

    python -m pipeline.main --workers 4     # writes out/results.json
    python server.py                        # http://localhost:8000
    python -m unittest discover -s tests -t .

## How it works

    kpi_5min.csv -> reader (line by line) -> N workers, split by site -> detection -> results.json -> server.py -> web/index.html

- Bounded queues stop the reader from running ahead of the workers.
- A worker keeps only about 2 hours of raw rows open, then finalises them in time order.
- Finalised values are kept as a compact series per cell for detection and the map.
- All rules and thresholds are in `pipeline/config.py`.

API: `/api/summary`, `/api/incidents`, `/api/suspects`, `/api/grid`, `/api/cell?id=`

## What was wrong in the data dictionary

CHARLIE cells report `prb_util` as a fraction (0 to 1), not a percentage (0 to 100).
Their maximum is 0.993, against 99.5 for ALPHA and BRAVO, and their hourly shape matches
exactly once multiplied by 100. The pipeline scales it before averaging.

## Assumptions

- KPI times are UTC. Maintenance times are IST and are converted (UTC+5:30).
- A missing row breaks a run of down intervals (R4).
- Incidents merge only if they share at least one interval.
- Silence and down readings after a cell's decommission time are ignored.
- A reading after a missing row carries the traffic of the gap (R3 as written).

## Sleeping-cell method

On day 2, compare each cell with the same time on day 1. Flag it when it is available,
traffic is under 5% of day 1, day 1 was meaningfully busy (at least 25% of the cell's median
and 20 MB per interval on average), and this lasts 30 minutes or more.
Decommissioned cells and maintenance windows are excluded.
The 20 MB floor removes very small cells that are quiet by nature.

## Results

| Measure | Value |
|---|---|
| Total traffic | 70,763.093 GB |
| Average PRB | 42.12 % |
| Incidents | 29 (7 planned, 22 unplanned) |
| Sleeping suspects | MH3668-2, MH5465-1, MH3692-2, MH8551-3, MH2228-2, MH9978-1 |

## Speed (rows per second, 278,832 rows, 2-core machine)

| Workers | Rows/s |
|---|---|
| 1 | about 154,000 |
| 4 | about 300,000 |

## What I cut

- No database: results are a JSON file loaded by the server.
- No live updating: the console shows the finished run.
- Sleeping detection uses one day of history, so it cannot learn weekly patterns.
