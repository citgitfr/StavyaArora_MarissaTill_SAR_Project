"""Turn one buoy's near-real-time positions (OSMC feed, src/data/pull_osmc_drifters.py) into an hourly track in the
same CSV format as the GDP drifter in fixtures/ (id, time, lat, lon, ...), so the drift code can read it.

  python src/drifters_2026.py                         # buoy 7810689 -> data/drifters/drifter_7810689_2026.csv

The feed's positions are not quality-checked, so this script:
  1. drops exact duplicate times (keeps the mean position);
  2. drops a position if reaching it from BOTH neighbours needs more than --max-speed m/s (a single spike);
  3. interpolates linearly to whole hours, only across gaps of at most --max-gap hours (longer gaps stay missing,
     so the drift code's complete-window test skips them).
Buoy type and drogue status are not stated in the feed; the columns say "not stated". Never overwrites --out.
"""
import argparse
import sys
from pathlib import Path

import numpy as np
import pandas as pd

REPO = Path(__file__).resolve().parents[1]


def speeds(t, lat, lon):
    """Speed (m/s) between consecutive positions."""
    dy = np.diff(lat) * 111_195.0
    dx = np.diff(lon) * 111_195.0 * np.cos(np.radians((lat[1:] + lat[:-1]) / 2))
    dt = np.diff(t).astype("timedelta64[s]").astype(float)
    return np.hypot(dx, dy) / np.maximum(dt, 1.0)


def clean(raw, max_speed=3.0, max_gap=3):
    """raw: DataFrame time, latitude, longitude for one buoy. Returns (hourly DataFrame time, lat, lon; counts)."""
    g = raw.assign(time=pd.to_datetime(raw["time"], utc=True).dt.tz_localize(None))
    g = g.groupby("time", as_index=False)[["latitude", "longitude"]].mean().sort_values("time")
    n0 = len(g)
    t, la, lo = g["time"].values, g["latitude"].values, g["longitude"].values
    s = speeds(t, la, lo)
    into = np.r_[0.0, s]                                  # speed arriving at each point
    out = np.r_[s, 0.0]                                   # speed leaving each point
    spike = (into > max_speed) & (out > max_speed)
    g = g[~spike]
    hours = pd.date_range(g["time"].min().ceil("h"), g["time"].max().floor("h"), freq="h")
    s = g.set_index("time")[["latitude", "longitude"]]
    both = s.reindex(s.index.union(hours)).interpolate(method="time", limit_area="inside")
    # blank interpolated hours that fall in a gap longer than max_gap between real positions
    real = s.index.values
    pos = np.searchsorted(real, hours.values)
    prev = real[np.clip(pos - 1, 0, len(real) - 1)]
    nxt = real[np.clip(pos, 0, len(real) - 1)]
    exact = np.isin(hours.values, real)
    gap = (nxt - prev).astype("timedelta64[m]").astype(float) / 60.0
    keep = exact | (gap <= max_gap)
    h = both.loc[hours][keep].rename(columns={"latitude": "lat", "longitude": "lon"})
    return h.reset_index(names="time"), {"positions": n0, "spikes_dropped": int(spike.sum()), "hours": len(h),
                                          "hours_missing": int((~keep).sum())}


def main(argv=None):
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--raw", default="data/drifters/osmc_20260901_20261202.csv")
    ap.add_argument("--buoy", type=int, default=7810689)
    ap.add_argument("--max-speed", type=float, default=3.0)
    ap.add_argument("--max-gap", type=int, default=3)
    ap.add_argument("--out")
    a = ap.parse_args(argv)
    out = Path(a.out or f"data/drifters/drifter_{a.buoy}_2026.csv")
    if out.exists():
        sys.exit(f"{out} exists; not overwriting")
    raw = pd.read_csv(REPO / a.raw if not Path(a.raw).is_absolute() else a.raw)
    raw = raw[raw["platform_code"] == a.buoy]
    if raw.empty:
        sys.exit(f"no positions for buoy {a.buoy} in {a.raw}")
    h, n = clean(raw, a.max_speed, a.max_gap)
    h.insert(0, "id", a.buoy)
    h["time"] = h["time"].dt.strftime("%Y-%m-%d %H:%M:%S")
    h = h.assign(drogue_lost_date="not stated", typebuoy="not stated", WMO=a.buoy, location_type="not stated")
    out.parent.mkdir(parents=True, exist_ok=True)
    h.to_csv(out, index=False)
    print(f"{n} -> {out}")
    return 0


if __name__ == "__main__":
    sys.exit(main())
