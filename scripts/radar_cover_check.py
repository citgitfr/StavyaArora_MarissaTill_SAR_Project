"""Which drifters pass through radar coverage? Offline; reads a coarse coverage file (src/data/pull_coastwatch_hfr.py)
and an OSMC drifter CSV (src/data/pull_osmc_drifters.py). Footprint = grid cells with radar at least 25% of the
coverage file's times. Per buoy: positions inside the footprint, days, first..last, the longest run of consecutive
hours inside it, and how often radar was at or next to the buoy at the file's snapshot times (within 1 h).

  python scripts/radar_cover_check.py data/hfr6_cov_east.nc data/drifters/osmc_east_20260901_20261202.csv
"""
import sys, xarray as xr, pandas as pd, numpy as np
cov, drif = sys.argv[1], sys.argv[2]
r = xr.open_dataset(cov); ok = (np.isfinite(r.u) & np.isfinite(r.v)).values; frac = ok.mean(0)
rt = pd.to_datetime(r.time.values).values; lat, lon = r.lat.values, r.lon.values
print(cov, dict(r.sizes), "cells ever with radar", int((frac>0).sum()), ">25%:", int((frac>0.25).sum()))
d = pd.read_csv(drif, parse_dates=["time"]); d["time"] = d.time.dt.tz_localize(None)
dl = abs(lat[1]-lat[0]); do = abs(lon[1]-lon[0])
for b, g in d.groupby("platform_code"):
    g = g[g.latitude.between(lat.min(), lat.max()) & g.longitude.between(lon.min(), lon.max())]
    if len(g) < 20: continue
    ia = np.abs(lat[None]-g.latitude.values[:,None]).argmin(1); io = np.abs(lon[None]-g.longitude.values[:,None]).argmin(1)
    fp = frac[ia, io] > 0.25
    ti = np.abs(rt[None]-g.time.values[:,None]).argmin(1); close = np.abs(rt[ti]-g.time.values) <= np.timedelta64(1,"h")
    hit = np.array([ok[t, max(a-1,0):a+2, max(o-1,0):o+2].any() for t,a,o in zip(ti,ia,io)]) & close
    if fp.sum()==0 and hit.sum()==0: continue
    gi = g[fp]
    h = gi.set_index("time").resample("1h").size() > 0 if len(gi) else pd.Series(dtype=bool)
    runs = (h != h.shift()).cumsum(); longest = int(h[h].groupby(runs[h]).size().max()) if h.any() else 0
    print(f"  {b}: in footprint {int(fp.sum())}/{len(g)} positions, {gi.time.dt.floor('D').nunique()} days, "
          f"{str(gi.time.min())[:13]}..{str(gi.time.max())[:13]}, longest hourly run {longest} h; snapshot hits {int(hit.sum())}/{int(close.sum())}")
