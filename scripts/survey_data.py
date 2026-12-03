"""Read-only survey of what data exists (radar, drifters, model currents). Run this yourself: the agent never touches
the network. It asks servers only for catalogs, dataset descriptions and, for drifters, one summary row per drifter
(first and last time in the box, drogue status). No data files are downloaded. Answers go to data/survey/ (gitignored).

  python scripts/survey_data.py catalog       # ~5-15 min: search ERDDAP servers, read each match's time and area
  python scripts/survey_data.py drifters --server <url> --dataset <id> [--start 2023-01-01] [--end 2026-12-31]
                                              # one row per drifter in the box: first/last time, hours, drogue
  python scripts/survey_data.py list --server <url>   # every dataset on one ERDDAP server (id, title), one request
  python scripts/survey_data.py thredds       # list HYCOM's catalog (which model runs exist; dates are in names)
  python scripts/survey_data.py thredds --path ESPC-D-V02/catalog.xml   # look one level down
  python scripts/survey_data.py platform --wmo 7810689   # what one buoy is: GDP 6-hourly QC and OceanOPS metadata
Add --dry-run to print the requests without sending them. Every request and its HTTP status is logged to
data/survey/requests.log. A server that does not answer is logged and skipped.
"""
import argparse
import io
import re
import sys
import xml.etree.ElementTree as ET
from datetime import datetime, timezone
from pathlib import Path
from urllib.parse import quote

import pandas as pd
import requests

REPO = Path(__file__).resolve().parents[1]
OUT = REPO / "data" / "survey"
TIMEOUT = 90
SERVERS = ["https://coastwatch.pfeg.noaa.gov/erddap",        # NOAA CoastWatch West Coast (HF radar copies)
           "https://upwell.pfeg.noaa.gov/erddap",            # its mirror
           "https://erddap.aoml.noaa.gov/gdp/erddap",        # Global Drifter Program
           "https://osmc.noaa.gov/erddap",                   # NOAA observing-system monitoring (near-real-time floats)
           "https://erddap.sccoos.org/erddap",               # Southern California (SCCOOS)
           "https://erddap.cencoos.org/erddap",              # Central and Northern California (CeNCOOS)
           "https://erddap.ioos.us/erddap"]                  # US IOOS
TERMS = ["hfr", "hf radar", "surface currents", "drifter", "drifters", "spotter", "wave buoy", "surface velocity program"]
ATTRS = ["title", "institution", "cdm_data_type", "time_coverage_start", "time_coverage_end",
         "geospatial_lat_min", "geospatial_lat_max", "geospatial_lon_min", "geospatial_lon_max"]
BOX = [31.0, 38.5, -125.0, -117.0]                           # California coast, lat0 lat1 lon0 lon1
CANDIDATES = {"id": ["ID", "id", "drifter_id", "platform_code", "WMO", "wmo", "platform_id", "trajectory"],
              "time": ["time"], "lat": ["latitude", "lat"], "lon": ["longitude", "lon"]}
DROGUE = ["drogue_lost_date", "DrogueLostDate", "drogue_status", "drogue", "drogue_off_date"]
TYPES = ["typebuoy", "platform_type", "buoy_type", "type"]


class Client:
    def __init__(self, dry):
        self.dry = dry
        OUT.mkdir(parents=True, exist_ok=True)
        self.log = open(OUT / "requests.log", "a", encoding="utf-8")

    def get(self, url):
        stamp = datetime.now(timezone.utc).strftime("%Y-%m-%d %H:%M:%SZ")
        if self.dry:
            print("DRY", url)
            return None
        try:
            r = requests.get(url, timeout=TIMEOUT)
            msg = f"HTTP {r.status_code}, {len(r.content)} bytes"
        except requests.RequestException as e:
            r, msg = None, f"FAILED {type(e).__name__}"
        print(f"{msg:>28}  {url[:140]}")
        if r is not None and r.status_code != 200:
            print("      server said:", " ".join(r.text.split())[:300])
        self.log.write(f"{stamp}\t{msg}\t{url}\n")
        self.log.flush()
        return r if r is not None and r.status_code == 200 else None

    def csv(self, url):
        r = self.get(url)
        return None if r is None else pd.read_csv(io.StringIO(r.text), skiprows=[1])  # row 2 holds ERDDAP units


def info_attrs(info):
    g = info[(info["Row Type"] == "attribute") & (info["Variable Name"] == "NC_GLOBAL")]
    vals = dict(zip(g["Attribute Name"], g["Value"]))
    return {a: vals.get(a, "not stated") for a in ATTRS}


def catalog(c):
    rows, seen = [], set()
    for srv in SERVERS:
        for term in TERMS:
            s = c.csv(f"{srv}/search/index.csv?page=1&itemsPerPage=300&searchFor={quote(term)}")
            if s is None:
                continue
            for _, x in s.iterrows():
                key = (srv, x["Dataset ID"])
                if key in seen:
                    continue
                seen.add(key)
                rows.append({"server": srv, "dataset": x["Dataset ID"], "found_by": term,
                             "griddap": isinstance(x.get("griddap"), str) and x.get("griddap", "").startswith("http")})
    df = pd.DataFrame(rows)
    keep = re.compile(r"hfr|radar|current|drift|spotter|wave|buoy|svp|gdp|uv", re.I)
    out = []
    for _, x in df.iterrows():
        info = c.csv(f"{x['server']}/info/{x['dataset']}/index.csv")
        a = info_attrs(info) if info is not None else {k: "info failed" for k in ATTRS}
        if not keep.search(f"{x['dataset']} {a['title']}"):
            continue
        out.append({**x.to_dict(), **a})
    res = pd.DataFrame(out)
    res.to_csv(OUT / "catalog.csv", index=False)
    print(f"\n{len(res)} datasets about radar, currents, drifters or buoys -> {OUT / 'catalog.csv'}")
    if len(res):
        print(res[["server", "dataset", "time_coverage_start", "time_coverage_end", "title"]]
              .assign(server=lambda d: d.server.str.replace("https://", "").str.split("/").str[0])
              .to_string(index=False, max_colwidth=60))


def drifters(c, server, dataset, start, end, box):
    info = c.csv(f"{server}/info/{dataset}/index.csv")
    if info is None:
        sys.exit("could not read the dataset description")
    names = set(info.loc[info["Row Type"] == "variable", "Variable Name"])
    pick = {}
    for k, opts in CANDIDATES.items():
        hit = [o for o in opts if o in names]
        if not hit:
            sys.exit(f"no variable for {k} (tried {opts}; has {sorted(names)}); stopping rather than guessing")
        pick[k] = hit[0]
    lat0, lat1, lon0, lon1 = box
    where = (f"&{pick['lat']}>={lat0}&{pick['lat']}<={lat1}&{pick['lon']}>={lon0}&{pick['lon']}<={lon1}"
             f"&time>={start}&time<={end}")
    base = f"{server}/tabledap/{dataset}.csv?"
    span = c.csv(base + quote(f"{pick['id']},time") + quote(where, safe="&=<>") +
                 "&" + quote(f'orderByMinMax("{pick["id"]},time")'))
    count = c.csv(base + quote(f"{pick['id']},time") + quote(where, safe="&=<>") +
                  "&" + quote(f'orderByCount("{pick["id"]}")'))
    extra = [n for n in DROGUE + TYPES if n in names]
    meta = c.csv(base + quote(",".join([pick["id"], *extra])) + quote(where, safe="&=<>") + "&distinct()") \
        if extra else None
    if span is None:
        sys.exit("no rows (none in the box and dates, or the server refused); see data/survey/requests.log")
    s = span.groupby(pick["id"])["time"].agg(first="min", last="max").reset_index()
    if count is not None:
        s = s.merge(count.rename(columns={"time": "positions"}), on=pick["id"], how="left")
    if meta is not None:
        s = s.merge(meta.drop_duplicates(pick["id"]), on=pick["id"], how="left")
    tag = re.sub(r"\W+", "_", f"{dataset}_{start[:10]}_{end[:10]}")
    s.to_csv(OUT / f"drifters_{tag}.csv", index=False)
    print(f"\nvariables: {pick} + {extra}")
    print(s.sort_values("first").to_string(index=False))
    print(f"\n{len(s)} drifters -> {OUT / f'drifters_{tag}.csv'}")


def list_all(c, server):
    df = c.csv(f"{server}/info/index.csv?page=1&itemsPerPage=100000")
    if df is None:
        sys.exit("no answer")
    keep = [k for k in ("Dataset ID", "Title", "Institution") if k in df.columns]
    name = re.sub(r"\W+", "_", server.replace("https://", ""))
    df[keep].to_csv(OUT / f"list_{name}.csv", index=False)
    print(f"{len(df)} datasets -> {OUT / f'list_{name}.csv'}")


def thredds(c, path):
    url = f"https://tds.hycom.org/thredds/{path}"
    r = c.get(url)
    if r is None:
        sys.exit("no answer")
    root = ET.fromstring(r.content)
    rows = []
    for el in root.iter():
        tag = el.tag.split("}")[-1]
        if tag in ("catalogRef", "dataset"):
            rows.append({"kind": tag, "name": el.get("name") or el.get("{http://www.w3.org/1999/xlink}title"),
                         "href": el.get("{http://www.w3.org/1999/xlink}href") or el.get("urlPath")})
    df = pd.DataFrame(rows)
    name = re.sub(r"\W+", "_", path)
    df.to_csv(OUT / f"thredds_{name}.csv", index=False)
    print(df.to_string(index=False, max_colwidth=80))
    print(f"\n{len(df)} entries -> {OUT / f'thredds_{name}.csv'}")


PLATFORM_SOURCES = [("https://erddap.aoml.noaa.gov/gdp/erddap", "drifter_6hour_qc", ["WMO", "wmo"]),
                    ("https://erddap.aoml.noaa.gov/gdp/erddap", "drifter_hourly_qc", ["WMO", "wmo"]),
                    ("https://osmc.noaa.gov/erddap", "OceanOPS_platform_metadata",
                     ["WMO", "REF", "TELECOM_NUM", "PTF_ID"])]
PLATFORM_BOX = [31.0, 34.0, -121.5, -117.0]                    # where 7810689 drifted (lat0 lat1 lon0 lon1)
PLATFORM_COLS = ["ID", "WMO", "wmo", "expno", "typebuoy", "DeployingCountry", "deploy_date", "deploy_lat",
                 "deploy_lon", "start_date", "end_date", "drogue_lost_date", "typedeath"]


def platform(c, wmo):
    """One buoy's metadata: every distinct row of the descriptive variables whose WMO number matches."""
    for server, dataset, idnames in PLATFORM_SOURCES:
        print(f"\n== {dataset} ({server})")
        info = c.csv(f"{server}/info/{dataset}/index.csv")
        if info is None:
            continue
        names = list(info.loc[info["Row Type"] == "variable", "Variable Name"])
        idvars = [n for n in idnames if n in names]
        if not idvars:
            print(f"no ID variable; variables are {names}")
            continue
        if dataset.startswith("drifter_"):
            cols = [n for n in PLATFORM_COLS if n in names]
        else:                                                      # metadata table: every column, it is one row
            cols = names
        base = f"{server}/tabledap/{dataset}.csv?{quote(','.join(cols))}"
        rows = None
        for idvar in idvars:                                       # the feed's ID may be any of these
            for value in (wmo, f'"{wmo}"'):                        # numeric or text column
                rows = c.csv(base + "&" + quote(f"{idvar}={value}", safe="=") + "&distinct()")
                if rows is not None:
                    break
            if rows is not None:
                break
        if rows is None and "LAST_LOC_LAT" in names:              # fall back: every platform last seen near it
            lat0, lat1, lon0, lon1 = PLATFORM_BOX
            want = [n for n in ("REF", "WMO", "PTF_MODEL", "PTF_TYPE", "PTF_FAMILY", "PROGRAM", "STATUS", "time",
                                "DEPL_LAT", "DEPL_LON", "LAST_LOC_LAT", "LAST_LOC_LON", "LAST_LOC_DATE") if n in names]
            where = (f"&LAST_LOC_LAT>={lat0}&LAST_LOC_LAT<={lat1}&LAST_LOC_LON>={lon0}&LAST_LOC_LON<={lon1}")
            rows = c.csv(f"{server}/tabledap/{dataset}.csv?{quote(','.join(want))}{quote(where, safe='&=<>')}")
            if rows is not None:
                print(f"no ID match; platforms last seen in {PLATFORM_BOX}:")
        if rows is None or rows.empty:
            print(f"no rows for {wmo}")
            continue
        rows.to_csv(OUT / f"platform_{wmo}_{dataset}.csv", index=False)
        print(rows.T.to_string(header=False))


def main(argv=None):
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("what", choices=["catalog", "drifters", "list", "thredds", "platform"])
    ap.add_argument("--server", default="https://erddap.aoml.noaa.gov/gdp/erddap")
    ap.add_argument("--dataset", default="drifter_hourly_qc")
    ap.add_argument("--start", default="2023-01-01T00:00:00Z")
    ap.add_argument("--end", default="2026-12-31T00:00:00Z")
    ap.add_argument("--box", nargs=4, type=float, default=BOX, metavar=("LAT0", "LAT1", "LON0", "LON1"))
    ap.add_argument("--path", default="catalog.xml")
    ap.add_argument("--wmo", default="7810689")
    ap.add_argument("--dry-run", action="store_true")
    a = ap.parse_args(argv)
    c = Client(a.dry_run)
    if a.what == "catalog":
        catalog(c)
    elif a.what == "drifters":
        drifters(c, a.server.rstrip("/"), a.dataset, a.start, a.end, a.box)
    elif a.what == "list":
        list_all(c, a.server.rstrip("/"))
    elif a.what == "platform":
        platform(c, a.wmo)
    else:
        thredds(c, a.path)


if __name__ == "__main__":
    sys.exit(main())
