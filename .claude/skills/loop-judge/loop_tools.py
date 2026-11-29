"""Loop tools (final project, core 1): compare a new radar delivery with the radar used in earlier search periods.

Deterministic, numpy/xarray only. Prints one JSON object. The state file is written by the loop runner, never by the
agent: {"scenario", "period", "t0", "period_h", "history": [{"period", "t_start", "t_end", "choice", "repair",
"reforecast", "radar_file" (path or null)}, ...]} for periods 1..k-1.

  python .claude/skills/loop-judge/loop_tools.py history --state <state.json> --radar <radar file now approved>

For every earlier period j, over that period's hours [t_start, t_end]:
  radar_file given (radar was used): n_hours (hours present in both files), rms_diff (sqrt mean of du^2 + dv^2 over
    cells valid in both, file units), speed_ratio (median speed new / median speed earlier), same (rms_diff <=
    SAME_RMS and every hour present)
  radar_file null (no radar was used): new_valid_fraction (share of the new file's cells with data in those hours,
    relative to its own grid) -- the radar now on hand covers a period that was forecast with the model only
summary: periods_without_radar, periods_differing (radar used but not "same").
"""
import argparse
import json
import math
import sys
from pathlib import Path

import numpy as np
import pandas as pd
import xarray as xr

SAME_RMS = 1e-3      # m/s; overlapping deliveries of the same clean feed are identical, so any real change is larger


def _load(path, t0, t1):
    with xr.open_dataset(path) as ds:
        ds = ds[["u", "v"]].transpose("time", "lat", "lon").load()
    hours = pd.date_range(t0, t1, freq="h")
    have = [h for h in hours if h in pd.DatetimeIndex(ds["time"].values)]
    return ds.sel(time=have), len(hours)


def _num(x):
    return None if x is None or not math.isfinite(x) else float(f"{x:.4g}")


def compare(new_path, old_path, t0, t1):
    a, n_want = _load(new_path, t0, t1)
    b, _ = _load(old_path, t0, t1)
    common = np.intersect1d(a["time"].values, b["time"].values)
    out = {"n_hours": int(common.size), "n_hours_period": n_want}
    if not common.size or a["u"].shape[1:] != b["u"].shape[1:]:
        return {**out, "rms_diff": None, "speed_ratio": None, "same": False,
                "note": "no shared hours" if not common.size else "different grids"}
    a, b = a.sel(time=common), b.sel(time=common)
    ok = np.isfinite(a["u"].values) & np.isfinite(a["v"].values) & np.isfinite(b["u"].values) & np.isfinite(b["v"].values)
    if not ok.any():
        return {**out, "rms_diff": None, "speed_ratio": None, "same": False, "note": "no shared valid cells"}
    du = a["u"].values[ok] - b["u"].values[ok]
    dv = a["v"].values[ok] - b["v"].values[ok]
    rms = float(np.sqrt(np.mean(du ** 2 + dv ** 2)))
    sa = np.median(np.hypot(a["u"].values[ok], a["v"].values[ok]))
    sb = np.median(np.hypot(b["u"].values[ok], b["v"].values[ok]))
    return {**out, "rms_diff": _num(rms), "speed_ratio": _num(sa / sb) if sb > 0 else None,
            "same": bool(rms <= SAME_RMS and common.size == n_want)}


def coverage(new_path, t0, t1):
    a, n_want = _load(new_path, t0, t1)
    ok = np.isfinite(a["u"].values) & np.isfinite(a["v"].values)
    return {"n_hours": int(a.sizes["time"]), "n_hours_period": n_want,
            "new_valid_fraction": _num(float(ok.mean())) if ok.size else None}


def history(state_path, radar):
    st = json.loads(Path(state_path).read_text(encoding="utf-8"))
    rows = []
    for h in st["history"]:
        t0, t1 = pd.Timestamp(h["t_start"]), pd.Timestamp(h["t_end"])
        row = {"period": h["period"], "t_start": h["t_start"], "t_end": h["t_end"], "choice": h["choice"],
               "radar_used": h.get("radar_file") is not None}
        row.update(compare(radar, h["radar_file"], t0, t1) if h.get("radar_file") else coverage(radar, t0, t1))
        rows.append(row)
    return {"tool": "history", "state": str(state_path), "radar": str(radar), "period_now": st["period"],
            "same_rms_m_s": SAME_RMS, "periods": rows,
            "summary": {"periods_without_radar": sum(not r["radar_used"] for r in rows),
                        "periods_differing": sum(r["radar_used"] and not r["same"] for r in rows)}}


def main(argv=None):
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    sub = ap.add_subparsers(dest="cmd", required=True)
    a = sub.add_parser("history")
    a.add_argument("--state", required=True)
    a.add_argument("--radar", required=True)
    args = ap.parse_args(argv)
    code = 0
    try:
        res = history(args.state, args.radar)
    except (OSError, ValueError, KeyError) as e:
        res = {"tool": args.cmd, "state": args.state, "radar": args.radar, "error": str(e)}
        code = 2
    print(json.dumps(res, indent=2))
    return code


if __name__ == "__main__":
    sys.exit(main())
