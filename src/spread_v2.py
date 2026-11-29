"""Final project, spread: a constant spread vs one that grows where radar and model disagree. LLM-free.
Pre-registered 2026-11-29, before any test window was looked at (owners chose to test both).

The October drifter (the only one with radar), 24 h windows every 6 h, split as everywhere (fe.DEF_SPLIT): TUNE =
windows ending at or before the split, TEST = windows starting at or after it. For each window, two forecasts from
the drifter's start position, OceanDrift, no wind, K = 10 m2/s (so the cloud is the deterministic track):
  blend   hard_switch file (radar where it has data, model elsewhere), as in the search and the loop
  model   HYCOM only
  miss_h  distance blend centre -> drifter at h hours;  gap_h  distance blend centre -> model centre at h hours
Spread: the linear spread (each particle a constant random velocity, sd sigma m/s per axis, spread sd = sigma t):
  constant       sigma = c
  disagreement   sigma = a + b * g, g = gap_24 / 24 h in m/s (the radar-model disagreement as a speed); where no
                 radar is used, g = the median g of the TUNE windows
Fit at 24 h on TUNE only, as src/spread_calibration.py: a window is contained in the X% area if miss <= q_X * sigma t
(2-D Gaussian disc), minimizing |in50 - 0.5| + |in90 - 0.9|; ties go to the smaller b, then the smaller a (c).
Judged on TEST only: containment at 6, 12, 24 h; and with --search, one search at 12 and 24 h (src/search.py,
greedy and iamsar, 1 and 3 assets) on clouds with each spread, next to Lab 4's hard_switch at K = 3200.

  python src/spread_v2.py                  (~5 min: forecasts, fit, containment)
  python src/spread_v2.py --search         (+ ~10 min: the search test)
Outputs (never overwritten): runs/results/spread_v2/{windows.csv, summary.json, search.csv}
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


def _load(name, rel):
    spec = importlib.util.spec_from_file_location(name, REPO / rel)
    mod = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(mod)
    return mod


fe = _load("forecast_eval", "src/forecast_eval.py")
se_ = _load("search_eval", "src/search_eval.py")
bl, de = se_.bl, fe.de
HOURS = (6, 12, 24)
K_TRACK = 10.0
Q = {50: np.sqrt(-2 * np.log(0.5)), 90: np.sqrt(-2 * np.log(0.1))}
SIGMAS = np.round(np.arange(0.01, 0.501, 0.005), 3)           # m/s, as spread_calibration.py
BS = np.round(np.arange(0.0, 3.001, 0.05), 2)                 # sigma per unit of disagreement speed
HARD = REPO / "runs" / "work" / "blend" / "ensemble" / "ens_hard_switch.nc"


def centre(plon, plat, h):
    return float(np.nanmean(plon[:, h])), float(np.nanmean(plat[:, h]))


def window_rows(track, starts, files, split):
    rows = []
    for s in starts:
        obs = track.loc[s:s + pd.Timedelta(hours=24)]
        lon0, lat0 = obs["lon"].iloc[0], obs["lat"].iloc[0]
        b = fe.run([str(HARD), files["model"]], lon0, lat0, s, 24, K_TRACK, 0.0, False)
        m = fe.run([files["model"]], lon0, lat0, s, 24, K_TRACK, 0.0, False)
        r = {"start": str(s), "set": "tune" if s + pd.Timedelta(hours=24) <= split else "test"}
        for h in HOURS:
            bc, mc = centre(*b, h), centre(*m, h)
            r[f"miss_km_{h}h"] = float(de.haversine_km(*bc, obs["lon"].iloc[h], obs["lat"].iloc[h]))
            r[f"gap_km_{h}h"] = float(de.haversine_km(*bc, *mc))
        rows.append(r)
    return pd.DataFrame(rows)


def gspeed(gap_km_24h):
    """Radar-model disagreement as a speed, m/s."""
    return np.asarray(gap_km_24h) * 1000.0 / (24 * 3600.0)


def rates(miss_km, sigma, h):
    s_km = np.asarray(sigma) * h * 3.6                       # sigma m/s * h hours -> km
    out = {f"in{x}": float(np.mean(np.asarray(miss_km) <= q * s_km)) for x, q in Q.items()}
    out |= {f"area{x}_km2": float(np.mean(np.pi * (q * s_km) ** 2)) for x, q in Q.items()}
    return out


def loss(r):
    return abs(r["in50"] - 0.5) + abs(r["in90"] - 0.9)


def fit(tune):
    miss, g = tune["miss_km_24h"].to_numpy(), gspeed(tune["gap_km_24h"])
    c = min(SIGMAS, key=lambda s: (round(loss(rates(miss, s, 24)), 9), s))
    a, b = min(((a, b) for b in BS for a in SIGMAS),
               key=lambda ab: (round(loss(rates(miss, ab[0] + ab[1] * g, 24)), 9), ab[1], ab[0]))
    return {"constant_sigma": float(c), "disagreement_a": float(a), "disagreement_b": float(b),
            "g_median_tune_m_s": float(np.median(g)), "tune_loss_constant": loss(rates(miss, c, 24)),
            "tune_loss_disagreement": loss(rates(miss, a + b * g, 24))}


def sigma_of(p, kind, gap_km_24h=None):
    if kind == "constant":
        return p["constant_sigma"]
    g = p["g_median_tune_m_s"] if gap_km_24h is None else float(gspeed(gap_km_24h))
    return p["disagreement_a"] + p["disagreement_b"] * g


def table(df, p):
    rows = []
    for st in ("tune", "test"):
        d = df[df.set == st]
        for kind in ("constant", "disagreement"):
            sig = np.array([sigma_of(p, kind, x) for x in d["gap_km_24h"]])
            for h in HOURS:
                rows.append({"set": st, "spread": kind, "hours": h, "windows": len(d),
                             "mean_sigma_m_s": float(sig.mean()), **rates(d[f"miss_km_{h}h"], sig, h)})
    return rows


def search_forecasts(files, p, k_hard):
    """name -> f(lon, lat, start, hours) -> particle arrays, for search_eval.evaluate."""
    def lin(kind):
        def f(lon, lat, s, h):
            b = fe.run([str(HARD), files["model"]], lon, lat, s, h, K_TRACK, 0.0, False)
            gap = None
            if kind == "disagreement":
                m = fe.run([files["model"]], lon, lat, s, h, K_TRACK, 0.0, False)
                gap = float(de.haversine_km(*centre(*b, h), *centre(*m, h))) * 24.0 / h
            return fe.linear_spread(*b, sigma_of(p, kind, gap))
        return f
    return {f"hard_switch (K={k_hard:g})":
            lambda lon, lat, s, h: fe.run([str(HARD), files["model"]], lon, lat, s, h, k_hard, 0.0, False),
            f"hard_switch (constant {p['constant_sigma']:g} m/s)": lin("constant"),
            f"hard_switch (disagreement {p['disagreement_a']:g} + {p['disagreement_b']:g} g)": lin("disagreement")}


def main(argv=None):
    import logging
    import warnings
    logging.getLogger("opendrift").setLevel(logging.ERROR)
    warnings.filterwarnings("ignore")
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--radar", default=str(fe.DEF_RADAR))
    ap.add_argument("--model", default=str(fe.DEF_MODEL))
    ap.add_argument("--drifters", default=str(fe.DEF_DRIFTERS))
    ap.add_argument("--id", type=int, default=de.DEF_ID)
    ap.add_argument("--split", default=fe.DEF_SPLIT)
    ap.add_argument("--every", type=int, default=6)
    ap.add_argument("--blend-summary", default=str(REPO / "runs" / "results" / "blend" / "score" / "summary.json"))
    ap.add_argument("--search", action="store_true")
    ap.add_argument("--out", default=str(REPO / "runs" / "results" / "spread_v2"))
    a = ap.parse_args(argv)
    out = Path(a.out)
    if (out / "summary.json").exists():
        sys.exit(f"{out}/summary.json already exists; not overwriting")
    files = {"radar": a.radar, "model": a.model}
    if not HARD.exists():
        bl.blend(files["radar"], files["model"], HARD, {"method": "hard_switch"}, require_check=True)
    with xr.open_dataset(a.radar) as r, xr.open_dataset(a.model) as m:
        t0 = max(pd.Timestamp(r.time.values[0]), pd.Timestamp(m.time.values[0]))
        t1 = min(pd.Timestamp(r.time.values[-1]), pd.Timestamp(m.time.values[-1]))
    track = de.drifter_track(a.drifters, a.id, t0, t1)
    tune_s, test_s = fe.split_windows(de.windows(track, 24, a.every), 24, a.split)
    df = window_rows(track, list(tune_s) + list(test_s), files, pd.Timestamp(a.split))
    p = fit(df[df.set == "tune"])
    summ = {"split": a.split, "every_hours": a.every, "tune_windows": int((df.set == "tune").sum()),
            "test_windows": int((df.set == "test").sum()), "fit": p, "table": table(df, p)}
    out.mkdir(parents=True, exist_ok=True)
    df.to_csv(out / "windows.csv", index=False)
    print(json.dumps(p, indent=2))
    print(pd.DataFrame(summ["table"]).round(3).to_string(index=False))
    if a.search:
        k_hard = json.loads(Path(a.blend_summary).read_text(encoding="utf-8"))["setups"]["ref: hard_switch blend"]["K"]
        s = se_.evaluate(track, test_s, search_forecasts(files, p, k_hard), [12, 24])
        s.to_csv(out / "search.csv", index=False)
        g = s.groupby(["hours", "assets", "forecast", "planner"], sort=False)["found"].mean().unstack("planner")
        summ["search"] = json.loads(g.reset_index().round(4).to_json(orient="records"))
        print(g.round(3).to_string())
    (out / "summary.json").write_text(json.dumps(summ, indent=2) + "\n", encoding="utf-8")
    print(f"\nwrote {out}")


if __name__ == "__main__":
    sys.exit(main())
