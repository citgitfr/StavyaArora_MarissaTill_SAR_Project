"""Second drifter (2026, buoy 7810689, 6 km radar, ESPC model, ERA5 wind): does radar or wind bring 24 h forecasts
closer to the real drifter? LLM-free. A first look before any search-loop work on 2026.

Forcings  model_only  = [ESPC]
          radar_blend = [clean 6 km radar blended with ESPC (src/blend.py hard_switch: radar where it has data, ESPC
                        elsewhere), ESPC]. The blend is built WITHOUT the frozen check (require_check=False): the
                        check fails on most clean 2026 windows (runs/results/y2026/clean_check_windows.csv), so
                        this is "clean radar as delivered", the perfect-radar reference, not a policy's choice.
Windage   0, 1%, 3% of the ERA5 10 m wind (the buoy's drogue status is not stated).
Windows   24 h, one every --every hours, with a complete hourly drifter track; scored on all of them and on the
          stretch where the drifter is inside the 6 km radar footprint (2026-10-19 17:00 .. 11-01 07:00).
Scores    separation of the particle-cloud centre from the drifter at 6/12/24 h and Liu & Weisberg skill
          (forecast_eval.score_window), K = 0 (500 particles within 50 m: the centre is the forecast track).
          A no-motion reference is included.

  python src/forecast_2026.py                    # about 15 min; writes runs/results/y2026/forecast/
  python src/forecast_2026.py --radar data/hfr6_ny.nc --model data/espc_ny.nc --wind data/era5_wind_ny.nc \
      --drifters data/drifters/drifter_7810651_2026.csv --id 7810651 --start "2026-09-23 00:00" \
      --stretch "2026-09-23 00:00" "2026-11-28 00:00" --work runs/work/y2026_ny --out runs/results/y2026_ny/forecast_6km
"""
import argparse
import json
import logging
import sys
from pathlib import Path

import pandas as pd
import xarray as xr

sys.path.insert(0, str(Path(__file__).resolve().parent))
import blend as bl                                                  # noqa: E402
import drifter_eval as de                                           # noqa: E402
import forecast_eval as fe                                          # noqa: E402

REPO = Path(__file__).resolve().parents[1]
STRETCH = ("2026-10-19 17:00", "2026-11-01 07:00")


def main(argv=None):
    logging.getLogger("opendrift").setLevel(logging.ERROR)
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--radar", default="data/hfr6_20261017.nc")
    ap.add_argument("--model", default="data/espc_20261017.nc")
    ap.add_argument("--wind", default="data/era5_wind_20261017.nc")
    ap.add_argument("--drifters", default="data/drifters/drifter_7810689_2026.csv")
    ap.add_argument("--id", type=int, default=7810689)
    ap.add_argument("--start", default="2026-10-17 00:00")
    ap.add_argument("--end", default="2026-11-28 00:00", help="last hour (ERA5 ends 2026-11-28 03:00)")
    ap.add_argument("--every", type=int, default=6)
    ap.add_argument("--stretch", nargs=2, default=list(STRETCH), metavar=("FROM", "TO"),
                    help="hours where the drifter is under radar (the second summary scores only these windows)")
    ap.add_argument("--windage", type=float, nargs="+", default=[0.0, 0.01, 0.03])
    ap.add_argument("--work", default="runs/work/y2026")
    ap.add_argument("--out", default="runs/results/y2026/forecast")
    a = ap.parse_args(argv)
    out, work = REPO / a.out, REPO / a.work
    if (out / "windows.csv").exists():
        sys.exit(f"{out / 'windows.csv'} exists; not overwriting")
    work.mkdir(parents=True, exist_ok=True)
    t0, t1 = pd.Timestamp(a.start), pd.Timestamp(a.end)

    clean = work / "radar_clean_window.nc"
    if not clean.exists():
        with xr.open_dataset(REPO / a.radar) as r:
            r.sel(time=slice(t0, t1)).load().to_netcdf(clean)
    blended = work / "blend_clean_hard_switch.nc"
    if not blended.exists():
        info = bl.blend(clean, REPO / a.model, blended, {"method": "hard_switch"}, require_check=False)
        print("blend:", json.dumps(info)[:300])

    track = de.drifter_track(REPO / a.drifters, a.id, t0, t1)
    starts = de.windows(track, 24, a.every)
    print(f"{len(starts)} windows of 24 h every {a.every} h")
    model, wind = str(REPO / a.model), str(REPO / a.wind)
    currents = {"model_only": [model], "radar_blend": [str(blended), model]}
    rows = []
    for n, s in enumerate(starts, 1):
        obs = track.loc[s:s + pd.Timedelta(hours=24)]
        in_stretch = pd.Timestamp(a.stretch[0]) <= s and s + pd.Timedelta(hours=24) <= pd.Timestamp(a.stretch[1])
        rows.append({"start": str(s), "in_stretch": in_stretch, "forcing": "no_motion", "windage": 0.0,
                     **fe.no_motion_row(obs, 24)})
        for name, readers in currents.items():
            for w in a.windage:
                plon, plat = fe.run(readers + ([wind] if w > 0 else []), obs["lon"].iloc[0], obs["lat"].iloc[0], s,
                                    24, 0.0, w, False)
                rows.append({"start": str(s), "in_stretch": in_stretch, "forcing": name, "windage": w,
                             **fe.score_window(plon, plat, obs, 24)})
        print(f"  window {n}/{len(starts)} {s}", flush=True)
    df = pd.DataFrame(rows)
    out.mkdir(parents=True, exist_ok=True)
    df.to_csv(out / "windows.csv", index=False)
    summary = {}
    for scope, g in (("all", df), ("radar_stretch", df[df.in_stretch])):
        t = g.groupby(["forcing", "windage"]).agg(windows=("start", "nunique"), mean_sep_km_24h=("sep_km_24h", "mean"),
                                                  median_sep_km_24h=("sep_km_24h", "median"),
                                                  mean_sep_km_12h=("sep_km_12h", "mean"), mean_skill=("skill", "mean"))
        summary[scope] = {f"{f}|{w:g}": {k: round(float(v), 3) for k, v in r.items()} for (f, w), r in t.iterrows()}
        print(f"\n== {scope}\n{t.round(2).to_string()}")
    (out / "summary.json").write_text(json.dumps(summary, indent=2) + "\n", encoding="utf-8")
    print(f"wrote {out}")
    return 0


if __name__ == "__main__":
    sys.exit(main())
