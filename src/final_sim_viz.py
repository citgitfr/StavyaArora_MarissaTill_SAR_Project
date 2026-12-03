"""Final project: what the search looks like before us, with our rule table, and with our agent. LLM-free: it
replays saved decisions and re-runs the search loop of src/sar_loop_v2.py (500 particles at the drifter's real
position, a new radar delivery and a search with 3 assets every 6 h, Bayes update, score = the chance the plan finds
the drifter at its TRUE position).

Three set-ups, on the same deliveries and the same real drifter:
  before   radar as delivered (no quality control) into OpenDrift, IAMSAR square search
           ("feed the data to OpenDrift and run a standard search")
  script   our v2 loop rule table (src/loop_rules_v2.py, no AI), highest-odds (greedy) search
  agent    our loop agent (loop-judge skill, repeat 1), highest-odds search, re-forecasts where it chose to
Escalated periods use the model only (no person is in the loop here).

Per showcase scenario (--showcase; default M7, M5, L3):
  sim_<S>_maps.png       3 rows (before / script / agent) x 4 periods: probability map, area searched, real drifter
  sim_<S>_hourly.gif     the same search hour by hour, three panels side by side
  sim_<S>_currents.png   the currents each set-up drove OpenDrift with in the first period they disagree, next to the
                         clean radar (unknown to the searchers)
  M7: radar 100x too fast for two periods (no QC lets it through, both of ours drop it). M5: radar shifted by -2 h,
  which passes every single-file check (the rule table uses it, the agent compares with earlier deliveries and
  escalates). L3: radar 25% too fast; the agent escalates, but the faulty radar happens to land closer to this
  drifter, so the search does worse (the honest counter-example).
Over all 14 scenarios and --seeds seeds (forecast noise; seed 0 is the committed single run):
  sim_grid.png           forcing (no QC, rule table, agent, perfect radar) x planner (IAMSAR square, highest-odds):
                         mean chance the drifter was found by 24 h (+- standard error over seeds), and silent errors
  sim_by_scenario.png    the three set-ups, scenario by scenario
  sim_runs.csv, sim_summary.json

  python src/final_sim_viz.py                                  (~15 min at 3 seeds; writes demo_results/final_sim/)
  python src/final_sim_viz.py --seeds 1 --showcase M7          (quick look)
  python src/final_sim_viz.py --region ny2026 --out demo_results/final_sim_ny   (New York 2026: N1-N8; showcase N2,
                                                               N5, N3; needs data/hfr6_ny.nc, espc_ny.nc and the track)
Needs the rule tables' and the agents' repaired radar files (python src/run_final_demo.py rebuilds them; the demo
passes its own rerun folders with --rules).
"""
import argparse
import importlib.util
import json
import logging
import sys
import warnings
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


lv = _load("lab4_viz", "src/lab4_viz.py")
v2 = _load("sar_loop_v2", "src/sar_loop_v2.py")
ps, sl, se, de = lv.ps, v2.sl, v2.se, v2.de

SETS = {"L": {"cases": REPO / "runs" / "cases_loop_v2", "rules": "loop_rules_v2", "agent": "loopv2_rep1"},
        "M": {"cases": REPO / "runs" / "cases_loop_v3", "rules": "loop_rules_v3", "agent": "loopv3_rep1"}}
REGIONS = {
    "oct2021": {"sets": SETS, "clean": sl.CLEAN, "model": sl.MODEL, "drifters": sl.fe.DEF_DRIFTERS, "id": de.DEF_ID,
                "track": ("2021-10-18", "2021-10-28 23:00"), "root": "v2", "showcase": ["M7", "M5", "L3"]},
    "ny2026": {"sets": {"N": {"cases": REPO / "runs" / "cases_loop_ny", "rules": "loop_rules_ny", "agent": "loopny_rep1"}},
               "clean": REPO / "data" / "hfr6_ny.nc", "model": REPO / "data" / "espc_ny.nc",
               "drifters": REPO / "data" / "drifters" / "drifter_7810651_2026.csv", "id": 7810651,
               "track": ("2026-09-23 00:00", "2026-12-02 00:00"), "root": "ny", "showcase": ["N2", "N5", "N3"]}}
for _key, _reg, _p, _run, _id, _track, _show in (    # three more 2026 drifters (src/make_loop_cases_extra.py)
        ("delmarva2026", "delmarva", "D", "loopde_rep1", 7810640, ("2026-09-02 00:00", "2026-09-24 00:00"), ["D1", "D2", "D7"]),
        ("mendosep2026", "mendo_sep", "S", "loopms_rep1", 7810648, ("2026-09-08 00:00", "2026-09-23 00:00"), ["S1", "S2", "S4"]),
        ("mendonov2026", "mendo_nov", "V", "loopmn_rep1", 7810647, ("2026-11-15 00:00", "2026-12-02 00:00"), ["V1", "V5", "V2"])):
    REGIONS[_key] = {"sets": {_p: {"cases": REPO / "runs" / f"cases_loop_{_reg}", "rules": "loop_rules",
                                   "agent": _run}},
                     "clean": REPO / "data" / f"hfr6_{_reg}.nc", "model": REPO / "data" / f"espc_{_reg}.nc",
                     "drifters": REPO / "data" / "drifters" / f"drifter_{_id}_2026.csv", "id": _id, "track": _track,
                     "root": f"extra/{_reg}", "showcase": _show}
# The OSMC feed has no positions 2026-09-10 22:00..09-11 00:00 (every buoy): D3's 24 h search cannot be scored.
REGIONS["delmarva2026"]["scenarios"] = ["D1", "D2", "D4", "D5", "D6", "D7", "D8"]
_EXTRA = ["radar 25% too fast from period 2", "radar shifted -2 h from period 2", "100x + 3 h shift from period 3",
          "u and v swapped from period 2", "radar shifted +2 h from period 2", "radar 100x too fast in periods 2-3",
          "radar outage in periods 1-2", "clean"]
FAULTS = {**{f"{p}{i}": f for p in "DSV" for i, f in enumerate(_EXTRA, 1)}, "N1": "clean", "N2": "radar 100x too fast in periods 2-3", "N3": "radar 25% too fast from period 2",
          "N4": "radar shifted +2 h from period 2", "N5": "radar shifted -2 h from period 2",
          "N6": "u and v swapped from period 2", "N7": "radar outage in periods 1-2",
          "N8": "100x + 3 h shift from period 3", "L1": "clean", "L2": "radar 100x too fast in periods 2-3", "L3": "radar 25% too fast from period 3",
          "L4": "radar shifted +2 h from period 2", "L5": "100x + 3 h shift from period 3",
          "L6": "u and v swapped from period 2", "M1": "radar outage in periods 1-2", "M2": "clean",
          "M3": "radar outage in periods 1-3", "M4": "radar 25% too fast from period 2",
          "M5": "radar shifted -2 h from period 2", "M6": "u and v swapped from period 3",
          "M7": "radar 100x too fast in periods 2-3", "M8": "radar outage in period 2"}
FORCINGS = {"no_qc": "No QC (radar as delivered)", "rules": "Rule table (script)", "agent": "Loop agent",
            "perfect": "Perfect radar (reference)"}
PLANNERS = {"iamsar": "IAMSAR square", "greedy": "Highest-odds plan"}
TIERS = {"before": ("no_qc", "iamsar", "Before: radar as delivered + IAMSAR square"),
         "script": ("rules", "greedy", "Rule table (script) + highest-odds plan"),
         "agent": ("agent", "greedy", "Loop agent + highest-odds plan")}
COLOR = {"no_qc": ps.color("always_fused"), "rules": ps.color("baseline"), "agent": ps.color("agent"),
         "perfect": ps.color("clean_radar")}
TIER_COLOR = {t: COLOR[f] for t, (f, _, _) in TIERS.items()}


def scenarios(sets):
    """{scenario: (set key, {period: case})} from each set's mapping.json."""
    out = {}
    for key, s in sets.items():
        mp = json.loads((Path(s["cases"]) / "mapping.json").read_text(encoding="utf-8"))
        by = {}
        for case, info in mp["cases"].items():
            by.setdefault(info["scenario"], {})[info["period"]] = case
        for sid, cases in by.items():
            out[sid] = (key, cases, mp["scenarios"][sid])
    return out


def decider(forcing, sid, cases, s):
    cases_dir = Path(s["cases"])
    if forcing in ("no_qc", "perfect"):
        return v2.old_policy(forcing, cases, cases_dir, {})
    if forcing == "rules":
        return v2.new_policy(*s["rules_dirs"], sid, cases, cases_dir)
    run = s["agent"]
    return v2.new_policy(REPO / "runs" / "results" / "agent" / run, REPO / "runs" / "work" / "agent" / run, sid, cases,
                         cases_dir)


def choice_text(f):
    c = {"no_qc": "used as delivered", "fused": "used", "repair": "repaired", "model_only": "dropped, model used",
         "escalate": "escalated, model used", "perfect": "clean radar"}.get(f["choice"], f["choice"])
    if f["silent_error"]:
        c += " - FAULTY RADAR USED"
    if f["reforecast"]:
        c += " (+ re-forecast)"
    return c


# ---- figures ------------------------------------------------------------------------------------
def fig_maps(frames, track, t0, sid, path):
    import matplotlib.pyplot as plt
    tiers = list(frames)
    n = len(frames[tiers[0]])
    x0, x1, y0, y1 = lv.extent(frames, track, t0)
    fig, axes = plt.subplots(len(tiers), n, figsize=(3.4 * n + 1.6, 3.5 * len(tiers) + 1.0), squeeze=False)
    for r, t in enumerate(tiers):
        for c, f in enumerate(frames[t]):
            ax = axes[r, c]
            lv.draw(ax, f, track, t0, title=f"hour {6 * f['period']} ({f['t_end']:%d %b %H:%M})\n"
                                                    f"radar: {choice_text(f).replace(' - ', chr(10))}")
            ax.title.set_color("#d62728" if f["silent_error"] else "k")
            ax.set_xlim(x0, x1)
            ax.set_ylim(y0, y1)
        axes[r, 0].set_ylabel(TIERS[t][2].replace(" + ", "\n+ "), fontsize=ps.SUBTITLE_SIZE, color=TIER_COLOR[t],
                              fontweight="bold")
        axes[r, -1].text(1.04, 0.5, f"found by 24 h:\n{frames[t][-1]['p_found_cum']:.2f}",
                         transform=axes[r, -1].transAxes, fontsize=ps.SUBTITLE_SIZE, va="center",
                         color=TIER_COLOR[t], fontweight="bold")
    fig.suptitle(f"Scenario {sid} ({FAULTS.get(sid, 'not stated')}): the same 24 h search three ways, a search every "
                 f"6 h", fontsize=ps.TITLE_SIZE)
    lv.legend(fig)
    fig.tight_layout(rect=(0, 0.05, 0.94, 0.96))
    fig.savefig(path, dpi=120)
    plt.close(fig)


def field(path, t, box):
    with xr.open_dataset(path) as d:
        d = d.sel(time=t, method="nearest").sel(lon=slice(box[0], box[1]), lat=slice(box[2], box[3]))
        return d["lon"].values, d["lat"].values, d["u"].values.astype(float), d["v"].values.astype(float)


def fig_currents(frames, forcing, sid, track, path):
    """The first period where the set-ups' forcing differs (else the first period with a silent error)."""
    import matplotlib.pyplot as plt
    tiers = list(frames)
    n = len(frames[tiers[0]])
    used = {t: [str(fs[k]["radar"]) for k in range(n)] for t, fs in frames.items()}
    ks = [k for k in range(n) if len({used[t][k] for t in tiers}) > 1] or [0]
    k = ks[0]
    f0 = frames[tiers[0]][k]
    t = f0["t_end"] - pd.Timedelta(hours=3)
    lon, lat = track.loc[f0["t_end"], "lon"], track.loc[f0["t_end"], "lat"]
    box = (lon - 0.45, lon + 0.45, lat - 0.35, lat + 0.35)
    panels = [("Perfect radar (the truth; searchers never see it)\nradar + model blend",
               forcing.readers(sl.CLEAN, sid)[0], ps.color("clean_radar"))]
    for tr in tiers:
        f = frames[tr][k]
        src = forcing.readers(f["radar"], sid)[0]
        what = "radar + model blend" if f["radar"] is not None else "model only (HYCOM)"
        panels.append((f"{TIERS[tr][2].split(' + ')[0]}\n{what}: {choice_text(f)}", src, TIER_COLOR[tr]))
    data = [field(p, t, box) for _, p, _ in panels]
    vmax = 0.6
    fig, axes = plt.subplots(1, len(panels), figsize=(4.2 * len(panels), 4.8), squeeze=False,
                             constrained_layout=True)
    for ax, (title, _, col), (x, y, u, v) in zip(axes[0], panels, data):
        sp = np.hypot(u, v)
        m = ax.pcolormesh(x, y, sp, cmap="viridis", vmin=0, vmax=vmax, shading="nearest")
        st = max(1, len(x) // 14)
        uu, vv = u[::st, ::st], v[::st, ::st]
        scale = np.where(np.hypot(uu, vv) > vmax, vmax / np.hypot(uu, vv), 1.0)   # long arrows cut to the colour-bar top
        ax.quiver(x[::st], y[::st], uu * scale, vv * scale, color="white", scale=vmax * 12, width=0.004)
        ax.plot(lon, lat, "*", color="#d62728", ms=14, mec="white")
        fast = np.nanmax(sp) if np.isfinite(sp).any() else np.nan
        ax.set_title(title, fontsize=ps.LABEL_SIZE, color=col)
        ax.text(0.02, 0.02, f"fastest current here: {fast:.2f} m/s", transform=ax.transAxes, fontsize=8,
                color="k", bbox={"fc": "white", "ec": "none", "alpha": 0.8})
        ax.set_xlim(box[0], box[1])
        ax.set_ylim(box[2], box[3])
        ax.tick_params(labelsize=7)
    fig.colorbar(m, ax=axes[0].tolist(), shrink=0.8, label="current speed (m/s; arrows longer than the top are cut)")
    fig.suptitle(f"Scenario {sid}, hour {6 * f0['period'] - 3} ({t:%d %b %H:%M} UTC): the currents each set-up drove "
                 f"the forecast with (red star: the real drifter at hour {6 * f0['period']})", fontsize=ps.TITLE_SIZE)
    fig.savefig(path, dpi=120, bbox_inches="tight")
    plt.close(fig)


def summarize(df):
    last = df[df["period"] == df.groupby("scenario")["period"].transform("max")]
    per_seed = last.groupby(["forcing", "planner", "seed"])["p_found_cum"].mean().reset_index()
    g = per_seed.groupby(["forcing", "planner"])["p_found_cum"]
    grid = pd.DataFrame({"mean_p_found_24h": g.mean(), "se_over_seeds": g.std(ddof=1) / np.sqrt(g.count()),
                         "seeds": g.count()}).reset_index()
    s0 = df[(df["seed"] == 0) & (df["planner"] == "greedy")]
    errors = s0.groupby("forcing").agg(periods=("period", "size"), silent_errors=("silent_error", "sum"),
                                       escalations=("escalated", "sum"), reforecasts=("reforecast", "sum")).reset_index()
    by_scen = last.groupby(["scenario", "forcing", "planner"])["p_found_cum"].mean().reset_index()
    return grid, errors, by_scen


def fig_grid(grid, errors, path):
    import matplotlib.pyplot as plt
    fig, (a1, a2) = plt.subplots(1, 2, figsize=(12, 4.6), gridspec_kw={"width_ratios": [2.2, 1]})
    rows = list(FORCINGS)[::-1]
    for i, fo in enumerate(rows):
        for pl, mk, dy in (("iamsar", "o", 0.12), ("greedy", "s", -0.12)):
            r = grid[(grid.forcing == fo) & (grid.planner == pl)]
            if r.empty:
                continue
            m, s = float(r["mean_p_found_24h"].iloc[0]), float(r["se_over_seeds"].fillna(0).iloc[0])
            a1.errorbar(m, i + dy, xerr=s, fmt=mk, ms=8, color=COLOR[fo], mfc=COLOR[fo] if pl == "greedy" else "white",
                        mew=2, capsize=3)
            tier = [t for t, (f, p, _) in TIERS.items() if (f, p) == (fo, pl)]
            label = f"{m:.3f}" + (f"  <- {tier[0]}" if tier else "")
            a1.text(m + s + 0.003, i + dy, label, va="center", fontsize=8, fontweight="bold" if tier else "normal")
    a1.set_yticks(range(len(rows)), [FORCINGS[f] for f in rows], fontsize=ps.LABEL_SIZE)
    a1.set_xlabel("chance the real drifter was found by 24 h (mean over scenarios; bar = standard error over seeds)",
                  fontsize=ps.LABEL_SIZE)
    a1.grid(axis="x", color="0.9")
    a1.set_axisbelow(True)
    lo = float(grid["mean_p_found_24h"].min())
    a1.set_xlim(lo - 0.03, float(grid["mean_p_found_24h"].max()) + 0.07)
    a1.legend(handles=[plt.Line2D([], [], marker="o", ls="", mfc="white", mec="0.3", mew=2, label="IAMSAR square"),
                       plt.Line2D([], [], marker="s", ls="", color="0.3", label="Highest-odds plan")],
              loc="lower right", fontsize=ps.LEGEND_SIZE)
    a1.set_title("Which currents x which search plan", fontsize=ps.SUBTITLE_SIZE)
    e = errors.set_index("forcing").reindex(rows)
    a2.barh(range(len(rows)), e["silent_errors"], color=[COLOR[f] for f in rows], height=0.55)
    for i, (n, tot) in enumerate(zip(e["silent_errors"], e["periods"])):
        a2.text(n + 0.3, i, f"{int(n)} of {int(tot)}", va="center", fontsize=8)
    a2.set_yticks(range(len(rows)), [""] * len(rows))
    a2.set_xlim(0, max(1, float(e["silent_errors"].max())) * 1.35)
    a2.set_xlabel("periods that used faulty radar (silent errors)", fontsize=ps.LABEL_SIZE)
    a2.set_title("Decisions", fontsize=ps.SUBTITLE_SIZE)
    fig.suptitle(f"All {int(e['periods'].max()) // 4} scenarios x 4 searches: before us, "
                 "with our rule table, with our agent", fontsize=ps.TITLE_SIZE)
    fig.tight_layout(rect=(0, 0, 1, 0.94))
    fig.savefig(path, dpi=130)
    plt.close(fig)


def fig_by_scenario(by_scen, path):
    import matplotlib.pyplot as plt
    sids = sorted(by_scen["scenario"].unique(), key=lambda s: (s[0], int(s[1:])))
    import textwrap
    fig, ax = plt.subplots(figsize=(14, 5.2))
    for j, (t, (fo, pl, name)) in enumerate(TIERS.items()):
        d = by_scen[(by_scen.forcing == fo) & (by_scen.planner == pl)].set_index("scenario").reindex(sids)
        ax.plot(np.arange(len(sids)) + (j - 1) * 0.22, d["p_found_cum"], "o", ms=8, color=TIER_COLOR[t], label=name)
    ax.set_xticks(range(len(sids)), [s + "\n" + textwrap.fill(FAULTS.get(s, ""), 13) for s in sids], fontsize=7)
    ax.set_ylabel("chance found by 24 h", fontsize=ps.LABEL_SIZE)
    ax.grid(axis="y", color="0.9")
    ax.set_axisbelow(True)
    ax.legend(fontsize=ps.LEGEND_SIZE, loc="lower center", bbox_to_anchor=(0.5, 1.0), ncol=3, frameon=False)
    ax.set_title("Scenario by scenario: chance the real drifter was found by 24 h (mean over seeds)",
                 fontsize=ps.TITLE_SIZE, pad=28)
    fig.tight_layout()
    fig.savefig(path, dpi=130)
    plt.close(fig)


def main(argv=None):
    logging.getLogger("opendrift").setLevel(logging.ERROR)
    warnings.filterwarnings("ignore")
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--out", default=str(REPO / "demo_results" / "final_sim"))
    ap.add_argument("--seeds", type=int, default=3)
    ap.add_argument("--region", choices=sorted(REGIONS), default="oct2021")
    ap.add_argument("--showcase", nargs="*", help="default: M7 M5 L3 (oct2021), N2 N5 N3 (ny2026)")
    ap.add_argument("--scenarios", nargs="*", help="scenarios for the summary (default: all 14)")
    ap.add_argument("--rules", action="append", default=[],
                    help="L=results_dir:work_dir or M=... (default runs/results/v2/<rules> : runs/work/v2/<rules>)")
    ap.add_argument("--work", default=str(REPO / "runs" / "work" / "loop"))
    ap.add_argument("--no-gif", action="store_true")
    a = ap.parse_args(argv)
    reg = REGIONS[a.region]
    if a.showcase is None:
        a.showcase = reg["showcase"]
    sets = {k: dict(s) for k, s in reg["sets"].items()}
    for k, s in sets.items():
        s["rules_dirs"] = (REPO / "runs" / "results" / reg["root"] / s["rules"],
                           REPO / "runs" / "work" / reg["root"] / s["rules"])
    for spec in a.rules:
        k, _, dirs = spec.partition("=")
        res, _, work = dirs.partition(":")
        sets[k]["rules_dirs"] = (Path(res), Path(work))
    scen = scenarios(sets)
    todo = a.scenarios or reg.get("scenarios") or sorted(scen, key=lambda s: (s[0], int(s[1:])))
    out = Path(a.out)
    out.mkdir(parents=True, exist_ok=True)
    track = de.drifter_track(reg["drifters"], reg["id"], pd.Timestamp(reg["track"][0]), pd.Timestamp(reg["track"][1]))
    sl.CLEAN = Path(reg["clean"])             # the "perfect" policy's radar (sar_loop.py itself is unchanged)
    clean = xr.open_dataset(sl.CLEAN).load()
    forcing = sl.Forcing(a.work, model=reg["model"])
    rows, frames = [], {}
    for seed in range(a.seeds):
        for sid in sorted(set(todo) | set(a.showcase)):
            key, cases, sc = scen[sid]
            s = sets[key]
            for fo in FORCINGS:
                for pl in PLANNERS:
                    tier = [t for t, (f, p, _) in TIERS.items() if (f, p) == (fo, pl)]
                    fr = [] if (seed == 0 and sid in a.showcase and tier) else None
                    r = v2.run_scenario(sid, sc, fo, decider(fo, sid, cases, s), cases.__getitem__, s["cases"], forcing,
                                        track, clean, seed, None, planner=pl, frames=fr)
                    if sid in todo:
                        rows += [dict(x, forcing=fo, planner=pl) for x in r]
                    if fr is not None:
                        frames.setdefault(sid, {})[tier[0]] = fr
            print(f"  seed {seed} {sid} done", flush=True)
    df = pd.DataFrame(rows)
    bad = df[df["choice"].isin(["repair_file_missing", "missing"])]
    if len(bad):
        sys.exit(f"{len(bad)} decisions or repaired files are missing ({sorted(set(bad['forcing']))}); "
                 "run python src/run_final_demo.py first")
    df.drop(columns=["policy"]).to_csv(out / "sim_runs.csv", index=False)
    grid, errors, by_scen = summarize(df)
    summary = {"seeds": a.seeds, "scenarios": todo, "tiers": {t: {"forcing": f, "planner": p, "name": n}
                                                              for t, (f, p, n) in TIERS.items()},
               "grid": json.loads(grid.round(4).to_json(orient="records")),
               "decisions_seed0": json.loads(errors.to_json(orient="records"))}
    (out / "sim_summary.json").write_text(json.dumps(summary, indent=2) + "\n", encoding="utf-8")
    fig_grid(grid, errors, out / "sim_grid.png")
    fig_by_scenario(by_scen, out / "sim_by_scenario.png")
    for sid, fr in frames.items():
        fr = {t: fr[t] for t in TIERS}
        t0 = pd.Timestamp(scen[sid][2]["t0"])
        fig_maps(fr, track, t0, sid, out / f"sim_{sid}_maps.png")
        fig_currents(fr, forcing, sid, track, out / f"sim_{sid}_currents.png")
        if not a.no_gif:
            lv.gif_hourly({t: [dict(f, choice=choice_text(f)) for f in fs] for t, fs in fr.items()}, track, t0, sid,
                          out / f"sim_{sid}_hourly.gif",
                          names={t: TIERS[t][2] for t in TIERS}, colors=TIER_COLOR)
        print(f"  figures for {sid} done", flush=True)
    print(grid.round(4).to_string(index=False))
    print(errors.to_string(index=False))
    print(f"\nwrote {out}")


if __name__ == "__main__":
    sys.exit(main())
