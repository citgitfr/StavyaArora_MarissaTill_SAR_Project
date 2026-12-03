"""Download HF-radar currents from NOAA NDBC's THREDDS server (OPeNDAP), the source NOAA CoastWatch's ERDDAP datasets
ucsdHfrW6 / ucsdHfrE6 are built from (their `sourceUrl`). Use it when ERDDAP does not know the dataset ("Currently
unknown datasetID", seen on both CoastWatch and the upwell mirror on 2026-12-03). Same ~3-month rolling window.
Saves the fixtures' format (u, v in m s-1 with the radar standard names; dims time, lat, lon; lat ascending), like
src/data/pull_coastwatch_hfr.py. Logged to data/survey/requests.log. Never overwrites --out.

  python src/data/pull_ndbc_hfr.py --dataset hfradar_uswc_6km --start 2026-09-08 --end 2026-09-23 \\
      --box 38.6 40.6 -127 -124 --out data/hfr6_mendo_sep.nc
Datasets: hfradar_uswc_6km, hfradar_uswc_2km, hfradar_usegc_6km, hfradar_usegc_2km (US West; US East and Gulf).
"""
import argparse
import sys
from datetime import datetime, timezone
from pathlib import Path

import pandas as pd
import xarray as xr

REPO = Path(__file__).resolve().parents[2]
SERVER = "https://dods.ndbc.noaa.gov/thredds/dodsC"
LOG = REPO / "data" / "survey" / "requests.log"
STD = {"u": "surface_eastward_sea_water_velocity", "v": "surface_northward_sea_water_velocity"}


def log(msg, url):
    LOG.parent.mkdir(parents=True, exist_ok=True)
    with open(LOG, "a", encoding="utf-8") as f:
        f.write(f"{datetime.now(timezone.utc):%Y-%m-%d %H:%M:%SZ}\t{msg}\t{url}\n")


def main(argv=None):
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--dataset", required=True)
    ap.add_argument("--start", required=True)
    ap.add_argument("--end", required=True)
    ap.add_argument("--box", nargs=4, type=float, required=True, metavar=("LAT0", "LAT1", "LON0", "LON1"))
    ap.add_argument("--out", required=True)
    a = ap.parse_args(argv)
    out = Path(a.out)
    if out.exists():
        sys.exit(f"{out} exists; not overwriting")
    url = f"{SERVER}/{a.dataset}"
    try:
        src = xr.open_dataset(url)
    except Exception as e:  # noqa: BLE001 - report any OPeNDAP failure and stop
        log(f"FAILED {type(e).__name__}", url)
        sys.exit(f"could not open {url}: {e}")
    for k in ("u", "v"):
        if src[k].attrs.get("standard_name") != STD[k]:
            sys.exit(f"{k} standard_name is {src[k].attrs.get('standard_name')!r}, not {STD[k]}; stopping")
        units = str(src[k].attrs.get("units", "")).replace(" ", "")
        if units not in ("ms-1", "m/s", "m.s-1"):
            sys.exit(f"{k} units are {units!r}, not m/s; stopping rather than guessing")
    t0, t1 = pd.Timestamp(src.time.values[0]), pd.Timestamp(src.time.values[-1])
    start, end = max(pd.Timestamp(a.start), t0), min(pd.Timestamp(a.end), t1)
    if start > end:
        sys.exit(f"asked {a.start}..{a.end}, but the dataset has only {t0}..{t1}")
    print(f"dataset times {t0} .. {t1}; asking {start} .. {end}")
    lat0, lat1, lon0, lon1 = a.box
    latsl = slice(lat0, lat1) if src.lat.values[0] < src.lat.values[-1] else slice(lat1, lat0)
    ds = src[["u", "v"]].sel(time=slice(start, end), lat=latsl, lon=slice(lon0, lon1)).load()
    log(f"OPeNDAP OK, {ds.nbytes} bytes", f"{url} u,v time {start}..{end} box {a.box}")
    ds = ds.transpose("time", "lat", "lon").sortby("lat")
    for k in ("u", "v"):
        ds[k].attrs = {"standard_name": STD[k], "units": "m s-1"}
    ds.attrs.update({k: v for k, v in src.attrs.items() if isinstance(v, (str, int, float))})
    ds.attrs.update(source="surface ocean velocity field from hf-radar", sourceUrl=url,
                    subset=f"{start}..{end}, box {a.box}")
    out.parent.mkdir(parents=True, exist_ok=True)
    ds.to_netcdf(out)
    print(f"{dict(ds.sizes)} -> {out}")
    return 0


if __name__ == "__main__":
    sys.exit(main())
