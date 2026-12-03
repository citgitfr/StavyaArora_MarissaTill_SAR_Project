"""Frozen v1 check on CLEAN October radar, one 72 h window every 3 h (final project, core 4).

Used to choose where src/make_cases_v2.py may place its windows: a fault case should start from a clean slice that
passes check, or the test measures the window rather than the rules. Reads only the clean fixtures.
Result (2026-11-28): every window ending before 2021-10-24 00:00 fails (speed ratio 2.0-2.5, some weak corr_v);
every window ending from 2021-10-24 00:00 to 2021-10-28 12:00 passes.

  python scripts/clean_check_windows.py          # writes runs/results/v2/clean_check_windows.csv
  python scripts/clean_check_windows.py --radar data/hfr6_20261017.nc --model data/espc_20261017.nc \
      --first-end "2026-10-20 00:00" --last-end "2026-11-28 00:00" --every 6 --out runs/results/y2026/clean_check_windows.csv
"""
import argparse
import importlib.util
import sys
import tempfile
from pathlib import Path

import pandas as pd
import xarray as xr

REPO = Path(__file__).resolve().parents[1]
_spec = importlib.util.spec_from_file_location("ft", REPO / ".claude" / "skills" / "forcing-tools" / "forcing_tools.py")
ft = importlib.util.module_from_spec(_spec)
_spec.loader.exec_module(ft)


def main(argv=None):
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--out", default=str(REPO / "runs" / "results" / "v2" / "clean_check_windows.csv"))
    ap.add_argument("--radar", default=str(REPO / "fixtures" / "hfr_20211018.nc"))
    ap.add_argument("--model", default=str(REPO / "fixtures" / "hycom_20211018.nc"))
    ap.add_argument("--first-end", default="2021-10-21 00:00", help="end of the first 72 h window")
    ap.add_argument("--last-end", default="2021-10-28 21:00")
    ap.add_argument("--every", type=int, default=3, help="hours between window ends")
    a = ap.parse_args(argv)
    out = Path(a.out)
    if out.exists():
        sys.exit(f"{out} already exists; not overwriting")
    thr = ft.load_thresholds()
    h = xr.open_dataset(a.radar).load()
    rows = []
    with tempfile.TemporaryDirectory() as tmp:
        p = Path(tmp) / "w.nc"
        for end in pd.date_range(a.first_end, a.last_end, freq=f"{a.every}h"):
            p.unlink(missing_ok=True)
            h.sel(time=slice(end - pd.Timedelta(hours=71), end)).to_netcdf(p)
            c = ft.check(str(p), a.model, thr)
            t = c["tests"]
            rows.append({"window_end": str(end), "result": c["result"],
                         "failed": " ".join(k for k, v in t.items() if not v["pass"]),
                         "speed_ratio": t["speed_ratio"]["speed_ratio_median"],
                         "corr_u": t["correlation_sign"]["corr_u"], "corr_v": t["correlation_sign"]["corr_v"],
                         "best_lag_hours": t["lag"]["best_lag_hours"]})
    df = pd.DataFrame(rows)
    out.parent.mkdir(parents=True, exist_ok=True)
    df.to_csv(out, index=False)
    print(df.to_string(index=False))
    print(f"wrote {out}")


if __name__ == "__main__":
    sys.exit(main())
