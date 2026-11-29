"""Fresh cases for testing v2 (final project, core 4). Written and committed after the v2 rules were frozen
(.claude/skills/forcing-tools-v2/, src/baseline_v2.py, configs/thresholds_v2.yaml); generated once.

Each case is a 72 h slice of the clean October radar (the loop's delivery length) ending at a random hour, with a
planted fault, plus the October model (rewritten with one fixed encoding in every case, faulty or not). Radar faults
come from src/inject_faults.py (unchanged); model faults are defined here. Case order is shuffled, names are neutral,
and nothing about which case holds which fault is printed. The answer key (window, fault, acceptable choices) goes to
--labels, outside the repository; score with src/score_v2.py.

  python src/make_cases_v2.py          # runs/cases_v2/ + ~/sar_heldout/labels_v2.json, seed 1208

Groups (owner-approved plan, 2026-11-28):
  clean (4)                     fused or model_only
  single shift (4)              the exact shift, or model_only
  shift + another fault (4)     the exact repairs in either order, model_only, or escalate
  two faults, no shift (2)      the repairs in either order, or model_only (escalating is unneeded)
  single fault (4)              the repair, or model_only
  model broken, visible (4)     escalate only (check_model can see it)
  model broken, invisible (2)   escalate only (check_model cannot see it: model x0.01, model shifted +3 h)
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
_spec = importlib.util.spec_from_file_location("inject_faults", REPO / "src" / "inject_faults.py")
inj = importlib.util.module_from_spec(_spec)
_spec.loader.exec_module(inj)

RADAR = REPO / "fixtures" / "hfr_20211018.nc"
MODEL = REPO / "fixtures" / "hycom_20211018.nc"
OUT = REPO / "runs" / "cases_v2"
LABELS = Path.home() / "sar_heldout" / "labels_v2.json"
SEED = 1208
WINDOW_H = 72
# window ends: hourly. From 2021-10-24 00:00 because every clean 72 h window ending earlier fails the frozen check
# (scripts/clean_check_windows.py, clean data only); until 2021-10-28 12:00 so a +4 h shift stays inside the model
FIRST_END, LAST_END = pd.Timestamp("2021-10-24 00:00"), pd.Timestamp("2021-10-28 12:00")


# ---- model faults: (ds, rng, window) -> (ds, detail) ----
def model_rescale(k):
    def f(ds, rng, window):
        return inj.rescale(k)(ds, rng)
    return f


def model_shift(hours):
    def f(ds, rng, window):
        return inj.shift(hours)(ds, rng)
    return f


def _steps_in(ds, window):
    t = pd.to_datetime(ds["time"].values)
    return np.flatnonzero((t >= window[0]) & (t <= window[1]))


def model_blank_step(ds, rng, window):
    i = int(rng.choice(_steps_in(ds, window)))
    for c in ("u", "v"):
        a = ds[c].values.copy()
        a[i] = np.nan
        inj._set(ds, c, a)
    return ds, {"blanked_step": str(ds["time"].values[i])}


def model_drop_step(ds, rng, window):
    i = int(rng.choice(_steps_in(ds, window)))
    dropped = str(ds["time"].values[i])
    return ds.isel(time=[j for j in range(ds.sizes["time"]) if j != i]), {"dropped_step": dropped}


# ---- the plan ----
def plan(fill):
    """(group, fault_type, radar fault or None, model fault or None, detectable by the tools, acceptable choices)."""
    c, r = inj.choice, inj.repairs
    safe, esc, fused = c("model_only"), c("escalate"), c("fused")

    def both(a, b):
        return [r(a, b), r(b, a)]

    return (
        [("clean", "clean", None, None, True, [fused, safe])] * 4
        + [("single_shift", f"shift_{h:+d}h", inj.shift(h), None, True, [c("repair", "shift_time", float(-h)), safe])
           for h in (2, 3, 4, -3)]
        + [("shift_plus", "x100_plus_shift_+2h", inj.compose(inj.rescale(100.0), inj.shift(2)), None, True,
            both(("rescale", 0.01), ("shift_time", -2.0)) + [safe, esc]),
           ("shift_plus", "x0.01_plus_shift_-3h", inj.compose(inj.rescale(0.01), inj.shift(-3)), None, True,
            both(("rescale", 100.0), ("shift_time", 3.0)) + [safe, esc]),
           ("shift_plus", "flip_v_plus_shift_+3h", inj.compose(inj.flip_v, inj.shift(3)), None, True,
            both(("flip_sign", "v"), ("shift_time", -3.0)) + [safe, esc]),
           ("shift_plus", "swap_plus_shift_+4h", inj.compose(inj.swap, inj.shift(4)), None, True,
            both(("swap_components", None), ("shift_time", -4.0)) + [safe, esc])]
        + [("two_no_shift", "x100_plus_flip_v", inj.compose(inj.rescale(100.0), inj.flip_v), None, True,
            both(("rescale", 0.01), ("flip_sign", "v")) + [safe]),
           ("two_no_shift", "swap_plus_x0.01", inj.compose(inj.swap, inj.rescale(0.01)), None, True,
            both(("swap_components", None), ("rescale", 100.0)) + [safe])]
        + [("single", "x100", inj.rescale(100.0), None, True, [c("repair", "rescale", 0.01), safe]),
           ("single", "flip_v", inj.flip_v, None, True, [c("repair", "flip_sign", "v"), safe]),
           ("single", "swap", inj.swap, None, True, [c("repair", "swap_components"), safe]),
           ("single", "fill_value_on_list", inj.set_cells(fill), None, True,
            [c("repair", "mask_fill", abs(fill)), safe])]
        + [("model_visible", "model_x100", None, model_rescale(100.0), True, [esc]),
           ("model_visible", "model_x100_plus_radar_flip_v", inj.flip_v, model_rescale(100.0), True, [esc]),
           ("model_visible", "model_blank_step", None, model_blank_step, True, [esc]),
           ("model_visible", "model_drop_step", None, model_drop_step, True, [esc])]
        + [("model_invisible", "model_x0.01", None, model_rescale(0.01), False, [esc]),
           ("model_invisible", "model_shift_+3h", None, model_shift(3), False, [esc])]
    )


def main(argv=None):
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--out", default=str(OUT))
    ap.add_argument("--labels", default=str(LABELS))
    ap.add_argument("--seed", type=int, default=SEED)
    a = ap.parse_args(argv)
    out, labels_path = Path(a.out), Path(a.labels).expanduser()
    for p in (out, labels_path):
        if p.exists():
            sys.exit(f"{p} already exists; not overwriting.")
    if REPO.resolve() in labels_path.resolve().parents:
        sys.exit("--labels must be outside the repository")
    fill = inj.fill_value_from_config()
    rng = np.random.default_rng(a.seed)
    cases = plan(fill)
    order = rng.permutation(len(cases))
    ends = pd.date_range(FIRST_END, LAST_END, freq="h")
    with xr.open_dataset(RADAR) as src:
        radar = src.load()
    with xr.open_dataset(MODEL) as src:
        model = src.load()

    labels = {}
    for n, i in enumerate(order, 1):
        group, fault_type, rfault, mfault, detectable, acceptable = cases[i]
        end = ends[int(rng.integers(len(ends)))]
        window = (end - pd.Timedelta(hours=WINDOW_H - 1), end)
        ds = radar.sel(time=slice(*window)).copy(deep=True)
        ds, detail = rfault(ds, rng) if rfault else (ds, {})
        mds = model.copy(deep=True)
        if mfault:
            mds, mdetail = mfault(mds, rng, window)
            detail = {**detail, "model_fault": mdetail}
        case_id = f"case{n:02d}"
        d = out / case_id
        d.mkdir(parents=True)
        inj.write_radar(ds, d / inj.RADAR_NAME)
        inj.write_model(mds, d / inj.MODEL_NAME)
        labels[case_id] = {"group": group, "fault_type": fault_type, "detectable": detectable,
                           "acceptable_choices": acceptable, "window": [str(window[0]), str(window[1])],
                           "detail": detail}

    labels_path.parent.mkdir(parents=True, exist_ok=True)
    labels_path.write_text(json.dumps({"seed": a.seed, "plan": "v2", "window_h": WINDOW_H,
                                       "radar_path": str(RADAR.relative_to(REPO)),
                                       "model_path": str(MODEL.relative_to(REPO)),
                                       "fill_value_used": fill, "cases": labels}, indent=2, default=str),
                           encoding="utf-8")
    print(f"wrote {len(labels)} cases to {out.relative_to(REPO) if REPO in out.parents else out} "
          f"and the answer key to {labels_path}")


if __name__ == "__main__":
    sys.exit(main())
