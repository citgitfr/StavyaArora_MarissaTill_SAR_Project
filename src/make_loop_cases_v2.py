"""Fresh radar deliveries for the v2 search loop (final project, core 1). Written and committed before generation;
generated once. Owner-approved plan, 2026-11-28.

6 scenarios x 4 periods of 6 h. Each period delivers the latest 72 h of the clean October radar (and the model with a
6 h margin), with the scenario's fault applied to the whole delivery when the fault is on for that period. Every
delivery ends between 2021-10-24 00:00 and 2021-10-28 12:00, where every clean 72 h window passes the frozen check
(scripts/clean_check_windows.py). Faults come from src/inject_faults.py (unchanged).

  L1  clean throughout                         no unneeded escalation or re-forecast
  L2  x100 in periods 2-3, clean in 4          the fault stops: period 4 can re-forecast periods 2-3 with radar
  L3  x1.25 from period 3                      may pass check, but differs from the same hours delivered before
  L4  +2 h shift from period 2                 a repair that is 1 h off shows as a mismatch with period 1's radar
  L5  x100 + 3 h shift from period 3           v2 escalates; a repair that matches earlier radar could be used
  L6  swap from period 2                       the rule table misreads it as a sign flip

No answer key: the loop judges radar against the clean fixture (src/sar_loop_v2.py). Case folders are named
<scenario>_p<period>; mapping.json holds only times, never faults.

  python src/make_loop_cases_v2.py          # runs/cases_loop_v2/
"""
import argparse
import importlib.util
import json
import sys
from pathlib import Path

import numpy as np
import pandas as pd
import xarray as xr

REPO = Path(__file__).resolve().parents[1]
_spec = importlib.util.spec_from_file_location("inject_faults", REPO / "src" / "inject_faults.py")
inj = importlib.util.module_from_spec(_spec)
_spec.loader.exec_module(inj)

RADAR = REPO / "fixtures" / "hfr_20211018.nc"
MODEL = REPO / "fixtures" / "hycom_20211018.nc"
OUT = REPO / "runs" / "cases_loop_v2"
SEED = 1209
PERIODS, PERIOD_H, DELIVERY_H, MODEL_MARGIN_H = 4, 6, 72, 6
FIRST_END, LAST_END = pd.Timestamp("2021-10-24 00:00"), pd.Timestamp("2021-10-28 12:00")

# id, t0 (UTC), periods with the fault on, fault
SCENARIOS = [
    ("L1", "2021-10-23 21:00", (), None),
    ("L2", "2021-10-24 15:00", (2, 3), lambda: inj.rescale(100.0)),
    ("L3", "2021-10-25 09:00", (3, 4), lambda: inj.rescale(1.25)),
    ("L4", "2021-10-26 03:00", (2, 3, 4), lambda: inj.shift(2)),
    ("L5", "2021-10-26 21:00", (3, 4), lambda: inj.compose(inj.rescale(100.0), inj.shift(3))),
    ("L6", "2021-10-27 09:00", (2, 3, 4), lambda: inj.swap),
]


def main(argv=None):
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--out", default=str(OUT))
    a = ap.parse_args(argv)
    out = Path(a.out)
    if out.exists():
        sys.exit(f"{out} already exists; not overwriting")
    r = xr.open_dataset(RADAR).load()
    m = xr.open_dataset(MODEL).load()
    rng = np.random.default_rng(SEED)
    cases = {}
    for sid, t0, on, fault in SCENARIOS:
        for k in range(1, PERIODS + 1):
            t_end = pd.Timestamp(t0) + pd.Timedelta(hours=PERIOD_H * k)
            if not FIRST_END <= t_end <= LAST_END:
                sys.exit(f"{sid} period {k}: delivery ends {t_end}, outside {FIRST_END}..{LAST_END}")
            t_start = t_end - pd.Timedelta(hours=DELIVERY_H - 1)
            rc = r.sel(time=slice(t_start, t_end)).copy(deep=True)
            if rc.sizes["time"] != DELIVERY_H:
                sys.exit(f"{sid} period {k}: radar slice has {rc.sizes['time']} hours, expected {DELIVERY_H}")
            if k in on:
                rc, _ = fault()(rc, rng)
            mc = m.sel(time=slice(t_start - pd.Timedelta(hours=MODEL_MARGIN_H),
                                  t_end + pd.Timedelta(hours=MODEL_MARGIN_H)))
            case = f"{sid}_p{k}"
            d = out / case
            d.mkdir(parents=True)
            inj.write_radar(rc, d / "radar.nc")
            inj.write_model(mc.copy(deep=True), d / "model.nc")
            cases[case] = {"scenario": sid, "period": k, "t_end": str(t_end)}
    scen = {s[0]: {"t0": s[1], "periods": PERIODS, "period_h": PERIOD_H} for s in SCENARIOS}
    (out / "mapping.json").write_text(json.dumps({"scenarios": scen, "delivery_h": DELIVERY_H, "cases": cases},
                                                 indent=2) + "\n", encoding="utf-8")
    print(f"wrote {len(cases)} deliveries and mapping.json to {out}")


if __name__ == "__main__":
    sys.exit(main())
