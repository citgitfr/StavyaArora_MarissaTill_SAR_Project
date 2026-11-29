"""Lab 4, core 3: calibrate the forecast spread on many drifters, so the 50% / 90% areas contain the drifter about
50% / 90% of the time. LLM-free, no OpenDrift runs: it reuses the forecast errors in
runs/results/drifter_windows/windows.csv (HYCOM, no wind, K = 10 m2/s, so the forecast cloud itself is ~1 km wide).

Two spread models, each with one number, added around the forecast centre as an isotropic 2-D Gaussian:
  linear       each particle gets a constant random velocity (sd sigma m/s per axis): spread sd = sigma * t
  random walk  OpenDrift's horizontal diffusivity K (m2/s): spread sd = sqrt(2 K t)  (what Lab 4 used, K = 1600)
For a 2-D Gaussian with sd s, the X% region is the disc of radius s * sqrt(-2 ln(1 - X)), so a window counts as
contained if its centroid-to-drifter distance is inside that radius. Area of the X% disc: pi r^2.

Fit (one number per model) on TUNE periods at 24 h, minimizing |in50 - 0.5| + |in90 - 0.9|; ties go to the smaller
spread. Report on TEST periods at 6, 12 and 24 h. October 2021 (the loop and search drifter) is in neither set and is
reported on its own. Windows overlap, so they are not independent.

  python src/spread_calibration.py
Outputs (never overwritten): runs/results/spread/{summary.json, table.csv}
"""
import argparse
import json
import sys
from pathlib import Path

import numpy as np
import pandas as pd

REPO = Path(__file__).resolve().parents[1]
TUNE, TEST, OWN = ("jan20", "nov21"), ("apr22", "aug22"), ("oct21",)
HOURS = (6, 12, 24)
SIGMAS = np.round(np.arange(0.01, 0.501, 0.005), 3)          # m/s
KS = np.array([10, 50, 100, 200, 400, 800, 1200, 1600, 2400, 3200, 4800, 6400, 9600, 12800], float)  # m2/s
Q = {50: np.sqrt(-2 * np.log(0.5)), 90: np.sqrt(-2 * np.log(0.1))}


def sd_km(model, p, h):
    t = h * 3600.0
    return (p * t if model == "linear" else np.sqrt(2 * p * t)) / 1000.0


def hit_rates(sep, model, p, h):
    s = sd_km(model, p, h)
    return {f"in{x}": float(np.mean(sep <= q * s)) for x, q in Q.items()} | {
        f"area{x}_km2": float(np.pi * (q * s) ** 2) for x, q in Q.items()}


def fit(sep24, model, grid):
    err = [abs(r["in50"] - 0.5) + abs(r["in90"] - 0.9) for r in (hit_rates(sep24, model, p, 24) for p in grid)]
    return float(grid[int(np.argmin(err))])        # argmin returns the first (smallest) on ties


def main(argv=None):
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--windows", default=str(REPO / "runs" / "results" / "drifter_windows" / "windows.csv"))
    ap.add_argument("--out", default=str(REPO / "runs" / "results" / "spread"))
    a = ap.parse_args(argv)
    out = Path(a.out)
    if (out / "summary.json").exists():
        sys.exit(f"{out}/summary.json already exists; not overwriting")
    df = pd.read_csv(a.windows)
    df = df[df.setup == "windage_0.000"]
    tune = df[df.period.isin(TUNE)]
    fitted = {"linear": fit(tune.sep_km_24h.values, "linear", SIGMAS),
              "random_walk": fit(tune.sep_km_24h.values, "random_walk", KS)}
    rows = []
    for name, periods in (("tune", TUNE), ("test", TEST), ("oct21", OWN)):
        sub = df[df.period.isin(periods)]
        for model, p in [*fitted.items(), ("random_walk_lab4", 1600.0)]:
            kind = "linear" if model == "linear" else "random_walk"
            for h in HOURS:
                rows.append({"set": name, "model": model, "param": p, "hours": h, "windows": len(sub),
                             "mean_sep_km": round(float(sub[f"sep_km_{h}h"].mean()), 2),
                             **{k: round(v, 3) for k, v in hit_rates(sub[f"sep_km_{h}h"].values, kind, p, h).items()}})
    tab = pd.DataFrame(rows)
    out.mkdir(parents=True, exist_ok=True)
    tab.to_csv(out / "table.csv", index=False)
    summary = {"tune_periods": TUNE, "test_periods": TEST, "held_out": OWN, "fit_hours": 24,
               "sigma_m_s": fitted["linear"], "K_m2_s": fitted["random_walk"], "source": a.windows,
               "table": json.loads(tab.to_json(orient="records"))}
    (out / "summary.json").write_text(json.dumps(summary, indent=2) + "\n", encoding="utf-8")
    print(f"fitted on {TUNE} at 24 h: linear sigma = {fitted['linear']:g} m/s, random walk K = {fitted['random_walk']:g} m2/s")
    print(tab.to_string(index=False))


if __name__ == "__main__":
    main()
