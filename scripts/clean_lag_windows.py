"""Best radar-vs-model lag on CLEAN radar, one 72 h window every 6 h (the loop's delivery length).

Final project, core 4 (v2 lag fix). Uses the frozen tool's compare() on slices of the clean fixtures only; no fault
cases are read. Prints, per window, compare's best_lag_hours and how far the correlation at lag 0 is below the best
(gap_to_lag0). On clean data the true offset is 0, so any nonzero best lag is the bias a shift_time repair inherits.

  python scripts/clean_lag_windows.py            # writes runs/results/v2/clean_lag_windows.csv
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

SETS = [("oct", "fixtures/hfr_20211018.nc", "fixtures/hycom_20211018.nc", "6h"),
        ("aug", "fixtures/hfr_2km_slice.nc", "fixtures/hycom_uv_slice.nc", None)]   # August is 48 h: one window
WINDOW_H = 72


def windows(name, radar, model, step, tmp):
    h = xr.open_dataset(REPO / radar)
    t = pd.to_datetime(h["time"].values)
    first = t[0] + pd.Timedelta(hours=WINDOW_H - 1)
    ends = pd.date_range(first, t[-1], freq=step) if step and first <= t[-1] else [t[-1]]
    rows = []
    for end in ends:
        p = Path(tmp) / f"{name}_{end:%Y%m%d%H}.nc"
        h.sel(time=slice(end - pd.Timedelta(hours=WINDOW_H - 1), end)).to_netcdf(p)
        d = ft.compare(str(p), str(REPO / model))
        by_lag = {int(k): v for k, v in d["corr_by_lag"].items() if v is not None}
        rows.append({"set": name, "window_end": str(end), "best_lag_hours": d["best_lag_hours"],
                     "gap_to_lag0": round(max(by_lag.values()) - by_lag[0], 4)})
    return rows


def main(argv=None):
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--out", default=str(REPO / "runs" / "results" / "v2" / "clean_lag_windows.csv"))
    a = ap.parse_args(argv)
    out = Path(a.out)
    if out.exists():
        sys.exit(f"{out} already exists; not overwriting")
    with tempfile.TemporaryDirectory() as tmp:
        df = pd.DataFrame([r for s in SETS for r in windows(*s, tmp)])
    out.parent.mkdir(parents=True, exist_ok=True)
    df.to_csv(out, index=False)
    print(df.to_string(index=False))
    print("\nbest lag counts:", df["best_lag_hours"].value_counts().sort_index().to_dict())
    print(f"gap_to_lag0: max {df['gap_to_lag0'].max():.4f}, 95th pct {df['gap_to_lag0'].quantile(0.95):.4f}")
    print(f"wrote {out}")


if __name__ == "__main__":
    sys.exit(main())
