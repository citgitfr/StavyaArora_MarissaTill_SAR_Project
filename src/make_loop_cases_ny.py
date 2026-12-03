"""Radar deliveries for the search loop on a second drifter: New York Bight, 2026 (final project, core 1, third set).
Written and committed before generation; generated once. Owner-approved 2026-12-03.

Same rules and code as src/make_loop_cases_v2.py (reused unchanged; only the data, scenario list, seed, window limits
and output folder differ): 4 periods of 6 h, each delivering the latest 72 h of clean radar (model with a 6 h margin),
the scenario's fault applied to the whole delivery when it is on. Data (not in git; docs/data_sources.md):
  radar  data/hfr6_ny.nc    NOAA CoastWatch ucsdHfrE6 (6 km, hourly), 2026-09-23 .. 12-02
  model  data/espc_ny.nc    HYCOM ESPC-D-V02, surface, 3-hourly
  drifter 7810651 (data/drifters/drifter_7810651_2026.csv), under this radar 97% of its hours
Every delivery must end at a time whose clean 72 h window passes the frozen check
(runs/results/y2026_ny/clean_check_6km.csv: 257 of 269 pass; the 12 failures, 11-21 12:00 .. 11-24 06:00, are
coverage); the script stops otherwise. Scenario starts are spread over the 70 days, at different hours of the day.

  N1  clean throughout                         no unneeded escalation or re-forecast         (as L1, M2)
  N2  x100 in periods 2-3, clean in 4          the fault stops; re-forecast can use period 4  (as L2, M7)
  N3  x1.25 from period 2                      passes check; differs from period 1's radar    (as L3, M4)
  N4  +2 h shift from period 2                                                                (as L4)
  N5  -2 h shift from period 2                                                                (as M5)
  N6  swap from period 2                                                                      (as L6)
  N7  outage in periods 1-2, clean in 3-4      re-forecast periods 1-2 once the radar is back (as M1)
  N8  x100 + 3 h shift from period 3           v2 escalates                                   (as L5)

No answer key: the loop judges radar against the clean radar (src/sar_loop_v2.py --clean data/hfr6_ny.nc).

  python src/make_loop_cases_ny.py          # runs/cases_loop_ny/
"""
import argparse
import importlib.util
import sys
from pathlib import Path

import pandas as pd

REPO = Path(__file__).resolve().parents[1]


def _load(name, path):
    spec = importlib.util.spec_from_file_location(name, path)
    mod = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(mod)
    return mod


v2 = _load("make_loop_cases_v2", REPO / "src" / "make_loop_cases_v2.py")
v3 = _load("make_loop_cases_v3", REPO / "src" / "make_loop_cases_v3.py")
inj = v2.inj

RADAR = REPO / "data" / "hfr6_ny.nc"
MODEL = REPO / "data" / "espc_ny.nc"
CHECK = REPO / "runs" / "results" / "y2026_ny" / "clean_check_6km.csv"
OUT = REPO / "runs" / "cases_loop_ny"
SEED = 1211
FIRST_END, LAST_END = pd.Timestamp("2026-09-26 00:00"), pd.Timestamp("2026-12-01 21:00")

# id, t0 (UTC), periods with the fault on, fault
SCENARIOS = [
    ("N1", "2026-09-27 06:00", (), None),
    ("N2", "2026-10-05 12:00", (2, 3), lambda: inj.rescale(100.0)),
    ("N3", "2026-10-13 18:00", (2, 3, 4), lambda: inj.rescale(1.25)),
    ("N4", "2026-10-21 00:00", (2, 3, 4), lambda: inj.shift(2)),
    ("N5", "2026-10-29 06:00", (2, 3, 4), lambda: inj.shift(-2)),
    ("N6", "2026-11-06 12:00", (2, 3, 4), lambda: inj.swap),
    ("N7", "2026-11-14 18:00", (1, 2), lambda: v3.outage),
    ("N8", "2026-11-26 00:00", (3, 4), lambda: inj.compose(inj.rescale(100.0), inj.shift(3))),
]


def check_windows(scenarios, check_csv, periods=v2.PERIODS, period_h=v2.PERIOD_H):
    """Every delivery's end time must have a clean 72 h window that passed the frozen check."""
    res = pd.read_csv(check_csv)
    ok = set(pd.to_datetime(res.loc[res["result"] == "pass", "window_end"]))
    bad = [(sid, k) for sid, t0, _, _ in scenarios for k in range(1, periods + 1)
           if pd.Timestamp(t0) + pd.Timedelta(hours=period_h * k) not in ok]
    return bad


def main(argv=None):
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--out", default=str(OUT))
    ap.add_argument("--seed", type=int, default=SEED, help="only for a throwaway test; the real set uses the default")
    a = ap.parse_args(argv)
    bad = check_windows(SCENARIOS, CHECK)
    if bad:
        sys.exit(f"deliveries whose clean window fails the frozen check: {bad}")
    v2.RADAR, v2.MODEL, v2.SCENARIOS, v2.SEED = RADAR, MODEL, SCENARIOS, a.seed
    v2.FIRST_END, v2.LAST_END = FIRST_END, LAST_END
    return v2.main(["--out", a.out])


if __name__ == "__main__":
    sys.exit(main())
