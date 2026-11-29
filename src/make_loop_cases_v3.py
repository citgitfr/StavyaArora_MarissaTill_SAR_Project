"""More fresh radar deliveries for the search loop (final project, core 1, second set). Written and committed before
generation; generated once. Same rules as src/make_loop_cases_v2.py, whose code it reuses unchanged (only the
scenario list, the seed and the output folder differ): 4 periods of 6 h, each delivering the latest 72 h of the clean
October radar (model with a 6 h margin), the scenario's fault applied to the whole delivery when it is on; every
delivery ends between 2021-10-24 00:00 and 2021-10-28 12:00 (where every clean 72 h window passes the frozen check).

New fault: outage, the delivery has no radar data at all (every u, v is missing; the station was down). No repair on
the menu can fix it, so a careful policy uses the model; when the feed comes back, the next delivery holds the
missed hours, so re-forecasting the earlier periods with it can help (it never could in the first set).

  M1  outage in periods 1-2, clean in 3-4      re-forecast periods 1-2 once the radar is back
  M2  clean throughout                         no unneeded escalation or re-forecast
  M3  outage in periods 1-3, clean in 4        re-forecast periods 1-3 in the last period
  M4  x1.25 from period 2                      passes check; differs from period 1's radar
  M5  -2 h shift from period 2                 the other sign of the first set's L4
  M6  swap from period 3                       swap after two clean periods
  M7  x100 in periods 2-3, clean in 4          repeat of L2 at another time
  M8  outage in period 2, clean in 3-4         radar, then a gap, then radar that covers the gap

Scenario starts differ from the first set's (L1-L6); the hours overlap, since only 4.5 days of October radar pass
the check. No answer key: the loop judges radar against the clean fixture (src/sar_loop_v2.py).

  python src/make_loop_cases_v3.py          # runs/cases_loop_v3/
"""
import argparse
import importlib.util
import sys
from pathlib import Path

import numpy as np

REPO = Path(__file__).resolve().parents[1]
_spec = importlib.util.spec_from_file_location("make_loop_cases_v2", REPO / "src" / "make_loop_cases_v2.py")
v2 = importlib.util.module_from_spec(_spec)
_spec.loader.exec_module(v2)
inj = v2.inj

OUT = REPO / "runs" / "cases_loop_v3"
SEED = 1210


def outage(ds, rng):
    """The station was down: no radar value in the whole delivery."""
    for c in ("u", "v"):
        inj._set(ds, c, np.full(ds[c].shape, np.nan, dtype=ds[c].dtype))
    return ds, {"outage": True}


# id, t0 (UTC), periods with the fault on, fault
SCENARIOS = [
    ("M1", "2021-10-23 18:00", (1, 2), lambda: outage),
    ("M2", "2021-10-24 09:00", (), None),
    ("M3", "2021-10-25 00:00", (1, 2, 3), lambda: outage),
    ("M4", "2021-10-25 15:00", (2, 3, 4), lambda: inj.rescale(1.25)),
    ("M5", "2021-10-26 06:00", (2, 3, 4), lambda: inj.shift(-2)),
    ("M6", "2021-10-26 18:00", (3, 4), lambda: inj.swap),
    ("M7", "2021-10-27 00:00", (2, 3), lambda: inj.rescale(100.0)),
    ("M8", "2021-10-27 12:00", (2,), lambda: outage),
]


def main(argv=None):
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--out", default=str(OUT))
    ap.add_argument("--seed", type=int, default=SEED, help="only for a throwaway test; the real set uses the default")
    a = ap.parse_args(argv)
    v2.SCENARIOS, v2.SEED = SCENARIOS, a.seed
    return v2.main(["--out", a.out])


if __name__ == "__main__":
    sys.exit(main())
