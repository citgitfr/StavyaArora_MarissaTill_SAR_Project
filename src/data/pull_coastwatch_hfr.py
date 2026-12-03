"""Download HF-radar currents from NOAA CoastWatch's ERDDAP (ucsdHfrW2: US West Coast, 2 km, hourly, the same RTV
product as the NCEI files) for a box and dates, and save them in the fixtures' format (u, v in m s-1 with the radar
standard names; dims time, lat, lon; lat ascending). Run this yourself (the agent never touches the network).
CoastWatch keeps only the last ~3 months.

  python src/data/pull_coastwatch_hfr.py --start 2026-09-01T00:00:00Z --end 2026-12-02T00:00:00Z \\
      --box 30.5 34 -123 -116.5 --every 12 --step 3 --out data/hfr_cov_2026.nc     # coverage check, ~10 MB
  python src/data/pull_coastwatch_hfr.py --start ... --end ... --box ... --out data/hfr_<date>.nc   # full detail
Add --server upwell to use the mirror when CoastWatch does not know the dataset (it sometimes drops one while reloading).

--every N keeps every Nth hour; --step N every Nth grid point (coverage checks only). Requests: the dataset
description, the first and last latitude (to get the axis order), the first and last time (the asked dates are
clipped to them), then one file. A refused request prints the server's reason. Logged to data/survey/requests.log.
Never overwrites --out.
"""
import argparse
import io
import sys
import tempfile
from datetime import datetime, timezone
from pathlib import Path

import pandas as pd
import requests
import xarray as xr

REPO = Path(__file__).resolve().parents[2]
SERVERS = {"coastwatch": "https://coastwatch.pfeg.noaa.gov/erddap", "upwell": "https://upwell.pfeg.noaa.gov/erddap"}  # upwell = mirror
LOG = REPO / "data" / "survey" / "requests.log"
STD = {"u": "surface_eastward_sea_water_velocity", "v": "surface_northward_sea_water_velocity"}
TIMEOUT = 900


def get(url, dry):
    if dry:
        print("DRY", url)
        return None
    try:
        r = requests.get(url, timeout=TIMEOUT)
        msg = f"HTTP {r.status_code}, {len(r.content)} bytes"
    except requests.RequestException as e:
        r, msg = None, f"FAILED {type(e).__name__}"
    print(f"{msg:>28}  {url[:140]}")
    if r is not None and r.status_code != 200:
        print("server said:", r.text[:500])                         # ERDDAP explains a 404 in the body
    LOG.parent.mkdir(parents=True, exist_ok=True)
    with open(LOG, "a", encoding="utf-8") as f:
        f.write(f"{datetime.now(timezone.utc):%Y-%m-%d %H:%M:%SZ}\t{msg}\t{url}\n")
    return r if r is not None and r.status_code == 200 else None


def csv(url, dry):
    r = get(url, dry)
    return None if r is None else pd.read_csv(io.StringIO(r.text), skiprows=[1])


def clip(start, end, first, last):
    """Clip the asked window to the dataset's first and last time (ISO strings); stop if they do not overlap."""
    ts, te, tf, tl = (pd.Timestamp(x) for x in (start, end, first, last))
    if te < tf or ts > tl:
        sys.exit(f"asked {start}..{end}, but the dataset has only {first}..{last}")
    iso = lambda t: t.strftime("%Y-%m-%dT%H:%M:%SZ")
    return iso(max(ts, tf)), iso(min(te, tl))


def main(argv=None):
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--server", choices=SERVERS, default="coastwatch")
    ap.add_argument("--dataset", default="ucsdHfrW2")
    ap.add_argument("--start", required=True)
    ap.add_argument("--end", required=True)
    ap.add_argument("--box", nargs=4, type=float, required=True, metavar=("LAT0", "LAT1", "LON0", "LON1"))
    ap.add_argument("--every", type=int, default=1)
    ap.add_argument("--step", type=int, default=1)
    ap.add_argument("--out", required=True)
    ap.add_argument("--dry-run", action="store_true")
    a = ap.parse_args(argv)
    server = SERVERS[a.server]
    out = Path(a.out)
    if out.exists():
        sys.exit(f"{out} exists; not overwriting")
    info = csv(f"{server}/info/{a.dataset}/index.csv", a.dry_run)
    if a.dry_run:
        info = pd.DataFrame({"Row Type": ["dimension"] * 3 + ["variable"] * 2, "Variable Name":
                             ["time", "latitude", "longitude", "water_u", "water_v"], "Attribute Name": [""] * 5,
                             "Value": [""] * 5})
    if info is None:
        sys.exit("could not read the dataset description")
    dims = list(info.loc[info["Row Type"] == "dimension", "Variable Name"])
    names = list(info.loc[info["Row Type"] == "variable", "Variable Name"])
    att = info[info["Attribute Name"] == "standard_name"]
    stdname = dict(zip(att["Variable Name"], att["Value"]))
    pick = {k: next((n for n in names if stdname.get(n) == s), None) for k, s in STD.items()}
    if a.dry_run:
        pick = {"u": "water_u", "v": "water_v"}
    if None in pick.values():
        sys.exit(f"no variables with standard names {STD} (variables: {names}); stopping rather than guessing")
    latn = next(d for d in dims if d.lower().startswith("lat"))
    lonn = next(d for d in dims if d.lower().startswith("lon"))
    print(f"dims {dims}, using {pick}")
    first = csv(f"{server}/griddap/{a.dataset}.csv?{latn}[0]", a.dry_run)
    last = csv(f"{server}/griddap/{a.dataset}.csv?{latn}[last]", a.dry_run)
    descending = (first is not None and last is not None and float(first.iloc[0, 0]) > float(last.iloc[0, 0]))
    start, end = a.start, a.end
    t_first = csv(f"{server}/griddap/{a.dataset}.csv?time[0]", a.dry_run)    # the window rolls: clip to what exists
    t_last = csv(f"{server}/griddap/{a.dataset}.csv?time[last]", a.dry_run)
    if t_first is not None and t_last is not None:
        start, end = clip(a.start, a.end, str(t_first.iloc[0, 0]), str(t_last.iloc[0, 0]))
        print(f"dataset times {t_first.iloc[0, 0]} .. {t_last.iloc[0, 0]}; asking {start} .. {end}")
    lat0, lat1, lon0, lon1 = a.box
    lat = f"[({lat1}):{a.step}:({lat0})]" if descending else f"[({lat0}):{a.step}:({lat1})]"
    sub = {"time": f"[({start}):{a.every}:({end})]", latn: lat, lonn: f"[({lon0}):{a.step}:({lon1})]"}
    idx = "".join(sub.get(d, "[0]") for d in dims)                 # any other dimension (e.g. depth): first level
    r = get(f"{server}/griddap/{a.dataset}.nc?{pick['u']}{idx},{pick['v']}{idx}", a.dry_run)
    if a.dry_run:
        return 0
    if r is None:
        sys.exit("download failed; see data/survey/requests.log")
    with tempfile.NamedTemporaryFile(suffix=".nc", delete=False) as f:
        f.write(r.content)
        tmp = f.name
    with xr.open_dataset(tmp) as ds:
        ds = ds.rename({pick["u"]: "u", pick["v"]: "v", latn: "lat", lonn: "lon"}).load()
    Path(tmp).unlink()
    for d in [d for d in ds["u"].dims if d not in ("time", "lat", "lon")]:
        ds = ds.isel({d: 0})
    ds = ds[["u", "v"]].transpose("time", "lat", "lon").sortby("lat")
    for k in ("u", "v"):
        units = str(ds[k].attrs.get("units", ""))
        if units.replace(" ", "") not in ("ms-1", "m/s", "m.s-1"):
            sys.exit(f"{k} units are {units!r}, not m/s; stopping rather than guessing")
        ds[k].attrs.update(standard_name=STD[k], units="m s-1")
    ds.attrs.update(source="surface ocean velocity field from hf-radar", erddap_dataset=a.dataset,
                    erddap_server=server, subset=f"{start}..{end}, box {a.box}, every {a.every} h, step {a.step}")
    out.parent.mkdir(parents=True, exist_ok=True)
    ds.to_netcdf(out)
    print(f"{dict(ds.sizes)} -> {out}")
    return 0


if __name__ == "__main__":
    sys.exit(main())
