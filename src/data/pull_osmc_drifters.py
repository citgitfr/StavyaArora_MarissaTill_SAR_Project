"""Download near-real-time drifting-buoy tracks (NOAA OSMC ERDDAP, GTS feed) for a box and dates, plus each buoy's
metadata from OceanOPS. Run this yourself (the agent never touches the network). Positions are NOT quality-checked:
this script only saves what the feed says; cleaning happens offline (src/drifters_2026.py).

  python src/data/pull_osmc_drifters.py                      # 2026-09-01..12-02, California box, ~1 MB or less
  python src/data/pull_osmc_drifters.py --dry-run            # print the requests only
  python src/data/pull_osmc_drifters.py --box 38.5 49 -130 -122 --name pnw     # N. California, Oregon, Washington
  python src/data/pull_osmc_drifters.py --box 24 46 -82 -63 --name east        # US East Coast

Requests (3): the dataset's variable list; ID, time and position of every row typed "DRIFTING BUOYS" in the box and
dates; OceanOPS metadata rows for those IDs (one request with a regular expression of the IDs). Every request is
logged to data/survey/requests.log. Never overwrites an output file.
Outputs: data/drifters/osmc_[<name>_]<start>_<end>.csv, data/drifters/osmc_[<name>_]<start>_<end>_meta.csv
"""
import argparse
import io
import sys
from datetime import datetime, timezone
from pathlib import Path
from urllib.parse import quote

import pandas as pd
import requests

REPO = Path(__file__).resolve().parents[2]
SERVER = "https://osmc.noaa.gov/erddap"
DATASET = "OSMC_flattened"
META = "OceanOPS_platform_metadata"
TIMEOUT = 300
LOG = REPO / "data" / "survey" / "requests.log"


def get_csv(url, dry):
    if dry:
        print("DRY", url)
        return None
    try:
        r = requests.get(url, timeout=TIMEOUT)
        msg = f"HTTP {r.status_code}, {len(r.content)} bytes"
    except requests.RequestException as e:
        r, msg = None, f"FAILED {type(e).__name__}"
    print(f"{msg:>28}  {url[:140]}")
    LOG.parent.mkdir(parents=True, exist_ok=True)
    with open(LOG, "a", encoding="utf-8") as f:
        f.write(f"{datetime.now(timezone.utc):%Y-%m-%d %H:%M:%SZ}\t{msg}\t{url}\n")
    if r is None or r.status_code != 200:
        return None
    return pd.read_csv(io.StringIO(r.text), skiprows=[1])          # ERDDAP's second CSV row holds units


def variables(dataset, dry):
    info = get_csv(f"{SERVER}/info/{dataset}/index.csv", dry)
    if info is None:
        return []
    return list(info.loc[info["Row Type"] == "variable", "Variable Name"])


def main(argv=None):
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--start", default="2026-09-01T00:00:00Z")
    ap.add_argument("--end", default="2026-12-02T00:00:00Z")
    ap.add_argument("--box", nargs=4, type=float, default=[31.0, 38.5, -125.0, -117.0],
                    metavar=("LAT0", "LAT1", "LON0", "LON1"))
    ap.add_argument("--name", default="", help="region tag in the output name (default: none, the California box)")
    ap.add_argument("--dry-run", action="store_true")
    a = ap.parse_args(argv)
    tag = (f"{a.name}_" if a.name else "") + f"{a.start[:10]}_{a.end[:10]}".replace("-", "")
    out = REPO / "data" / "drifters" / f"osmc_{tag}.csv"
    out_meta = out.with_name(f"osmc_{tag}_meta.csv")
    for p in (out, out_meta):
        if p.exists():
            sys.exit(f"{p} exists; not overwriting")
    names = variables(DATASET, a.dry_run)
    print(f"{DATASET} variables: {names}")
    want = [v for v in ("platform_code", "platform_type", "time", "latitude", "longitude") if v in names or a.dry_run]
    if not a.dry_run and len(want) < 5:
        sys.exit(f"expected platform_code, platform_type, time, latitude, longitude; found {want}")
    lat0, lat1, lon0, lon1 = a.box
    where = (f'&platform_type="DRIFTING BUOYS"&latitude>={lat0}&latitude<={lat1}&longitude>={lon0}'
             f"&longitude<={lon1}&time>={a.start}&time<={a.end}")
    rows = get_csv(f"{SERVER}/tabledap/{DATASET}.csv?{quote(','.join(want))}{quote(where, safe='&=<>')}", a.dry_run)
    if a.dry_run:
        get_csv(f"{SERVER}/tabledap/{META}.csv?<all variables>&<id>=~\"(id1|id2|...)\"", True)
        return 0
    if rows is None or rows.empty:
        sys.exit("no drifting-buoy rows; see data/survey/requests.log")
    out.parent.mkdir(parents=True, exist_ok=True)
    rows.to_csv(out, index=False)
    print(f"{len(rows)} positions, {rows['platform_code'].nunique()} buoys -> {out}")
    mnames = variables(META, False)
    print(f"{META} variables: {mnames}")
    idvar = next((v for v in ("platform_code", "wmo", "WMO", "ptf_code", "platform_id") if v in mnames), None)
    if idvar is None:
        print("no ID variable in the metadata dataset; skipping metadata")
        return 0
    ids = "|".join(sorted(rows["platform_code"].astype(str).unique()))
    meta = get_csv(f"{SERVER}/tabledap/{META}.csv?{quote(f'&{idvar}=~\"({ids})\"', safe='&=')}", False)
    if meta is None:
        print("metadata request failed; tracks are saved")
        return 0
    meta.to_csv(out_meta, index=False)
    print(f"{len(meta)} metadata rows -> {out_meta}")
    return 0


if __name__ == "__main__":
    sys.exit(main())
