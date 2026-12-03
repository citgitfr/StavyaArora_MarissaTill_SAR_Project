"""Radar deliveries for the search loop on three more 2026 drifters (final project, core 1). Written and committed
before generation; generated once. Owner-approved 2026-12-03 (overnight run: Delmarva and both Mendocino drifters).

Same rules and code as src/make_loop_cases_v2.py via src/make_loop_cases_ny.py (reused unchanged; only the data,
scenario list, seed, window limits and output folder differ): 4 periods of 6 h, each delivering the latest 72 h of
clean radar (model with a 6 h margin), the scenario's fault applied to the whole delivery when it is on. Every delivery
must end at a time whose clean 72 h window passes the frozen check (runs/results/extra/clean_check_<region>.csv);
the script stops otherwise. Each scenario's 24 h search lies where radar is at or next to the drifter. Faults in the
owners' order, hardest first, assigned in time order: x1.25, -2 h shift, x100 + 3 h shift, swap, +2 h shift, x100,
outage, clean; a region with fewer scenarios takes the first ones.

Data (not in git; docs/data_sources.md). Radar from NOAA NDBC THREDDS (src/data/pull_ndbc_hfr.py), 6 km, hourly;
model HYCOM ESPC-D-V02, surface, 3-hourly.
  delmarva   D1-D8  radar data/hfr6_delmarva.nc   model data/espc_delmarva.nc   drifter 7810640   seed 1212
  mendo_sep  S1-S4  radar data/hfr6_mendo_sep.nc  model data/espc_mendo_sep.nc  drifter 7810648   seed 1213
  mendo_nov  V1-V6  radar data/hfr6_mendo_nov.nc  model data/espc_mendo_nov.nc  drifter 7810647   seed 1214

No answer key: the loop judges radar against the clean radar (src/sar_loop_v2.py --clean <radar>).

  python src/make_loop_cases_extra.py --region delmarva     # runs/cases_loop_delmarva/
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


ny = _load("make_loop_cases_ny", REPO / "src" / "make_loop_cases_ny.py")
v2, v3, inj = ny.v2, ny.v3, ny.inj

# fault name, periods with the fault on, fault; hardest first (owner decision 2026-12-03)
FAULTS = [
    ("x1.25 from period 2", (2, 3, 4), lambda: inj.rescale(1.25)),
    ("-2 h shift from period 2", (2, 3, 4), lambda: inj.shift(-2)),
    ("x100 + 3 h shift from period 3", (3, 4), lambda: inj.compose(inj.rescale(100.0), inj.shift(3))),
    ("swap from period 2", (2, 3, 4), lambda: inj.swap),
    ("+2 h shift from period 2", (2, 3, 4), lambda: inj.shift(2)),
    ("x100 in periods 2-3", (2, 3), lambda: inj.rescale(100.0)),
    ("outage in periods 1-2", (1, 2), lambda: v3.outage),
    ("clean", (), None),
]

# region: prefix, seed, first and last allowed delivery end, scenario start times (UTC)
REGIONS = {
    # radar from 2026-09-02 15:00; drifter at radar 09-02..09-23; check fails only at 09-19 18:00
    "delmarva": ("D", 1212, "2026-09-05 18:00", "2026-09-25 00:00",
                 ["2026-09-06 06:00", "2026-09-08 12:00", "2026-09-10 18:00", "2026-09-13 00:00",
                  "2026-09-15 06:00", "2026-09-17 12:00", "2026-09-20 00:00", "2026-09-22 06:00"]),
    # radar from 2026-09-08 00:00; drifter at radar 09-13..09-20
    "mendo_sep": ("S", 1213, "2026-09-11 00:00", "2026-09-23 00:00",
                  ["2026-09-13 06:00", "2026-09-15 00:00", "2026-09-16 18:00", "2026-09-18 12:00"]),
    # radar from 2026-11-15 00:00; drifter at radar 11-20..12-02 (track ends 12-02 00:00);
    # check fails 11-22 18:00..11-25 00:00, so no delivery ends there
    "mendo_nov": ("V", 1214, "2026-11-18 00:00", "2026-12-03 06:00",
                  ["2026-11-20 06:00", "2026-11-25 06:00", "2026-11-26 18:00", "2026-11-28 06:00",
                   "2026-11-29 18:00", "2026-12-01 00:00"]),
}


def scenarios(region):
    prefix, _, _, _, starts = REGIONS[region]
    return [(f"{prefix}{i}", t0, FAULTS[i - 1][1], FAULTS[i - 1][2]) for i, t0 in enumerate(starts, 1)]


def fault_names(region):
    prefix, _, _, _, starts = REGIONS[region]
    return {f"{prefix}{i}": FAULTS[i - 1][0] for i in range(1, len(starts) + 1)}


def main(argv=None):
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--region", choices=REGIONS, required=True)
    ap.add_argument("--out", help="default runs/cases_loop_<region>")
    ap.add_argument("--seed", type=int, help="only for a throwaway test; the real set uses the region's seed")
    a = ap.parse_args(argv)
    _, seed, first, last, _ = REGIONS[a.region]
    scen = scenarios(a.region)
    bad = ny.check_windows(scen, REPO / "runs" / "results" / "extra" / f"clean_check_{a.region}.csv")
    if bad:
        sys.exit(f"deliveries whose clean window fails the frozen check: {bad}")
    v2.RADAR = REPO / "data" / f"hfr6_{a.region}.nc"
    v2.MODEL = REPO / "data" / f"espc_{a.region}.nc"
    v2.SCENARIOS, v2.SEED = scen, seed if a.seed is None else a.seed
    v2.FIRST_END, v2.LAST_END = pd.Timestamp(first), pd.Timestamp(last)
    return v2.main(["--out", a.out or str(REPO / "runs" / f"cases_loop_{a.region}")])


if __name__ == "__main__":
    sys.exit(main())
