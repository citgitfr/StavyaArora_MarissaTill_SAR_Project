"""How much of the drift error is current error, and how much is missing wind drift? LLM-free.

Method (one of three; the others are the windage sweep and the radar-vs-model contrast in
src/drifter_windows_eval.py): along every drifter track in the periods of drifter_windows_eval.PERIODS,
  v_d   drifter velocity (centred difference of hourly GDP positions)
  v_c   HYCOM current at the drifter's position and hour (October also: HF radar where it has data)
  W     ERA5 10 m wind at the same place and hour
  r     residual = v_d - v_c: what the currents miss
Fit r = a W + b with complex numbers (a: windage magnitude |a| and deflection angle arg(a), positive = to the left of
the wind; b: a constant offset). The share of the residual variance the wind explains, R2, says whether missing wind
drift can account for the error: R2 near 1 means wind-dominated, near 0 means the currents themselves are wrong
(eddies, fronts, model timing) or the motion is tidal or inertial, which neither model nor wind holds.
Done on hourly velocities and on daily means (24 h block averages, which remove most tidal and inertial motion).
Residual sizes are also reported against the wind-drift size a fitted windage would add.

  python src/error_split.py
Outputs (never overwritten): runs/results/error_split/{fits.csv, summary.json}
"""
import argparse
import importlib.util
import json
import sys
from pathlib import Path

import numpy as np
import pandas as pd
import xarray as xr

REPO = Path(__file__).resolve().parents[1]
_spec = importlib.util.spec_from_file_location("drifter_windows_eval", REPO / "src" / "drifter_windows_eval.py")
dw = importlib.util.module_from_spec(_spec)
_spec.loader.exec_module(dw)


def velocities(tr):
    """Hourly velocity (m/s) by centred difference; NaN where the neighbouring hours are missing."""
    tr = tr.asfreq("h")
    lat = np.radians(tr["lat"].values)
    x = np.radians(tr["lon"].values) * dw.de.EARTH_KM * 1000 * np.cos(lat)
    y = lat * dw.de.EARTH_KM * 1000
    u = (np.roll(x, -1) - np.roll(x, 1)) / 7200.0
    v = (np.roll(y, -1) - np.roll(y, 1)) / 7200.0
    u[[0, -1]] = v[[0, -1]] = np.nan
    return tr.assign(u=u, v=v).dropna()


def sample(path, names, obs):
    with xr.open_dataset(REPO / path) as d:
        s = d[list(names)].interp(time=xr.DataArray(obs.index.values, dims="p"),
                                  lat=xr.DataArray(obs["lat"].values, dims="p"),
                                  lon=xr.DataArray(obs["lon"].values, dims="p"))
        return s[names[0]].values.astype(float), s[names[1]].values.astype(float)


def fit(r, w):
    """Complex least squares r = a w + b. Returns |a|, angle (deg, + = left of the wind), R2, rms residual before/after."""
    ok = np.isfinite(r) & np.isfinite(w)
    r, w = r[ok], w[ok]
    if len(r) < 10:
        return None
    A = np.column_stack([w, np.ones_like(w)])
    (a, b), *_ = np.linalg.lstsq(A, r, rcond=None)
    rc = r - r.mean()
    after = r - (a * w + b)
    return {"n": int(len(r)), "windage_pct": float(abs(a) * 100), "angle_deg": float(np.degrees(np.angle(a))),
            "r2": float(1 - np.sum(abs(after) ** 2) / np.sum(abs(rc) ** 2)),
            "rms_residual_m_s": float(np.sqrt(np.mean(abs(r) ** 2))),
            "rms_after_wind_m_s": float(np.sqrt(np.mean(abs(after) ** 2))),
            "rms_wind_drift_m_s": float(np.sqrt(np.mean(abs(a * w) ** 2)))}


def period_rows(period):
    t0, t1, model, wind, radar = dw.PERIODS[period]
    trk, lost = dw.tracks(dw.DRIFTERS, pd.Timestamp(t0), pd.Timestamp(t1))
    rows = []
    for i, tr in trk.items():
        obs = velocities(tr)
        if len(obs) < 24:
            continue
        uc, vc = sample(model, ("u", "v"), obs)
        uw, vw = sample(wind, ("x_wind", "y_wind"), obs)
        d = lost.get(i)
        part = pd.DataFrame({"period": period, "id": int(i), "time": obs.index,
                             "drogue": ["undrogued" if pd.notna(d) and t >= d else "drogued_or_not_stated"
                                        for t in obs.index],
                             "vd": obs["u"].values + 1j * obs["v"].values, "vc": uc + 1j * vc, "w": uw + 1j * vw})
        if radar:
            ur, vr = sample(radar, ("u", "v"), obs)
            part["vr"] = ur + 1j * vr
        rows.append(part)
    return pd.concat(rows, ignore_index=True) if rows else pd.DataFrame()


def daily(df):
    df = df.assign(day=df["time"].dt.floor("D"))
    g = df.groupby(["period", "id", "drogue", "day"])
    out = g[["vd", "vc", "w"] + (["vr"] if "vr" in df else [])].mean()
    return out[g.size() >= 20].reset_index()          # days with at least 20 of 24 hours


def main(argv=None):
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--periods", nargs="*", default=list(dw.PERIODS))
    ap.add_argument("--out", default=str(REPO / "runs" / "results" / "error_split"))
    a = ap.parse_args(argv)
    out = Path(a.out)
    if (out / "summary.json").exists():
        sys.exit(f"{out}/summary.json already exists; not overwriting")
    hourly = pd.concat([period_rows(p) for p in a.periods], ignore_index=True)
    res = []
    for scale, df in (("hourly", hourly), ("daily", daily(hourly))):
        groups = [("all", "all", df)] + [(p, "all", g) for p, g in df.groupby("period")] + \
                 [("all", dr, g) for dr, g in df.groupby("drogue")]
        for p, dr, g in groups:
            for cur in ("vc", "vr"):
                if cur not in g or g[cur].isna().all():
                    continue
                h = g[np.isfinite(g[cur]) & np.isfinite(g["w"])]
                f = fit((h["vd"] - h[cur]).values, h["w"].values)
                if f:
                    res.append({"scale": scale, "period": p, "drogue": dr,
                                "current": "hycom" if cur == "vc" else "hf_radar", "drifters": h["id"].nunique(),
                                "rms_drifter_m_s": float(np.sqrt(np.mean(abs(h["vd"]) ** 2))),
                                "rms_current_m_s": float(np.sqrt(np.mean(abs(h[cur]) ** 2))), **f})
    fits = pd.DataFrame(res).round(4)
    out.mkdir(parents=True, exist_ok=True)
    fits.to_csv(out / "fits.csv", index=False)
    (out / "summary.json").write_text(json.dumps({"periods": a.periods, "fits": fits.to_dict("records")}, indent=2)
                                      + "\n", encoding="utf-8")
    print(fits.to_string(index=False))


if __name__ == "__main__":
    main()
