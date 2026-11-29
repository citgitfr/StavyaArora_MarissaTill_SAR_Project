"""Forecast cost of a radar time offset left over after a repair (final project, core 4, v2 lag rule).

Shifts the CLEAN October radar by each offset in --shifts (hours; 0 = clean), builds a hard_switch blend with the model
(src/blend.py, as in the search loop) and runs a 24 h OceanDrift forecast (no wind, K = 10, 100 particles) from the
drifter's position every 6 h along its track. Per window and offset it reports the 24 h miss vs the drifter and the
distance between the shifted and the clean forecast centroids. Reads no fault cases.

  python scripts/shift_cost.py                       # offsets -2 -1 0 1 2 -> runs/results/v2/shift_cost/
"""
import argparse
import importlib.util
import json
import logging
import sys
import warnings
from pathlib import Path

import numpy as np
import pandas as pd
import xarray as xr

REPO = Path(__file__).resolve().parents[1]


def _load(name, rel):
    spec = importlib.util.spec_from_file_location(name, REPO / rel)
    mod = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(mod)
    return mod


fe = _load("forecast_eval", "src/forecast_eval.py")
bl = _load("blend", "src/blend.py")
de = fe.de

HOURS, EVERY, K, PARTICLES = 24, 6, 10.0, 100


def shifted_blend(hours, work):
    out = work / f"blend_shift_{hours:+d}h.nc"
    if not out.exists():
        r = xr.open_dataset(fe.DEF_RADAR)
        if hours:                       # shift, then trim to the original period (the model's range must cover it)
            t = r["time"].values
            r = r.assign_coords(time=("time", t + np.timedelta64(hours, "h"), r["time"].attrs))
            r = r.sel(time=slice(t[0], t[-1]))
        radar = work / f"radar_shift_{hours:+d}h.nc"
        r.to_netcdf(radar)
        bl.blend(radar, fe.DEF_MODEL, out, {"method": "hard_switch"}, require_check=False)
    return out


def main(argv=None):
    logging.getLogger("opendrift").setLevel(logging.ERROR)
    warnings.filterwarnings("ignore")
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--shifts", type=int, nargs="+", default=[-2, -1, 0, 1, 2])
    ap.add_argument("--out", default=str(REPO / "runs" / "results" / "v2" / "shift_cost"))
    ap.add_argument("--work", default=str(REPO / "runs" / "work" / "v2" / "shift_cost"))
    a = ap.parse_args(argv)
    out, work = Path(a.out), Path(a.work)
    if (out / "summary.json").exists():
        sys.exit(f"{out}/summary.json already exists; not overwriting")
    if 0 not in a.shifts:
        sys.exit("--shifts must include 0 (the clean reference)")
    work.mkdir(parents=True, exist_ok=True)
    r = xr.open_dataset(fe.DEF_RADAR)
    t_lo, t_hi = pd.Timestamp(r["time"].values[0]), pd.Timestamp(r["time"].values[-1])
    track = de.drifter_track(fe.DEF_DRIFTERS, de.DEF_ID, t_lo, t_hi)
    # windows inside the radar period, with 2 h margin so every shifted file still covers the window
    starts = [s for s in de.windows(track, HOURS, EVERY)
              if s >= t_lo + pd.Timedelta(hours=2) and s + pd.Timedelta(hours=HOURS) <= t_hi - pd.Timedelta(hours=2)]
    blends = {s: shifted_blend(s, work) for s in a.shifts}
    rows = []
    for start in starts:
        obs = track.loc[start:start + pd.Timedelta(hours=HOURS)]
        cent = {}
        for s in a.shifts:
            plon, plat = fe.run([blends[s], fe.DEF_MODEL], obs["lon"].iloc[0], obs["lat"].iloc[0], start, HOURS, K,
                                0.0, False, number=PARTICLES)
            cent[s] = (np.nanmean(plon[:, -1]), np.nanmean(plat[:, -1]))
            rows.append({"start": str(start), "shift_h": s,
                         "miss_km_24h": float(de.haversine_km(*cent[s], obs["lon"].iloc[-1], obs["lat"].iloc[-1]))})
        for row in rows[-len(a.shifts):]:
            row["vs_clean_km_24h"] = float(de.haversine_km(*cent[row["shift_h"]], *cent[0]))
        print(f"  {start}  " + "  ".join(f"{x['shift_h']:+d}h {x['miss_km_24h']:.1f}/{x['vs_clean_km_24h']:.1f}"
                                         for x in rows[-len(a.shifts):]))
    df = pd.DataFrame(rows)
    out.mkdir(parents=True, exist_ok=True)
    df.to_csv(out / "windows.csv", index=False)
    g = df.groupby("shift_h").agg(n=("miss_km_24h", "size"), mean_miss_km_24h=("miss_km_24h", "mean"),
                                  mean_vs_clean_km_24h=("vs_clean_km_24h", "mean"),
                                  p90_vs_clean_km_24h=("vs_clean_km_24h", lambda x: x.quantile(0.9)),
                                  max_vs_clean_km_24h=("vs_clean_km_24h", "max"))
    summary = {"hours": HOURS, "every_h": EVERY, "K": K, "particles": PARTICLES, "forcing": "hard_switch blend",
               "windows": len(starts), "by_shift": json.loads(g.round(3).to_json(orient="index"))}
    (out / "summary.json").write_text(json.dumps(summary, indent=2) + "\n", encoding="utf-8")
    print(g.round(2).to_string())
    print(f"wrote {out}/windows.csv, summary.json")


if __name__ == "__main__":
    sys.exit(main())
