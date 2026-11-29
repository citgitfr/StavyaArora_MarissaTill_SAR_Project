"""More real drifters: 24 h model-only forecasts along every GDP drifter in several periods, with 0-3% windage,
a no-motion reference and (optionally) a Leeway person-in-water forecast. LLM-free.

Answers the Lab 3 feedback: does wind improve the forecast on more drifters, and how good is the forecast in general?
For each period (PERIODS below), every drifter in the GDP file with a complete hourly 24 h track inside the model box
gets a window every --every hours. Each window is forecast from the drifter's real position at its start:
  windage_<w>   OpenDrift OceanDrift, HYCOM currents + w x ERA5 10 m wind (w = 0, 0.5, 1, 2, 3 %), K = 10 m2/s
  radar+model   October only (the one period with HF radar): radar where it has data, HYCOM elsewhere (Lab 3 reader
                priority), no wind
  leeway_piw    OpenDrift Leeway, person in the water (PIW-1), HYCOM + ERA5 wind (--leeway). Our drifters are buoys,
                not people: this shows how different a real SAR object's forecast is, not how accurate it is.
  no_motion     the object stays where it was reported
Scored at 6/12/24 h: distance from the particle-cloud centroid to the drifter, Liu & Weisberg skill, and the 24 h
error vector (drifter minus centroid) split into along-wind and cross-wind parts, using the mean ERA5 wind along the
drifter's observed path in that window. Windows overlap (every 6 h for a 24 h forecast), so they are not independent.

Drogue: the GDP file gives a drogue-lost date for some drifters; a drifter is "undrogued" in a window that starts
after that date, "drogued_or_not_stated" otherwise (a missing date is not stated in the file, not proof of a drogue).

  python src/drifter_windows_eval.py --leeway --jobs 4
  python src/drifter_windows_eval.py --periods nov21 --quick        # smoke test
Outputs (never overwritten): runs/results/drifter_windows/{windows.csv, summary.csv, summary.json}
"""
import argparse
import importlib.util
import json
import logging
import sys
import warnings
from multiprocessing import Pool
from pathlib import Path

import numpy as np
import pandas as pd
import xarray as xr

REPO = Path(__file__).resolve().parents[1]
_spec = importlib.util.spec_from_file_location("forecast_eval", REPO / "src" / "forecast_eval.py")
fe = importlib.util.module_from_spec(_spec)
_spec.loader.exec_module(fe)
de = fe.de

DRIFTERS = REPO / "data" / "drifters" / "gdp_hourly_2018-01-01_2025-01-01.csv"
# name: (first hour, last hour, HYCOM, ERA5 wind, HF radar or None). Downloads: docs/pipeline.md, step L13.
PERIODS = {
    "oct21": ("2021-10-18 00:00", "2021-10-28 23:00", "fixtures/hycom_20211018.nc", "data/era5_wind_20211018.nc",
              "fixtures/hfr_20211018.nc"),
    "nov21": ("2021-11-08 00:00", "2021-12-15 23:00", "data/hycom_20211108.nc", "data/era5_wind_20211108.nc", None),
    "jan20": ("2020-01-11 00:00", "2020-03-31 23:00", "data/hycom_20200111.nc", "data/era5_wind_20200111.nc", None),
    "apr22": ("2022-04-15 00:00", "2022-05-15 23:00", "data/hycom_20220415.nc", "data/era5_wind_20220415.nc", None),
    "aug22": ("2022-08-24 00:00", "2022-10-23 23:00", "data/hycom_20220824.nc", "data/era5_wind_20220824.nc", None),
}
WINDAGES = (0.0, 0.005, 0.01, 0.02, 0.03)
K = 10.0
PARTICLES = 100
HOURS = 24
MARGIN_DEG = 0.3          # window start must be this far inside the model box


def tracks(csv, t0, t1):
    t = pd.read_csv(csv, parse_dates=["time"])
    t["time"] = t["time"].dt.floor("h").dt.tz_localize(None)
    t = t[(t.time >= t0) & (t.time <= t1)]
    lost = pd.to_datetime(t.groupby("id")["drogue_lost_date"].first(), utc=True).dt.tz_localize(None)
    return ({i: g.drop_duplicates("time").set_index("time")[["lat", "lon"]].sort_index() for i, g in t.groupby("id")},
            lost)


def along_cross(dx, dy, wu, wv):
    """Split the vector (dx, dy) into the part along the wind (wu, wv) and the part 90 deg to its left."""
    s = np.hypot(wu, wv)
    if not s > 0:
        return np.nan, np.nan
    ex, ey = wu / s, wv / s
    return dx * ex + dy * ey, -dx * ey + dy * ex


def error_vector_km(clon, clat, olon, olat):
    """East and north km from the forecast centroid to the drifter."""
    return (olon - clon) * 111.195 * np.cos(np.radians(olat)), (olat - clat) * 111.195


def windows_for(period, quick=False):
    t0, t1, model, wind, radar = PERIODS[period]
    with xr.open_dataset(REPO / model) as m:
        box = float(m.lat.min()), float(m.lat.max()), float(m.lon.min()), float(m.lon.max())
    trk, lost = tracks(DRIFTERS, pd.Timestamp(t0), pd.Timestamp(t1))
    out = []
    for i, tr in trk.items():
        for s in de.windows(tr, HOURS, 6):
            la, lo = tr.loc[s, "lat"], tr.loc[s, "lon"]
            if box[0] + MARGIN_DEG <= la <= box[1] - MARGIN_DEG and box[2] + MARGIN_DEG <= lo <= box[3] - MARGIN_DEG:
                d = lost.get(i)
                out.append((period, int(i), s, "undrogued" if pd.notna(d) and s >= d else "drogued_or_not_stated",
                            tr.loc[s:s + pd.Timedelta(hours=HOURS)]))
    return out[:6] if quick else out


def run_window(task):
    period, i, start, drogue, obs, leeway = task
    logging.getLogger("opendrift").setLevel(logging.ERROR)
    warnings.filterwarnings("ignore")
    t0, t1, model, wind, radar = PERIODS[period]
    olon, olat = obs["lon"].values, obs["lat"].values
    with xr.open_dataset(REPO / wind) as w:
        wi = w[["x_wind", "y_wind"]].interp(time=xr.DataArray(obs.index.values, dims="p"),
                                            lat=xr.DataArray(olat, dims="p"), lon=xr.DataArray(olon, dims="p"))
        wu, wv = float(wi.x_wind.mean()), float(wi.y_wind.mean())
    base = {"period": period, "id": i, "start": str(start), "drogue": drogue, "wind_u": wu, "wind_v": wv,
            "wind_speed": float(np.hypot(wu, wv))}
    setups = [(f"windage_{w:.3f}", [model] + ([wind] if w > 0 else []), w, None) for w in WINDAGES]
    if radar:
        setups.append(("radar+model", [radar, model], 0.0, None))
    if leeway:
        setups.append(("leeway_piw", [model, wind], 0.0, fe.LEEWAY_PIW))
    rows = [{**base, "setup": "no_motion", **fe.no_motion_row(obs, HOURS),
             **dict(zip(("err_along_km", "err_cross_km"),
                        along_cross(*error_vector_km(olon[0], olat[0], olon[-1], olat[-1]), wu, wv)))}]
    for name, readers, w, obj in setups:
        plon, plat = fe.run([str(REPO / r) for r in readers], olon[0], olat[0], start, HOURS, K, w, False,
                            number=PARTICLES, object_type=obj)
        sc = de.score_window(plon, plat, obs, HOURS)
        clon, clat = np.nanmean(plon[:, -1]), np.nanmean(plat[:, -1])
        dx, dy = error_vector_km(clon, clat, olon[-1], olat[-1])
        al, cr = along_cross(dx, dy, wu, wv)
        rows.append({**base, "setup": name, "windage": w, **{k: sc[k] for k in sc if k.startswith("sep_") or k == "skill"},
                     "err_east_km": dx, "err_north_km": dy, "err_along_km": al, "err_cross_km": cr})
    return rows


def summarize(df, by):
    return (df.groupby(by + ["setup"], sort=False)
              .agg(windows=("sep_km_24h", "size"), drifters=("id", "nunique"),
                   mean_sep_km_24h=("sep_km_24h", "mean"), median_sep_km_24h=("sep_km_24h", "median"),
                   mean_sep_km_12h=("sep_km_12h", "mean"), mean_skill=("skill", "mean"),
                   mean_err_along_km=("err_along_km", "mean"), mean_err_cross_km=("err_cross_km", "mean"))
              .round(3).reset_index())


def main(argv=None):
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--periods", nargs="*", default=list(PERIODS))
    ap.add_argument("--leeway", action="store_true", help="also forecast a Leeway person in the water")
    ap.add_argument("--jobs", type=int, default=1)
    ap.add_argument("--quick", action="store_true", help="smoke test: 6 windows per period")
    ap.add_argument("--out", default=str(REPO / "runs" / "results" / "drifter_windows"))
    a = ap.parse_args(argv)
    out = Path(a.out)
    if (out / "summary.json").exists():
        sys.exit(f"{out}/summary.json already exists; not overwriting")
    for p in a.periods:
        missing = [f for f in PERIODS[p][2:] if f and not (REPO / f).exists()]
        if missing:
            sys.exit(f"{p}: missing {missing}; see docs/pipeline.md step L13")
    tasks = [(*w, a.leeway) for p in a.periods for w in windows_for(p, a.quick)]
    print(f"{len(tasks)} windows over {len(a.periods)} periods")
    with Pool(a.jobs) as pool:
        rows = [r for rs in pool.imap(run_window, tasks, chunksize=4) for r in rs]
    df = pd.DataFrame(rows)
    out.mkdir(parents=True, exist_ok=True)
    df.to_csv(out / "windows.csv", index=False)
    summ = pd.concat([summarize(df.assign(period="all"), ["period"]), summarize(df, ["period"]),
                      summarize(df.assign(period="all"), ["period", "drogue"])], ignore_index=True)
    summ.to_csv(out / "summary.csv", index=False)
    best = (df[df.setup.str.startswith("windage_")].groupby(["period", "id", "setup"])["sep_km_24h"].mean()
              .reset_index().sort_values("sep_km_24h").groupby(["period", "id"]).first().reset_index())
    meta = {"periods": {p: PERIODS[p] for p in a.periods}, "windages": WINDAGES, "K": K, "particles": PARTICLES,
            "hours": HOURS, "every_h": 6, "leeway": a.leeway, "quick": a.quick, "windows": len(tasks),
            "best_windage_per_drifter": best.to_dict("records")}
    (out / "summary.json").write_text(json.dumps(meta, indent=2, default=str) + "\n", encoding="utf-8")
    print(summ.to_string(index=False))


if __name__ == "__main__":
    main()
