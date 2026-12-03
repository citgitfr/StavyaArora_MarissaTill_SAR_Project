"""Final project: record the search loop for the web dashboard (src/dashboard/index.html). LLM-free: it replays saved
decisions, like src/final_sim_viz.py, and re-runs the loop of src/sar_loop_v2.py with its `frames` hook.

For each loop scenario with radar, model, wind, a real drifter and saved agent decisions (L1-L6 and M1-M8, October
2021; N1-N8, New York 2026) it writes data/<S>.js, one JavaScript file the page loads with a <script> tag (so the page
also works opened straight from disk, no server):
  per period: the radar delivery as it arrived (every 2nd cell, every 2 h of its 72 h), the model and ERA5 wind over
  the same hours, and per policy (no QC = radar as delivered, v2 loop rule table, loop agent; all with the same
  greedy search plan, currents only as in the loop, no wind): the decision, the radar it handed on (repaired file
  if any), the particles hour by hour, the probability map, the searched cells and P(found);
  the agent's steps, parsed from its transcript (tool command, the numbers the tool returned, its notes, its cost);
  the clean radar, the real drifter and the fault label, shown only when the viewer presses "Reveal truth".
Scenarios are labelled by start time within each region: CA1..CA14 (October 2021, L/M sets) and NY1..NY8 (New York
2026, N set); the source id, e.g. runs/cases_loop_v3/M5, is kept in the data. --region picks oct2021, ny2026 or all.
Fields are stored as base64 int16 (velocities in cm/s, -32768 = no data) to keep a scenario at a few MB.

  python src/dashboard_build.py                       (all 22 scenarios; writes demo_results/dashboard/)
  python src/dashboard_build.py --region ny2026       (only New York, NY1-NY8)
  python src/dashboard_build.py --scenarios M5 N3     (quick)
then open demo_results/dashboard/index.html in a browser.
Needs the rule tables' and the agents' repaired radar files (python src/run_final_demo.py rebuilds them).
"""
import argparse
import base64
import json
import logging
import re
import shutil
import sys
import warnings
from pathlib import Path

import numpy as np
import pandas as pd
import xarray as xr

REPO = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(REPO / "src"))
import final_sim_viz as fv  # noqa: E402  (loads sar_loop_v2, sar_loop, search, drifter_eval)

v2, sl, se, de = fv.v2, fv.sl, fv.se, fv.de
WIND = REPO / "data" / "era5_wind_20211018.nc"
PAGE = REPO / "src" / "dashboard" / "index.html"
NAN16 = -32768
STRIDE = 2            # radar cells
STEP_H = 2            # hours between stored frames
POLICIES = {"no_qc": "No QC (radar as delivered)", "rules": "Rule table v2 (script)", "agent": "Loop agent (Claude)"}


# ---- encoding ---------------------------------------------------------------------------------------------------
def b64(a, dtype):
    return base64.b64encode(np.ascontiguousarray(a, dtype=dtype).tobytes()).decode("ascii")


def enc_cm(a):
    """m/s -> int16 cm/s (clipped), NaN -> -32768."""
    a = np.asarray(a, float) * 100.0
    out = np.where(np.isfinite(a), np.clip(np.round(a), -32767, 32767), NAN16)
    return b64(out, "<i2")


def grid_of(lon, lat):
    lon, lat = np.asarray(lon, float), np.asarray(lat, float)
    return {"lon0": float(lon[0]), "dlon": float(lon[1] - lon[0]), "nx": int(lon.size),
            "lat0": float(lat[0]), "dlat": float(lat[1] - lat[0]), "ny": int(lat.size)}


def field_block(ds, times, uname="u", vname="v", stride=1, box=None):
    """{grid, times, u, v} (u, v: frames x ny x nx, cm/s base64) at the given times (nearest, within 1.5 h)."""
    if box is not None:
        ds = ds.sel(lon=slice(box[0], box[1]), lat=slice(box[2], box[3]))
    ds = ds.isel(lon=slice(None, None, stride), lat=slice(None, None, stride))
    tt = pd.DatetimeIndex(ds.time.values)
    us, vs, kept = [], [], []
    for t in times:
        i = int(np.argmin(np.abs((tt - t).total_seconds())))
        if abs((tt[i] - t).total_seconds()) > 1.5 * 3600:
            continue
        us.append(ds[uname].isel(time=i).values)
        vs.append(ds[vname].isel(time=i).values)
        kept.append(t)
    u, v = np.array(us, float), np.array(vs, float)
    return {"grid": grid_of(ds.lon.values, ds.lat.values), "times": [str(t)[:16] for t in kept],
            "u": enc_cm(u), "v": enc_cm(v),
            "units": str(ds[uname].attrs.get("units", "not stated"))}


def frame_times(radar_path):
    with xr.open_dataset(radar_path) as r:
        tt = pd.DatetimeIndex(r.time.values)
    return list(tt[::-1][::STEP_H][::-1])          # every STEP_H hours, ending at the newest hour


# ---- transcripts -------------------------------------------------------------------------------------------------
SUB = [("check_model", "check_model"), ("repair", "repair"), ("history", "history"), ("compare", "check"),
       ("check", "check"), ("qc", "check")]


def _short(tool, out):
    """A few numbers from a tool's JSON output, for the agent log (all from the tool)."""
    try:
        d = json.loads(out)
    except (ValueError, TypeError):
        return out.strip()[:200] if isinstance(out, str) else ""
    if tool == "check_model" or tool == "check":
        bad = [k for k, t in d.get("tests", {}).items() if isinstance(t, dict) and not t.get("pass", True)]
        s = f"result = {d.get('result')}"
        return s + (f"; failed: {', '.join(bad)}" if bad else "")
    if tool == "compare":
        keys = ("corr_u", "corr_v", "speed_ratio_median", "best_lag_hours", "rms_u", "rms_v")
        return "; ".join(f"{k} = {d[k]}" for k in keys if k in d)
    if tool == "history":
        ps = [f"period {p.get('period')} ({p.get('choice')}): same = {p.get('same')}, rms_diff = {p.get('rms_diff')}"
              for p in d.get("periods", [])]
        return "; ".join(ps) or "no earlier periods"
    if tool == "repair":
        keys = ("op", "result", "out", "repairs_in_folder")
        return "; ".join(f"{k} = {d[k]}" for k in keys if k in d) or json.dumps(d)[:200]
    if tool == "qc":
        return json.dumps(d)[:200]
    return json.dumps(d)[:200]


def parse_transcript(path):
    """[{kind: tool|note|read|write, sub, cmd, out}] and the run's cost, from a stream-json transcript."""
    steps, cost, pending = [], None, {}
    if not path.exists():
        return steps, cost
    for line in path.read_text(encoding="utf-8").splitlines():
        try:
            d = json.loads(line)
        except ValueError:
            continue
        if d.get("type") == "result":
            cost = d.get("total_cost_usd")
        msg = d.get("message")
        if not isinstance(msg, dict) or not isinstance(msg.get("content"), list):
            continue
        for x in msg["content"]:
            t = x.get("type")
            if t == "text" and d.get("type") == "assistant":
                txt = x["text"].strip()
                if txt and not txt.startswith("Base directory for this skill"):
                    steps.append({"kind": "note", "sub": None, "text": txt[:600]})
            elif t == "tool_use":
                inp = x.get("input", {})
                if "command" in inp:
                    cmd = inp["command"]
                    m = re.search(r"\.py\s+(\w+)", cmd)
                    word = m.group(1) if m else ""
                    sub = next((s for w, s in SUB if word == w), "check")
                    st = {"kind": "tool", "sub": sub, "tool": word, "cmd": cmd, "out": ""}
                elif "skill" in inp:
                    st = {"kind": "read", "sub": None, "cmd": f"load skill {inp['skill']}", "out": ""}
                elif "content" in inp:
                    st = {"kind": "write", "sub": "decide", "cmd": f"write {Path(inp.get('file_path', '')).name}",
                          "out": ""}
                elif "file_path" in inp:
                    name = Path(inp["file_path"]).name
                    st = {"kind": "read", "sub": "history" if name == "state.json" else None,
                          "cmd": f"read {name}" + (" (earlier decisions)" if name == "state.json" else ""), "out": ""}
                else:
                    st = {"kind": "read", "sub": None, "cmd": json.dumps(inp)[:120], "out": ""}
                pending[x.get("id")] = st
                steps.append(st)
            elif t == "tool_result":
                st = pending.get(x.get("tool_use_id"))
                if st is not None and st["kind"] == "tool":
                    c = x.get("content")
                    if isinstance(c, list):
                        c = "".join(y.get("text", "") for y in c if isinstance(y, dict))
                    st["out"] = _short(st["tool"], c)
    return steps, cost


# ---- one scenario ------------------------------------------------------------------------------------------------
def plan_block(plan):
    g = plan["grid"]
    p = plan["p"]
    pmax = float(p.max()) if p.size else 1.0
    return {"lon0": float(g.lon0), "lat0": float(g.lat0), "kx": float(g.kx), "km_per_deg": float(se.KM_PER_DEG),
            "xe0": float(g.x_edges[0]), "ye0": float(g.y_edges[0]), "cell_km": float(g.x_edges[1] - g.x_edges[0]),
            "nx": int(p.shape[1]), "ny": int(p.shape[0]), "pmax": pmax,
            "p": b64(np.round(p / pmax * 255), "u1"), "searched": b64(plan["z"] > 0, "u1"),
            "pos_predicted": round(float(plan["pos_predicted"]), 4),
            "area_searched_km2": round(float(plan["area_searched_km2"]), 1)}


def drift_block(f):
    plon, plat = f["hourly"]
    w = np.asarray(f["w_start"], float)
    return {"n": int(plon.shape[0]), "steps": int(plon.shape[1]),
            "lon": b64(np.round(np.asarray(plon) * 1e5), "<i4"), "lat": b64(np.round(np.asarray(plat) * 1e5), "<i4"),
            "w": b64(np.round(w / w.max() * 65535), "<u2"),
            "plan": plan_block(f["plan"]), "pod_truth": round(f["pod_truth"], 4),
            "p_found_cum": round(f["p_found_cum"], 4), "silent_error": bool(f["silent_error"]),
            "reforecast": bool(f["reforecast"])}


def decision_json(results_dir, sid, k):
    p = Path(results_dir) / f"{sid}_p{k}.json"
    return json.loads(p.read_text(encoding="utf-8")) if p.exists() else {}


def build(sid, info, forcing, track, clean, out_dir, label, extra=None):
    key, cases, scen = info
    s = fv.SETS[key]
    cases_dir = Path(s["cases"])
    t0, ph, n = pd.Timestamp(scen["t0"]), int(scen["period_h"]), int(scen["periods"])
    dirs = {"agent": (REPO / "runs" / "results" / "agent" / s["agent"], REPO / "runs" / "work" / "agent" / s["agent"]),
            "rules": s["rules_dirs"]}
    frames, rows = {}, {}
    for pol in POLICIES:
        fr = []
        decide = (v2.old_policy(pol, cases, cases_dir, {}) if pol == "no_qc"
                  else v2.new_policy(*dirs[pol], sid, cases, cases_dir))
        rows[pol] = v2.run_scenario(sid, scen, pol, decide, cases.__getitem__, cases_dir, forcing, track, clean, 0,
                                    None, planner="greedy", frames=fr)
        bad = [r for r in rows[pol] if r["choice"] in ("missing", "repair_file_missing")]
        if bad:
            sys.exit(f"{sid} {pol}: decision or repaired file missing for period(s) {[r['period'] for r in bad]}")
        frames[pol] = fr

    first = cases_dir / cases[1] / "radar.nc"
    with xr.open_dataset(first) as r:
        rbox = (float(r.lon.min()), float(r.lon.max()), float(r.lat.min()), float(r.lat.max()))
    box = (rbox[0] - 0.25, rbox[1] + 0.25, rbox[2] - 0.25, rbox[3] + 0.25)
    with xr.open_dataset(cases_dir / cases[1] / "model.nc") as m:
        mm = m.sel(lon=slice(box[0], box[1]), lat=slice(box[2], box[3]))
        land = ~np.isfinite(mm["u"].isel(time=0).values)
        land_block = {"grid": grid_of(mm.lon.values, mm.lat.values), "mask": b64(land, "u1")}
    wind = xr.open_dataset(WIND).rename({"x_wind": "u", "y_wind": "v"}) if WIND.exists() else None

    periods, all_times = [], set()
    for k in range(1, n + 1):
        case = cases[k]
        radar = cases_dir / case / "radar.nc"
        times = frame_times(radar)
        all_times.update(times)
        ta, tb = t0 + pd.Timedelta(hours=ph * (k - 1)), t0 + pd.Timedelta(hours=ph * k)
        with xr.open_dataset(radar) as r:
            delivery = field_block(r.load(), times, stride=STRIDE)
            full = r[["u", "v"]].load()
            ok = np.isfinite(full["u"].values)
            cov = [round(float(ok[i].mean()) * 100, 1) for i in range(ok.shape[0])]
            delivery["coverage_hourly"] = cov
            delivery["coverage_times"] = [str(t)[:16] for t in pd.DatetimeIndex(full.time.values)]
        with xr.open_dataset(cases_dir / case / "model.nc") as m:
            model = field_block(m.load(), times, box=box)
        wnd = field_block(wind, times, box=(box[0] - 0.5, box[1] + 0.5, box[2] - 0.5, box[3] + 0.5)) if wind else None
        pol_out = {}
        for pol in POLICIES:
            f = frames[pol][k - 1]
            row = rows[pol][k - 1]
            dec = decision_json(dirs[pol][0], sid, k) if pol in dirs else {
                "reason": "No quality control: the radar goes to OpenDrift exactly as delivered."}
            used = None
            if f["radar"] is not None:
                if Path(f["radar"]).resolve() == radar.resolve():
                    used = "delivered"
                else:
                    with xr.open_dataset(f["radar"]) as rr:
                        used = field_block(rr.load(), times, stride=STRIDE)
                    used["file"] = Path(f["radar"]).name
            entry = {"choice": row["choice"], "repair": dec.get("repair"), "criterion": dec.get("criterion"),
                     "reforecast": bool(row["reforecast"]), "reason": dec.get("reason", "not stated"),
                     "evidence": dec.get("evidence", []), "used": used, "drift": drift_block(f),
                     "silent_error": bool(row["silent_error"]), "delivered_clean": bool(row["delivered_clean"]),
                     "false_alarm": bool(row["false_alarm"]),
                     "datum_to_truth_km": round(float(row["datum_to_truth_km"]), 2)}
            if pol == "agent":
                steps, cost = parse_transcript(REPO / "eval" / "transcripts" / s["agent"] / f"{case}.jsonl")
                entry["steps"], entry["cost_usd"] = steps, cost
            pol_out[pol] = entry
        periods.append({"k": k, "case": case, "t_start": str(ta)[:16], "t_end": str(tb)[:16], "delivery": delivery,
                        "model": model, "wind": wnd, "policies": pol_out})

    ctimes = sorted(all_times)
    clean_block = field_block(clean, ctimes, stride=STRIDE)
    path = track.loc[t0:t0 + pd.Timedelta(hours=ph * n)]
    data = {"id": sid, "label": label, "source": f"{cases_dir.name}/{sid}", "set": key, "t0": str(t0)[:16], "period_h": ph, "periods_n": n,
            "fault": fv.FAULTS.get(sid, "not stated"), "policies": POLICIES, "radar_box": rbox, "box": box,
            "land": land_block, "periods": periods, "clean": clean_block,
            "track": {"times": [str(t)[:16] for t in path.index], "lon": [round(float(x), 5) for x in path["lon"]],
                      "lat": [round(float(x), 5) for x in path["lat"]]},
            "assets": sl.ASSETS, "particles": sl.PARTICLES, "K": sl.K, **(extra or {})}
    js = f"window.SAR_DATA = window.SAR_DATA || {{}};\nwindow.SAR_DATA[{json.dumps(sid)}] = {json.dumps(data)};\n"
    (out_dir / "data" / f"{sid}.js").write_text(js, encoding="utf-8")
    return {"id": sid, "label": label, "source": f"{cases_dir.name}/{sid}", "set": key, "t0": str(t0)[:16], "t_end": str(t0 + pd.Timedelta(hours=ph * n))[:16],
            "fault": fv.FAULTS.get(sid, "not stated"),
            "choices": {p: [r["choice"] for r in rows[p]] for p in POLICIES},
            "p_found": {p: round(rows[p][-1]["p_found_cum"], 3) for p in POLICIES},
            "silent_errors": {p: int(sum(r["silent_error"] for r in rows[p])) for p in POLICIES}}


# per region: labels, wind file, blend cache and data note for the page. The cases, rule-table runs, agent runs, radar,
# model and drifter come from final_sim_viz.REGIONS under the same key, so a new region needs an entry in both.
REGIONS = {
    "oct2021": {"prefix": "CA", "title": "California, October 2021 (drifter 300534061399950)", "wind": REPO / "data" / "era5_wind_20211018.nc", "work": REPO / "runs" / "work" / "loop",
                "model_name": "HYCOM", "radar_name": "HF radar (2 km)",
                "note": "Data: HF radar (NOAA NCEI, SIO 2 km), HYCOM GLBy0.08, ERA5 wind, Global Drifter Program buoy "
                        "300534061399950, October 2021."},
    "ny2026": {"prefix": "NY", "title": "New York Bight, 2026 (drifter 7810651)", "wind": REPO / "data" / "era5_wind_ny.nc", "work": REPO / "runs" / "work" / "ny" / "loop",
               "model_name": "ESPC", "radar_name": "HF radar (6 km)",
               "note": "Data: HF radar (NOAA CoastWatch ucsdHfrE6, 6 km), ESPC-D-V02 model, ERA5 wind, Global Drifter "
                       "Program buoy 7810651, New York Bight, September-December 2026."}}
_NDBC = ("Data: HF radar (NOAA NDBC THREDDS, 6 km), ESPC-D-V02 model, ERA5 wind, Global Drifter Program buoy {id} "
         "(OSMC feed; type and drogue not stated), {where}.")
# The two Mendocino drifters share one label series (same radar site and model): ME1-ME4 in September, ME5-ME10 in
# November, so "start" is the first number of a region's labels.
for _k, _reg, _pre, _start, _title, _id, _where in (
        ("delmarva2026", "delmarva", "DE", 1, "Delmarva, September 2026 (drifter 7810640)", 7810640, "Delmarva, September 2026"),
        ("mendosep2026", "mendo_sep", "ME", 1, "Mendocino, September 2026 (drifter 7810648)", 7810648,
         "Mendocino, September 2026"),
        ("mendonov2026", "mendo_nov", "ME", 5, "Mendocino, November 2026 (drifter 7810647)", 7810647,
         "Mendocino, November-December 2026 (ERA5 wind ends 2026-11-28 12:00)")):
    REGIONS[_k] = {"prefix": _pre, "start": _start, "title": _title, "wind": REPO / "data" / f"era5_wind_{_reg}.nc",
                   "work": REPO / "runs" / "work" / "extra" / _reg / "loop", "model_name": "ESPC",
                   "radar_name": "HF radar (6 km)", "note": _NDBC.format(id=_id, where=_where)}


def main(argv=None):
    global WIND
    logging.getLogger("opendrift").setLevel(logging.ERROR)
    warnings.filterwarnings("ignore")
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--region", choices=["all", *REGIONS], default="all",
                    help="oct2021 (CA1-CA14), ny2026 (NY1-NY8), delmarva2026 (DE1-DE7), mendosep2026 (ME1-ME4), "
                         "mendonov2026 (ME5-ME10) or all (default)")
    ap.add_argument("--scenarios", nargs="*", help="scenario ids, e.g. M5 N3 (default: all in the region)")
    ap.add_argument("--out", default=str(REPO / "demo_results" / "dashboard"))
    a = ap.parse_args(argv)
    out = Path(a.out)
    (out / "data").mkdir(parents=True, exist_ok=True)
    idx_path = out / "data" / "index.js"
    index, meta = {}, {}
    if idx_path.exists():
        txt = idx_path.read_text(encoding="utf-8")
        for head, dst in (("window.SAR_INDEX = ", None), ("window.SAR_META = ", "meta")):
            line = next((x for x in txt.splitlines() if x.startswith(head)), None)
            if line is None:
                continue
            val = json.loads(line[len(head):].rstrip(";"))
            if dst:
                meta = val if "regions" in val else {}
            else:
                index = {r["id"]: r for r in val}
    meta.setdefault("regions", {})
    done = []
    for rname in (REGIONS if a.region == "all" else [a.region]):
        reg, freg = REGIONS[rname], fv.REGIONS[rname]
        sets = {k: dict(s) for k, s in freg["sets"].items()}
        for s in sets.values():
            s["rules_dirs"] = (REPO / "runs" / "results" / freg["root"] / s["rules"],
                               REPO / "runs" / "work" / freg["root"] / s["rules"])
        fv.SETS = sets
        scen = fv.scenarios(sets)
        if freg.get("scenarios"):        # e.g. Delmarva D3: the drifter feed has a gap, so its search cannot be scored
            scen = {k: v for k, v in scen.items() if k in freg["scenarios"]}
        todo = [x for x in (a.scenarios or sorted(scen)) if x in scen]
        if a.scenarios and a.region != "all":
            unknown = sorted(set(a.scenarios) - set(scen))
            if unknown:
                sys.exit(f"unknown scenario(s) {unknown} in {rname}; known: {sorted(scen)}")
        if not todo:
            continue
        missing = [str(f) for f in (freg["clean"], freg["model"], freg["drifters"]) if not Path(f).exists()]
        if missing:
            sys.exit(f"{rname}: data files missing: {missing}")
        track = de.drifter_track(freg["drifters"], freg["id"], pd.Timestamp(freg["track"][0]),
                                 pd.Timestamp(freg["track"][1]))
        sl.CLEAN = Path(freg["clean"])
        clean = xr.open_dataset(sl.CLEAN).load()
        forcing = sl.Forcing(reg["work"], model=freg["model"])
        WIND = reg["wind"]
        # CA1, CA2, ... / NY1, NY2, ... numbered by start time within the region (independent of --scenarios);
        # Mendocino November continues the September numbers (ME5-ME10)
        labels = {sid: f"{reg['prefix']}{n}" for n, sid in
                  enumerate(sorted(scen, key=lambda x: pd.Timestamp(scen[x][2]["t0"])), reg.get("start", 1))}
        for sid in todo:
            print(f"  {rname} {sid} ({labels[sid]}) ...", flush=True)
            row = build(sid, scen[sid], forcing, track, clean, out, labels[sid],
                        extra={"region": rname, "note": reg["note"], "model_name": reg["model_name"],
                               "radar_name": reg["radar_name"]})
            index[sid] = dict(row, region=rname)
            done.append(sid)
        meta["regions"][rname] = {"prefix": reg["prefix"], "title": reg["title"], "drifter": freg["id"], "note": reg["note"],
                                  "radar_span": [str(pd.Timestamp(clean.time.values[0]))[:16],
                                                 str(pd.Timestamp(clean.time.values[-1]))[:16]]}
    order = list(REGIONS)
    rows = sorted(index.values(), key=lambda r: (order.index(r.get("region", "oct2021")), r["t0"]))
    idx_path.write_text("window.SAR_INDEX = " + json.dumps(rows) + ";\nwindow.SAR_META = " + json.dumps(meta)
                        + ";\n", encoding="utf-8")
    shutil.copy(PAGE, out / "index.html")
    print(f"wrote {out}/index.html and data/ for {', '.join(done) or 'nothing'}")


if __name__ == "__main__":
    sys.exit(main())
