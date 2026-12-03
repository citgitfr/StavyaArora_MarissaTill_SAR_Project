"""Final-project demo in one command: v2 skill and rule table (core 4), agent judgement in the search loop (core 1).
No Claude calls: the agents' saved decisions are replayed and their repaired files rebuilt with the frozen tool.

  0. frozen     the v1 files are byte-for-byte what Lab 4 froze (SHA-256 below)
  1. cases      regenerate the 24 v2 cases and both sets of loop deliveries (L1-L6, M1-M8) in a temporary folder; check they equal the
                repository's (or write them if missing); the v2 key (~/sar_heldout/labels_v2.json) is compared, never
                printed
  2. decide     rerun the rule tables (v1, v2, v1 on the loop, v2 loop rules) and check they equal the committed
                decisions; rebuild the agents' repaired files from their repair logs
  3. score      core 4: src/score_v2.py on all policies; check it equals runs/results/v2/scores
  4. loop       core 1: src/sar_loop_v2.py on each set with --seeds N (default 3); check every row equals the
                committed 30-seed runs (runs/results/v2/loop_v2_seeds30, loop_v3_seeds30) for those seeds. Tables use
                the committed combined 30-seed summary (runs/results/v2/loop_all_seeds30, src/loop_combine.py) unless
                --seeds 30 (about 80 min) reruns and combines them all.
  5. report     figures (src/final_viz.py) and demo_results/final_demo.md
  6. simulation before us / rule table / agent, side by side (src/final_sim_viz.py, --sim-seeds, default 3): maps,
                hour-by-hour GIFs, currents, and forcing x planner over all 14 scenarios; its highest-odds runs are
                checked against the committed loop
  7-10. 2026    four 2026 drifters (6 km radar, ESPC model): New York (N1-N8), Delmarva (D1-D8), Mendocino in
                September (S1-S4) and November (V1-V6). For each whose data/ files exist (docs/data_sources.md):
                regenerate its deliveries, rerun both rule tables, replay the agents' repairs, rerun the loop for the
                same seeds and the visual simulation, each checked against the committed results; without the data,
                the report uses the committed results only

  python src/run_final_demo.py              (about 70 min with the 2026 data, 25 without)
  python src/run_final_demo.py --seeds 30   (about 90 min)
Outputs (regenerated each run): demo_results/final_demo.md, final_run_log.txt, final_scores/, final_loop/,
final_figures/, final_sim/, final_sim_<2026 drifter>/, final_loop/<N|D|S|V>/. Work folders: runs/results/_replay_*, runs/work/_replay_*.
"""
import argparse
import hashlib
import importlib.util
import json
import shutil
import subprocess
import sys
import tempfile
from pathlib import Path

import pandas as pd

REPO = Path(__file__).resolve().parents[1]
_spec = importlib.util.spec_from_file_location("run_demo", REPO / "src" / "run_demo.py")
rd = importlib.util.module_from_spec(_spec)
_spec.loader.exec_module(rd)

OUT = REPO / "demo_results"
SCORES, LOOP, FIGS = OUT / "final_scores", OUT / "final_loop", OUT / "final_figures"
SIM = OUT / "final_sim"
V2 = REPO / "runs" / "results" / "v2"
CASES, LOOP_CASES = REPO / "runs" / "cases_v2", REPO / "runs" / "cases_loop_v2"
KEY = Path.home() / "sar_heldout" / "labels_v2.json"
AGENT_RUNS = ["v2c_skill1_rep1", "v2c_skill1_rep2", "v2c_skill2_rep1", "v2c_skill2_rep2"]
LOOP_CASES_V3 = REPO / "runs" / "cases_loop_v3"
# tag, name, deliveries, loop-agent runs, committed 30-seed loop, committed v1 rule table, committed v2 loop rules
LOOP_SETS = [("v2", "L1-L6", LOOP_CASES, ["loopv2_rep1", "loopv2_rep2"], V2 / "loop_v2_seeds30",
              "baseline_loop_v2", "loop_rules_v2"),
             ("v3", "M1-M8", LOOP_CASES_V3, ["loopv3_rep1", "loopv3_rep2"], V2 / "loop_v3_seeds30",
              "baseline_loop_v3", "loop_rules_v3")]
ALL30 = V2 / "loop_all_seeds30"
NY = REPO / "runs" / "results" / "ny"
NY_CASES = REPO / "runs" / "cases_loop_ny"
NY_RUNS = ["loopny_rep1", "loopny_rep2"]
NY_DATA = {"clean": REPO / "data" / "hfr6_ny.nc", "model": REPO / "data" / "espc_ny.nc",
           "drifters": REPO / "data" / "drifters" / "drifter_7810651_2026.csv"}
SIM_NY = OUT / "final_sim_ny"
NY_FAULTS = {"N1": "clean", "N2": "x100 in periods 2-3", "N3": "x1.25 from period 2", "N4": "+2 h shift from period 2",
             "N5": "-2 h shift from period 2", "N6": "swap from period 2", "N7": "outage in periods 1-2",
             "N8": "x100 + 3 h shift from period 3"}
FAULTS = {"L1": "clean", "L2": "x100 in periods 2-3", "L3": "x1.25 from period 3", "L4": "+2 h shift from period 2",
          "L5": "x100 + 3 h shift from period 3", "L6": "swap from period 2", "M1": "outage in periods 1-2",
          "M2": "clean", "M3": "outage in periods 1-3", "M4": "x1.25 from period 2", "M5": "-2 h shift from period 2",
          "M6": "swap from period 3", "M7": "x100 in periods 2-3", "M8": "outage in period 2"}
FROZEN = {   # SHA-256 with line endings normalized to \n; frozen in Lab 4 (forcing_tools.py since dcd0f02)
    ".claude/skills/forcing-tools/forcing_tools.py": "7afe6b2fb8f9862d3d15085fc950a047bd3ceef17186ef47244d648efbdb2b13",
    ".claude/skills/forcing-tools/SKILL.md": "e62bcb01fd83c59d5a5771e51ce6cf5bce31ecf93ac73e5a2829f5c4a3d14376",
    "configs/thresholds.yaml": "05f72562b37a07459844d17925d70ab6e2a25dbf339d0f76601753390c97a682",
    "src/baseline.py": "62bb4b39008c515bc06572efbfca5f24706e1cf65f1eed66609162514b59d3e4",
    "src/sar_loop.py": "c45a4293e1511511b018e438e8653e49e6c8949791e9442493134c25d2d59e7e",
    "src/make_loop_cases.py": "fa87e56ae4b14b3ffc8391d5757d7cb1a0fa80436672eac2aa10f902ba2ef234",
    "src/inject_faults.py": "ab5479b4416496bc6d73551c2fee1143a61d3c5b0b0623928a8eac51e66f42b7",
}
CORE4_NAMES = {"always_model_only": "Always model only", "always_fused": "No QC (radar as delivered)",
               "baseline_v1": "Rule table v1", "baseline_v2": "Rule table v2",
               "agent_v2c_skill1_rep1": "Agent, v1 skill (repeat 1)", "agent_v2c_skill1_rep2": "Agent, v1 skill (repeat 2)",
               "agent_v2c_skill2_rep1": "Agent, v2 skill (repeat 1)", "agent_v2c_skill2_rep2": "Agent, v2 skill (repeat 2)",
               "oracle": "Answer key (reference)"}
LOOP_NAMES = {"no_qc": "No QC", "model_only": "Model only", "scripted": "Rule table v1",
              "loop_rules_v2": "Loop rules v2", "agent_rep1": "Loop agent (repeat 1)",
              "agent_rep2": "Loop agent (repeat 2)", "perfect": "Perfect radar (reference)"}
GROUPS = {"clean": "clean", "single": "one fault, no shift", "single_shift": "time shift only",
          "shift_plus": "time shift + another fault", "two_no_shift": "two faults, no shift",
          "model_visible": "broken model (visible)", "model_invisible": "broken model (subtle)"}


def sha(p):
    return hashlib.sha256(Path(p).read_bytes().replace(b"\r\n", b"\n")).hexdigest()


def decisions(d):
    return {p.stem: json.loads(p.read_text(encoding="utf-8")) for p in sorted(Path(d).glob("*.json"))}


def same(demo, name, new_dir, committed_dir):
    n_same, n, diff = rd.same_decisions(decisions(new_dir), decisions(committed_dir))
    demo.check(name, n_same == n, f"{n_same}/{n} identical" + (f"; differ: {diff}" if diff else ""))


def cases_stage(demo, tmp):
    """Regenerate both case sets; compare with the repository (or fill it); compare the key (or fill it)."""
    demo.run(REPO / "src" / "make_cases_v2.py", "--out", tmp / "cases_v2", "--labels", tmp / "labels_v2.json",
             label="v2 cases")
    demo.run(REPO / "src" / "make_loop_cases_v2.py", "--out", tmp / "cases_loop_v2", label="loop deliveries L")
    demo.run(REPO / "src" / "make_loop_cases_v3.py", "--out", tmp / "cases_loop_v3", label="loop deliveries M")
    for tag, new, old in (("v2 cases", tmp / "cases_v2", CASES), ("loop deliveries L", tmp / "cases_loop_v2", LOOP_CASES),
                          ("loop deliveries M", tmp / "cases_loop_v3", LOOP_CASES_V3)):
        ids = sorted(p.name for p in new.iterdir() if p.is_dir())
        if not old.exists() or not any((old / c / "radar.nc").exists() for c in ids):
            shutil.copytree(new, old, dirs_exist_ok=True)
            demo.say(f"  {tag} were missing; written to {old.relative_to(REPO)}")
            continue
        n = sum(rd.drift.forcing_hash(new / c / f, None) == rd.drift.forcing_hash(old / c / f, None)
                for c in ids for f in ("radar.nc", "model.nc"))
        demo.check(f"regenerated {tag} equal {old.relative_to(REPO)}", n == 2 * len(ids),
                   f"{n}/{2 * len(ids)} radar and model files identical in value")
    new_key = json.loads((tmp / "labels_v2.json").read_text(encoding="utf-8"))
    if KEY.exists():
        demo.check("regenerated v2 answer key equals the stored key (not printed)",
                   json.loads(KEY.read_text(encoding="utf-8")) == new_key)
    else:
        KEY.parent.mkdir(parents=True, exist_ok=True)
        shutil.copyfile(tmp / "labels_v2.json", KEY)
        demo.say(f"  key was missing; regenerated at {KEY}")


def rerun(demo, tag, script, cases_dir, committed, extra=()):
    res, work = REPO / "runs" / "results" / f"_replay_{tag}", REPO / "runs" / "work" / f"_replay_{tag}"
    for d in (res, work):
        shutil.rmtree(d, ignore_errors=True)
    demo.run(REPO / script, "--cases-dir", cases_dir, "--results", res, "--work", work, *extra, label=tag)
    same(demo, f"rerun {tag} equals {committed.relative_to(REPO)}", res, committed)
    return res, work


def replay_repairs(demo, run, cases_dir):
    """Rebuild an agent's repaired files from its repair logs with the frozen tool (each log entry names its input:
    the delivered radar, runs/cases/<case>/radar.nc, or an earlier repair, runs/work/agent/<case>/<file>). Files that
    exist are rebuilt in a temporary folder and compared instead."""
    work = REPO / "runs" / "work" / "agent" / run
    tmp = REPO / "runs" / "work" / f"_replay_tmp_{run}"          # the frozen tool writes only under runs/
    shutil.rmtree(tmp, ignore_errors=True)
    rebuilt = checked = matched = 0
    try:
        for log in sorted(work.glob("*/repairs.json")):
            built = {}
            for i, e in enumerate(json.loads(log.read_text(encoding="utf-8")), 1):
                src = e["file"].replace("\\", "/")
                name = src.rsplit("/", 1)[-1]
                if "runs/cases/" in src:
                    src = cases_dir / src.split("runs/cases/", 1)[1]
                else:
                    src = built.get(name) or work / src.split("runs/work/agent/", 1)[1]
                target = log.parent / Path(e["out"].replace("\\", "/")).name
                out = tmp / log.parent.name / f"step{i}_{target.name}"
                args = [rd.TOOL, "repair", "--file", src, "--action", e["action"], "--out", out]
                if e.get("param") is not None:
                    args[6:6] = ["--param", e["param"]]
                subprocess.run([rd.PY, *map(str, args)], cwd=REPO, capture_output=True, text=True, check=True)
                built[target.name] = out
                if target.exists():
                    checked += 1
                    matched += rd.drift.forcing_hash(out, None) == rd.drift.forcing_hash(target, None)
                else:
                    shutil.copyfile(out, target)
                    rebuilt += 1
    finally:
        shutil.rmtree(tmp, ignore_errors=True)
    demo.say(f"  agent {run}: {len(decisions(REPO / 'runs/results/agent' / run))} saved decisions replayed "
             f"(no Claude call); repaired files rebuilt {rebuilt}, re-checked {checked}")
    if checked:
        demo.check(f"agent {run}: repaired files reproduce with the frozen tool", matched == checked,
                   f"{matched}/{checked} identical in value")


def fig(name, alt):
    return f"![{alt}](final_figures/{name})"


def steps_text(d):
    s = rd._steps(d)
    parts = [f"{x.get('action')} {x['param']:+g}" if isinstance(x.get("param"), (int, float)) and
             x.get("action") == "shift_time" else
             f"{x.get('action')} {x.get('param')}" if x.get("param") is not None else str(x.get("action")) for x in s]
    ch = d.get("choice", "missing")
    txt = (ch if not parts else f"{ch}: {', '.join(parts)}" if ch in ("repair", "fused")
           else f"{ch} (after trying {', '.join(parts)})")
    if d.get("criterion"):
        txt += f" ({d['criterion']})"
    return txt + (" + re-forecast" if d.get("reforecast") else "")


def sim_section():
    """Before us / rule table / agent, from src/final_sim_viz.py's outputs."""
    f = SIM / "sim_summary.json"
    if not f.exists():
        return []
    s = json.loads(f.read_text(encoding="utf-8"))
    grid = {(r["forcing"], r["planner"]): r for r in s["grid"]}
    dec = {r["forcing"]: r for r in s["decisions_seed0"]}
    rows = []
    for t, x in s["tiers"].items():
        g, d = grid[(x["forcing"], x["planner"])], dec[x["forcing"]]
        rows.append([x["name"], f"{d['silent_errors']} of {d['periods']}", str(d["escalations"]),
                     f"{g['mean_p_found_24h']:.3f} ({g['se_over_seeds']:.3f})"])
    L = ["## Before us, with our rule table, with our agent (visual simulation)",
         "The same deliveries and the same real drifter, searched three ways (`src/final_sim_viz.py`): **before** = "
         "radar fed to OpenDrift as delivered and a standard IAMSAR square search; **script** = our v2 loop rule "
         "table and the highest-odds plan; **agent** = our loop agent and the highest-odds plan (escalated periods "
         "use the model, as no person is in the loop). The highest-odds runs are the same runs as the loop above "
         "(checked).", "",
         rd.table(["Set-up", "Silent errors (seed 0)", "Escalations", f"P(found by 24 h), mean over "
                   f"{s['seeds']} seeds (SE)"], rows), "",
         f"Without quality control, the highest-odds plan alone gives {grid[('no_qc', 'greedy')]['mean_p_found_24h']:.3f}, "
         "so most of the gap between before and after is the currents, not the planner.", ""]
    runs = pd.read_csv(SIM / "sim_runs.csv")
    last = runs[runs["period"] == runs.groupby("scenario")["period"].transform("max")]
    m = last.groupby(["scenario", "forcing", "planner"])["p_found_cum"].mean()
    beat = [sid for sid in sorted(set(last["scenario"])) if m[(sid, "no_qc", "iamsar")] >
            max(m[(sid, "rules", "greedy")], m[(sid, "agent", "greedy")])]
    if beat:
        L += [f"**Where before did better:** in {', '.join(beat)} the IAMSAR square on the radar as delivered found the "
              "drifter more often than both of our set-ups: the large square covered the drifter where our forecasts "
              "were off.", ""]
    L += ["![forcing x planner](final_sim/sim_grid.png)", "",
         "Each part on its own: which currents (rows) and which search plan (open circle: IAMSAR square; filled "
         "square: highest-odds). Right: periods that used faulty radar.", "",
         "![by scenario](final_sim/sim_by_scenario.png)", ""]
    for sid in sorted({p.name.split("_")[1] for p in SIM.glob("sim_*_maps.png")}, key=lambda x: (x[0], int(x[1:]))):
        L += [f"### Scenario {sid}: {FAULTS.get(sid, 'not stated')}",
              f"![{sid} maps](final_sim/sim_{sid}_maps.png)", "",
              f"![{sid} currents](final_sim/sim_{sid}_currents.png)", ""]
        if (SIM / f"sim_{sid}_hourly.gif").exists():
            L += [f"Hour by hour: ![{sid} hourly](final_sim/sim_{sid}_hourly.gif)", ""]
    return L


def drifter_cfg(name, letter, gen, cases, results, base, rules, runs, data, did, track, region, sim, loop_work):
    return dict(name=name, letter=letter, gen=gen, cases=cases, results=results, base=base, rules=rules, runs=runs,
                data=data, id=did, track=track, region=region, sim=sim, loop_work=loop_work)


DRIFTERS_2026 = [drifter_cfg("New York", "N", ["src/make_loop_cases_ny.py"], NY_CASES, NY, "baseline_loop_ny",
                             "loop_rules_ny", NY_RUNS, NY_DATA, 7810651, ("2026-09-23 00:00", "2026-12-02 00:00"),
                             "ny2026", SIM_NY, REPO / "runs" / "work" / "ny" / "loop")]
for _name, _reg, _l, _runs, _id, _track, _key in (
        ("Delmarva", "delmarva", "D", ["loopde_rep1", "loopde_rep2"], 7810640, ("2026-09-02 00:00", "2026-09-24 00:00"),
         "delmarva2026"),
        ("Mendocino, September", "mendo_sep", "S", ["loopms_rep1", "loopms_rep2"], 7810648,
         ("2026-09-08 00:00", "2026-09-23 00:00"), "mendosep2026"),
        ("Mendocino, November", "mendo_nov", "V", ["loopmn_rep1", "loopmn_rep2"], 7810647,
         ("2026-11-15 00:00", "2026-12-02 00:00"), "mendonov2026")):
    DRIFTERS_2026.append(drifter_cfg(
        _name, _l, ["src/make_loop_cases_extra.py", "--region", _reg], REPO / "runs" / f"cases_loop_{_reg}",
        REPO / "runs" / "results" / "extra" / _reg, "baseline_loop", "loop_rules", _runs,
        {"clean": REPO / "data" / f"hfr6_{_reg}.nc", "model": REPO / "data" / f"espc_{_reg}.nc",
         "drifters": REPO / "data" / "drifters" / f"drifter_{_id}_2026.csv"}, _id, _track, _key,
        OUT / f"final_sim_{_reg}", REPO / "runs" / "work" / "extra" / _reg / "loop"))
# The OSMC feed has no positions 2026-09-10 22:00..09-11 00:00 (every buoy): D3's search cannot be scored.
DRIFTERS_2026[1]["scenarios"] = ["D1", "D2", "D4", "D5", "D6", "D7", "D8"]


def loop_args(d):
    return ["--clean", d["data"]["clean"], "--model", d["data"]["model"], "--drifters", d["data"]["drifters"],
            "--drifter-id", str(d["id"]), "--track", *d["track"],
            *(["--scenarios", *d["scenarios"]] if d.get("scenarios") else [])]


def drifter_stage(demo, d, seeds, sim_seeds):
    """A 2026 drifter (New York, Delmarva, Mendocino): rerun and check everything that can be rerun without Claude."""
    L, res, cases = d["letter"], d["results"], d["cases"]
    missing = [str(f.relative_to(REPO)) for f in d["data"].values() if not f.exists()]
    if missing:
        demo.say(f"  skipped: {', '.join(missing)} not found (docs/data_sources.md); the report uses the committed "
                 f"{d['name']} results")
        return False
    if not (res / "loop_all_seeds30" / "periods.csv").exists():
        demo.say(f"  skipped: {d['name']} has no committed 30-seed loop yet")
        return False
    tmp = Path(tempfile.mkdtemp(prefix="sar_2026_"))
    try:
        demo.run(REPO / d["gen"][0], *d["gen"][1:], "--out", tmp / "c", label=f"loop deliveries {L}")
        ids = sorted(p.name for p in (tmp / "c").iterdir() if p.is_dir())
        if not any((cases / c / "radar.nc").exists() for c in ids):
            shutil.copytree(tmp / "c", cases, dirs_exist_ok=True)
            demo.say(f"  {d['name']} deliveries were missing; written to {cases.relative_to(REPO)}")
        else:
            n = sum(rd.drift.forcing_hash(tmp / "c" / c / f, None) == rd.drift.forcing_hash(cases / c / f, None)
                    for c in ids for f in ("radar.nc", "model.nc"))
            demo.check(f"regenerated loop deliveries {L} equal {cases.relative_to(REPO)}", n == 2 * len(ids),
                       f"{n}/{2 * len(ids)} radar and model files identical in value")
    finally:
        shutil.rmtree(tmp, ignore_errors=True)
    ids = sorted(p.name for p in cases.iterdir() if p.is_dir())
    bl = rerun(demo, f"{d['base']}_{L}", "src/baseline.py", cases, res / d["base"], ["--cases", *ids])
    lr = rerun(demo, f"{d['rules']}_{L}", "src/loop_rules_v2.py", cases, res / d["rules"])
    for r in d["runs"]:
        replay_repairs(demo, r, cases)
    n_same, n, _ = rd.same_decisions(*[decisions(REPO / "runs/results/agent" / r) for r in d["runs"]])
    demo.say(f"  agent repeat agreement {d['runs'][0]} vs {d['runs'][1]}: {n_same}/{n} identical decisions")
    out = LOOP / L
    demo.run(REPO / "src" / "sar_loop_v2.py", "--cases-dir", cases, *loop_args(d), "--baseline", bl[0],
             "--baseline-work", bl[1], "--decisions", f"{d['rules']}={lr[0].relative_to(REPO)}:{lr[1].relative_to(REPO)}",
             *[x for r in d["runs"] for x in ("--decisions", f"agent_{r}=runs/results/agent/{r}:runs/work/agent/{r}")],
             "--work", d["loop_work"], "--seeds", seeds, "--refs", "perfect", f"agent_{d['runs'][0]}",
             "--out", out, label=f"loop {L}")
    cols = ["scenario", "policy", "period", "seed", "choice", "silent_error", "pod_truth", "p_found_cum"]
    committed = res / "loop_all_seeds30"
    new = pd.read_csv(out / "periods.csv")[cols].sort_values(cols[:4]).reset_index(drop=True)
    old = pd.read_csv(committed / "periods.csv")[cols]
    old = old[old["seed"] < seeds].sort_values(cols[:4]).reset_index(drop=True)
    ok = len(new) == len(old) and (new[cols[:6]].astype(str) == old[cols[:6]].astype(str)).all().all() and \
        ((new["p_found_cum"] - old["p_found_cum"]).abs().max() < 1e-9)
    demo.check(f"loop {L} reproduces {committed.relative_to(REPO)} for seeds 0-{seeds - 1}", ok,
               f"{len(new)} rows compared")
    if sim_seeds:
        shutil.rmtree(d["sim"], ignore_errors=True)
        demo.run(REPO / "src" / "final_sim_viz.py", "--region", d["region"], "--seeds", sim_seeds, "--out", d["sim"],
                 "--work", d["loop_work"], "--rules", f"{L}={lr[0]}:{lr[1]}", label=f"simulation {L}")
        sim = pd.read_csv(d["sim"] / "sim_runs.csv")
        sim = sim[sim["planner"] == "greedy"].assign(policy=lambda x: x["forcing"].map(
            {"no_qc": "no_qc", "rules": d["rules"], "agent": f"agent_{d['runs'][0]}", "perfect": "perfect"}))
        old = pd.read_csv(committed / "periods.csv")
        key = ["scenario", "policy", "period", "seed"]
        m = sim.merge(old[old["seed"] < sim_seeds], on=key, suffixes=("", "_old"))
        ok = len(m) == len(sim) > 0 and (m["p_found_cum"] - m["p_found_cum_old"]).abs().max() < 1e-9
        demo.check(f"{d['name']} simulation's highest-odds runs equal {committed.relative_to(REPO)}", ok,
                   f"{len(m)}/{len(sim)} rows matched")
    return True


def ny_section():
    """The second drifter, from committed results (and final_sim_ny/ when the demo drew it)."""
    f = NY / "loop_all_seeds30" / "summary.json"
    if not f.exists():
        return []
    s = json.loads(f.read_text(encoding="utf-8"))
    names = {"no_qc": "No QC", "model_only": "Model only", "scripted": "Rule table v1", "loop_rules_ny": "Loop rules v2",
             "agent_loopny_rep1": "Loop agent (repeat 1)", "agent_loopny_rep2": "Loop agent (repeat 2)",
             "perfect": "Perfect radar (reference)"}
    pol = {p["policy"]: p for p in s["policies"]}
    over = {p["policy"]: p for p in s["over_seeds"]}
    paired = {d["policy"]: d for d in s["paired"] if d["reference"] == "perfect"}
    per = pd.read_csv(NY / "loop_all_seeds30" / "periods.csv")
    n_per = int(per[(per["seed"] == 0) & (per["policy"] == "perfect")].shape[0])
    rows = []
    for k, label in names.items():
        if k in pol:
            p, d = pol[k], paired.get(k)
            rows.append([label, f"{p['silent_errors']}/{n_per}", p["escalations"], p["false_alarms"],
                         f"{p['reforecasts']} ({p['reforecasts_unclean']})", f"{over[k]['mean_p_found_24h']:.3f}",
                         f"{d['mean_diff']:+.4f} ({d['se_over_seeds']:.4f})" if d else "—"])
    fc = json.loads((REPO / "runs/results/y2026_ny/forecast_6km_wind/summary.json").read_text(encoding="utf-8"))["all"]
    sd = json.loads((REPO / "runs/results/y2026/forecast/summary.json").read_text(encoding="utf-8"))["all"]
    fcr = lambda d, k: f"{d[k]['mean_sep_km_24h']:.1f}"  # noqa: E731
    L = ["## A second drifter in the loop: New York Bight, 2026",
         "Why: NOAA NCEI's radar archive is offline through 2026-12-31, and NOAA CoastWatch keeps only the last 3 "
         "months. Of the near-real-time drifters off the US West and East Coasts in 2026-09..12, buoy 7810651 had "
         "radar at or next to it in 97% of its hours (6 km product, 2026-09-23..12-02). Model: HYCOM ESPC-D-V02; "
         "wind: ERA5. Buoy type and drogue: not stated. The data are in data/ (not in git; docs/data_sources.md).", "",
         "**24 h forecasts vs the drifter** (mean miss, km; `src/forecast_2026.py`). A second 2026 drifter off San "
         "Diego is shown for contrast: there, the frozen check rejects clean radar in 131 of 157 windows.", "",
         rd.table(["Drifter", "Radar + model", "Model only", "No motion", "Radar + model, 1% wind", "3% wind"],
                  [["New York 7810651 (261 windows)", fcr(fc, "radar_blend|0"), fcr(fc, "model_only|0"),
                    fcr(fc, "no_motion|0"), fcr(fc, "radar_blend|0.01"), fcr(fc, "radar_blend|0.03")],
                   ["San Diego 7810689 (165 windows)", fcr(sd, "radar_blend|0"), fcr(sd, "model_only|0"),
                    fcr(sd, "no_motion|0"), fcr(sd, "radar_blend|0.01"), fcr(sd, "radar_blend|0.03")]]), "",
         f"**The search loop on New York** (8 scenarios N1-N8 x 4 periods, seed 1211, generated after "
         f"`src/make_loop_cases_ny.py` was committed; {s['seeds']} forecast seeds). *False alarm* = clean radar "
         "not used.", "",
         rd.table(["Policy", "Silent errors", "Escalations", "False alarms", "Re-forecasts (with faulty radar)",
                   "Mean P(found by 24 h)", "Paired difference vs perfect (SE)"], rows), "",
         "The three false alarms of the v2 rules and of both agent runs are the same deliveries (N5_p1, N8_p1, N8_p2): "
         "the real ESPC model exceeds the frozen 3.0 m/s speed bound (set on October 2021 Pacific data) at 7 of 562 "
         "time steps east of Nantucket, so `check_model` fails and v2 escalates (`model_fails`). In N3 (radar "
         "x1.25) the agent's two runs differed: repeat 1 rescaled by 0.8 and checked it against period 1's radar; "
         "repeat 2 escalated. Both made no silent error; the rule tables used the faulty radar.", ""]
    by = s["p_found_24h_by_scenario_mean_over_seeds"]
    cols = [c for c in ("no_qc", "model_only", "scripted", "loop_rules_ny", "agent_loopny_rep1", "perfect")
            if c in next(iter(by.values()))]
    L += ["**Mean P(found by 24 h) per scenario**", "",
          rd.table(["Scenario", "Fault", *[names[c].replace(" (repeat 1)", "") for c in cols]],
                   [[sid, NY_FAULTS.get(sid, ""), *[f"{v[c]:.3f}" for c in cols]] for sid, v in by.items()]), ""]
    if (SIM_NY / "sim_grid.png").exists():
        L += ["![New York: forcing x planner](final_sim_ny/sim_grid.png)", "",
              "![New York by scenario](final_sim_ny/sim_by_scenario.png)", ""]
        for sid in sorted({p.name.split("_")[1] for p in SIM_NY.glob("sim_*_maps.png")}):
            L += [f"### New York {sid}: {NY_FAULTS.get(sid, 'not stated')}",
                  f"![{sid} maps](final_sim_ny/sim_{sid}_maps.png)", ""]
            if (SIM_NY / f"sim_{sid}_hourly.gif").exists():
                L += [f"Hour by hour: ![{sid} hourly](final_sim_ny/sim_{sid}_hourly.gif)", ""]
    return L


def extra_section():
    """Three more 2026 drifters (Delmarva, Mendocino Sep/Nov), from committed results (and figures if drawn)."""
    extra = [d for d in DRIFTERS_2026 if d["letter"] != "N" and (d["results"] / "loop_all_seeds30" / "summary.json").exists()]
    if not extra:
        return []
    fc = lambda r, k: f"{json.loads((REPO / 'runs/results/extra' / f'forecast_{r}' / 'summary.json').read_text(encoding='utf-8'))['all'][k]['mean_sep_km_24h']:.1f}"  # noqa: E731,E501
    regs = {"D": ("delmarva", "Delmarva 7810640"), "S": ("mendo_sep", "Mendocino 7810648, September"),
            "V": ("mendo_nov", "Mendocino 7810647, November")}
    L = ["## Three more 2026 drifters: Delmarva and Mendocino (September, November)",
         "Same steps as New York (owner-approved overnight run, 2026-12-03). Radar from NOAA NDBC's THREDDS server "
         "(`src/data/pull_ndbc_hfr.py`, the source of the CoastWatch datasets, which were not loaded that night; "
         "checked identical on two New York days). The frozen check passes most clean windows (Delmarva 77/78, "
         "September 45/49, November 52/62; every failure is the lag test). Scenarios: hardest fault first "
         "(`src/make_loop_cases_extra.py`, committed before generation). D3 (100x + 3 h shift) is left out of the "
         "loop: the OSMC feed has no positions 2026-09-10 22:00..09-11 00:00 for any buoy; its decisions were "
         "checked directly (agent and v1 rule table repaired it exactly; v2 escalated).", "",
         "**24 h forecasts vs the drifter** (mean miss, km; windows every 6 h)", "",
         rd.table(["Drifter", "Radar + model", "Model only", "No motion", "Radar + model, 1% wind", "3% wind"],
                  [[name, fc(r, "radar_blend|0"), fc(r, "model_only|0"), fc(r, "no_motion|0"),
                    fc(r, "radar_blend|0.01"), fc(r, "radar_blend|0.03")] for r, name in regs.values()]), ""]
    for d in extra:
        s = json.loads((d["results"] / "loop_all_seeds30" / "summary.json").read_text(encoding="utf-8"))
        pol = {p["policy"]: p for p in s["policies"]}
        over = {p["policy"]: p for p in s["over_seeds"]}
        paired = {x["policy"]: x for x in s["paired"] if x["reference"] == "perfect"}
        per = pd.read_csv(d["results"] / "loop_all_seeds30" / "periods.csv")
        n_per = int(per[(per["seed"] == 0) & (per["policy"] == "perfect")].shape[0])
        r1, r2 = (f"agent_{r}" for r in d["runs"])
        names = {"no_qc": "No QC", "model_only": "Model only", "scripted": "Rule table v1", "loop_rules": "Loop rules v2",
                 r1: "Loop agent (repeat 1)", r2: "Loop agent (repeat 2)", "perfect": "Perfect radar (reference)"}
        rows = []
        for k, label in names.items():
            if k in pol:
                p, x = pol[k], paired.get(k)
                rows.append([label, f"{p['silent_errors']}/{n_per}", p["escalations"], p["false_alarms"],
                             f"{p['reforecasts']} ({p['reforecasts_unclean']})", f"{over[k]['mean_p_found_24h']:.3f}",
                             f"{x['mean_diff']:+.4f} ({x['se_over_seeds']:.4f})" if x else "—"])
        sc = sorted(s["p_found_24h_by_scenario_mean_over_seeds"])
        L += [f"### {d['name']} ({sc[0]}-{sc[-1]}{', without D3' if d['letter'] == 'D' else ''}; "
              f"{s['seeds']} forecast seeds)", "",
              rd.table(["Policy", "Silent errors", "Escalations", "False alarms", "Re-forecasts (with faulty radar)",
                        "Mean P(found by 24 h)", "Paired difference vs perfect (SE)"], rows), ""]
        if (d["sim"] / "sim_grid.png").exists():
            rel = d["sim"].name
            L += [f"![{d['name']}: forcing x planner]({rel}/sim_grid.png)", ""]
            for sid in sorted({p.name.split("_")[1] for p in d["sim"].glob("sim_*_maps.png")}):
                L += [f"{sid}: ![{sid} maps]({rel}/sim_{sid}_maps.png)", ""]
    L += ["In Mendocino November, the agent's two repeats disagreed on V1 (radar 25% too fast): repeat 1 escalated "
          "(the radar now and the radar used before disagree, and the tools cannot say which is right); repeat 2 "
          "decided the earlier, clean radar was the faulty one, citing \"the clean value of about 1.1\" for the "
          "radar/model speed ratio, a number no tool gave, then used the faulty radar and re-forecast with it "
          "(3 silent errors). This is the first loop-agent silent error on any drifter, and the first time the "
          "invented reference (seen before in L3 and M4) changed a decision.", ""]
    return L


def report(demo, commit, seeds_run, all_dir):
    s4 = json.loads((SCORES / "summary.json").read_text(encoding="utf-8"))["policies"]
    sl = json.loads((all_dir / "summary.json").read_text(encoding="utf-8"))
    per = pd.read_csv(all_dir / "periods.csv")
    seeds, n_scen = sl["seeds"], len(sl["scenarios"])
    L = ["# Final project demo: v2 skill and rule table (core 4), agent judgement in the search loop (core 1)", "",
         f"Written by `python src/run_final_demo.py` at commit `{commit}`. No Claude calls: the agents' saved "
         "decisions are replayed and their repaired files rebuilt with the frozen tool. All cases were generated "
         "after the code that makes and judges them was committed.", "",
         "## Checks", rd.table(["Check", "Result", "Detail"], [[n, "PASS" if ok else "FAIL", d]
                                                             for n, ok, d in demo.checks]), "",
         "## What the final project adds",
         "- **Core 4, v2 of the skill and rule table.** v2 first checks the model on its own (`check_model`) and "
         "escalates to a person on four stated criteria: the model fails its check (`model_fails`), a time shift "
         "combined with another repair (`shift_plus_repair`), contradictory evidence, or a tool error. It does not "
         "try to correct the time-shift bias, because the clean radar's own best lag drifts (figure below).",
         "- **Core 1, judgement inside the search loop.** Every 6 h a new radar delivery arrives. The loop agent "
         "sees its own earlier decisions and compares the radar it would use now with the radar it used before "
         "over the same hours (`loop_tools.py history`). It may also re-forecast earlier periods with better radar.",
         "", "## Core 4: 24 fresh cases (seed 1208)",
         "*Acceptable* = a choice the answer key allows. *Silent error* = faulty radar used. *Radar recovered* = "
         "radar used correctly, of the cases where it was usable. Scored now by `src/score_v2.py`.", ""]
    rows = []
    for k, label in CORE4_NAMES.items():
        if k in s4:
            p = s4[k]
            rows.append([label, f"{p['acceptable']}/{p['cases']}", p["silent_errors"],
                         p.get("silent_errors_shift_off_by_1h", 0), f"{p['radar_recovered']}/{p['radar_recoverable']}",
                         p["needed_escalations"], p["missed_escalations"], p["unneeded_escalations"]])
    L += [rd.table(["Policy", "Acceptable", "Silent errors", "of which shift 1 h off", "Radar recovered",
                    "Needed escalations", "Missed escalations", "Unneeded escalations"], rows), "",
          fig("final_core4.png", "Core 4 per policy"), "", "**Acceptable decisions per kind of case**", ""]
    keys = [k for k in ("baseline_v1", "baseline_v2", "agent_v2c_skill1_rep1", "agent_v2c_skill2_rep1") if k in s4]
    groups = [g for g in GROUPS if g in s4[keys[0]]["by_group"]]
    L += [rd.table(["Kind of case", "Cases", *[CORE4_NAMES[k].replace(" (repeat 1)", "") for k in keys]],
                   [[GROUPS[g], s4[keys[0]]["by_group"][g]["cases"],
                     *[s4[k]["by_group"][g]["acceptable"] for k in keys]] for g in groups]), "",
          "Every policy that repaired a single time shift got it exactly 1 h off, which the key counts as a silent "
          "error. Why v2 routes shifts to a person instead of correcting them:", "",
          fig("final_lag.png", "Clean radar's best lag and the cost of a leftover offset"), "",
          f"## Core 1: the search loop, {n_scen} scenarios x 4 periods, {seeds} forecast seeds",
          "Two sets, each generated after its generator was committed: L1-L6 (seed 1209) and M1-M8 (seed 1210, "
          "adds radar outages, where re-forecasting has something to recover). "
          "*P(found by 24 h)* = 1 - product of (1 - chance each period's plan would have found the real drifter). "
          "*Silent error* = radar used that differs from the clean radar over the period. *Paired difference* = per "
          "seed, the mean over scenarios of (policy - perfect radar), then mean and standard error over seeds."]
    if seeds_run < seeds:
        L += ["", f"This run reran seeds 0-{seeds_run - 1} of both sets and checked every row against the committed "
              f"{seeds}-seed runs; the tables below are those committed runs (`python src/run_final_demo.py "
              f"--seeds {seeds}` reruns all of it)."]
    pol = {p["policy"]: p for p in sl["policies"]}
    over = {p["policy"]: p for p in sl["over_seeds"]}
    paired = {d["policy"]: d for d in sl["paired"] if d["reference"] == "perfect"}
    rows = []
    for k, label in LOOP_NAMES.items():
        if k in pol:
            p, d = pol[k], paired.get(k)
            rows.append([label, f"{p['silent_errors']}/{p['periods']}", p["escalations"],
                         f"{p['reforecasts']} ({p['reforecasts_unclean']})", f"{over[k]['mean_p_found_24h']:.3f}",
                         f"{d['mean_diff']:+.4f} ({d['se_over_seeds']:.4f})" if d else "—"])
    L += ["", rd.table(["Policy", "Silent errors", "Escalations", "Re-forecasts (with faulty radar)",
                        "Mean P(found by 24 h)", "Paired difference vs perfect (SE)"], rows), "",
          fig("final_core1.png", "Core 1 per policy"), ""]
    by = sl["p_found_24h_by_scenario_mean_over_seeds"]
    cols = [k for k in LOOP_NAMES if k in next(iter(by.values())) and k != "agent_rep2"]
    L += ["**Mean P(found by 24 h) per scenario**", "",
          rd.table(["Scenario", "Fault", *[LOOP_NAMES[c].replace(" (repeat 1)", "") for c in cols]],
                   [[sid, FAULTS.get(sid, ""), *[f"{v[c]:.3f}" for c in cols]] for sid, v in by.items()]), "",
          "One run is noisy: the same decisions with another forecast seed move one scenario's P(found) by "
          "0.02 to 0.12, more than the gaps between the careful policies. Averaging over seeds removes that noise:", "",
          fig("final_noise.png", "P(found) per seed, perfect radar vs the loop agent"), ""]

    s0 = per[per["seed"] == 0].set_index(["policy", "case"])
    L += ["## Core 1, delivery by delivery: where the policies differ", "", "Silent error marked with **(SE)**.", ""]
    rows, agent = [], {}
    for _, _, cases_dir, runs, _, base_c, rules_c in LOOP_SETS:
        a = decisions(REPO / "runs" / "results" / "agent" / runs[0])
        agent.update(a)
        v1, rules = decisions(V2 / base_c), decisions(V2 / rules_c)
        for c in sorted(a):
            texts = [steps_text(x.get(c, {})) for x in (v1, rules, a)]
            if len(set(texts)) == 1:
                continue
            marks = [" **(SE)**" if bool(s0.loc[(p, c), "silent_error"]) else ""
                     for p in ("scripted", "loop_rules_v2", "agent_rep1")]
            rows.append([c, *[t + m for t, m in zip(texts, marks)]])
    L += [rd.table(["Delivery", "Rule table v1", "Loop rules v2", "Loop agent"], rows), ""]
    for c in ("L4_p2", "M5_p2", "L3_p3"):
        if c in agent:
            L += [f"**{c}**, loop agent's reason: {agent[c].get('reason', 'not stated')}", ""]

    out = [sid for sid in ("M1", "M3", "M8") if sid in set(per["scenario"])]
    if out:
        t = (per[per.scenario.isin(out) & per.policy.isin(["scripted", "agent_rep1", "perfect"])]
             .groupby(["scenario", "period", "policy"]).agg(km=("datum_to_truth_km", "mean"),
                                                            pod=("pod_truth", "mean"))
             .unstack("policy"))
        refc = per[(per.policy == "agent_rep1") & (per.seed == 0)].set_index(["scenario", "period"])["reforecast"]
        L += ["## Re-forecasting after a radar outage (M1, M3, M8)",
              "During an outage both the rule table and the agent use the model. When the radar comes back, the "
              "agent re-forecasts the outage periods with it; the rule table does not. Everything else is the "
              "same, so this isolates the re-forecast. Means over the seeds:", "",
              rd.table(["Scenario", "Period", "Agent re-forecast", "Distance forecast centre - drifter (km): rule "
                        "table / agent / perfect", "Chance found this period: rule table / agent / perfect"],
                       [[sid, k, "yes" if refc.get((sid, k)) else "",
                         f"{t.loc[(sid, k), ('km', 'scripted')]:.1f} / {t.loc[(sid, k), ('km', 'agent_rep1')]:.1f} / "
                         f"{t.loc[(sid, k), ('km', 'perfect')]:.1f}",
                         f"{t.loc[(sid, k), ('pod', 'scripted')]:.3f} / {t.loc[(sid, k), ('pod', 'agent_rep1')]:.3f} / "
                         f"{t.loc[(sid, k), ('pod', 'perfect')]:.3f}"] for sid, k in t.index]), "",
              "Re-forecasting with clean radar helped in M3 and hurt in M1 and M8. In M1 the radar forecast over "
              "the outage hours was further from this drifter than the model forecast (period 3: perfect radar "
              "5.2 km, rule table 3.5 km), and the earlier searches were placed on the model forecast, which moves "
              "the re-forecast map further still. In M8 the re-forecast centre was closer to the drifter, but the "
              "plan found it less often. With one drifter this does not show that re-forecasting is wrong in "
              "general, only that it did not help here.", ""]
    L += sim_section()
    L += ny_section()
    L += extra_section()
    L += ["## What the demo shows, and its limits",
          "- **Decisions:** v2 made the rule table and the agent safer on fresh cases (more broken models escalated, "
          "every shift + fault case handled). In the loop the agent with memory made no silent errors in "
          f"{pol['agent_rep1']['periods']} periods; the rule tables made {pol['scripted']['silent_errors']} (v1) "
          f"and {pol['loop_rules_v2']['silent_errors']} (v2 loop rules). Its two repeats made the same decisions.",
          "- **Searches:** finding the drifter does not reward correct decisions here. The agent scores slightly "
          "below perfect radar and the rule tables: its escalations hand the period to the model (in reality a "
          "person would decide), and faulty radar sometimes lands closer to this one drifter than clean radar "
          "(L3, M4, M5, M6). Silent errors stay the measure of decision quality.",
          "- **The agent's reasons sometimes cite a number no tool gave** (\"the clean value of about 1.1\", L3 and "
          "M4), against its own rule; the decisions did not depend on it.",
          "- **A second drifter (New York 2026)** repeats the decision result on new data: the loop agent made no "
          "silent errors, the rule tables did. There radar helps the search (model only is 0.007 below perfect "
          "radar), but faulty radar again sometimes lands closer to the drifter. The frozen thresholds do not all "
          "carry over: v2 escalates clean deliveries because the real model is faster than the October-based bound.",
          "- **Three more 2026 drifters (Delmarva, Mendocino September and November)**: over the four 2026 drifters "
          "(100 scored periods per policy), the loop agent made 0 silent errors in 7 of 8 runs and 3 in one "
          "(Mendocino November repeat 2, V1, after citing a number no tool gave); rule table v1 made 19, the v2 "
          "rules 15. Its mean P(found) stays within 0.014 of perfect radar on every drifter.",
          "- **Not tested:** the core-4 benchmark on new data; drifters whose drogue status is known (not stated for "
          "any 2026 buoy). The seed standard error covers forecast noise only.", "",
          "Commands: docs/pipeline.md (F1-F27). Work log: LOG.md. Run log: `demo_results/final_run_log.txt`."]
    (OUT / "final_demo.md").write_text("\n".join(L) + "\n", encoding="utf-8")


def main(argv=None):
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--seeds", type=int, default=3, help="forecast seeds to rerun in the loop (30 = all)")
    ap.add_argument("--sim-seeds", type=int, default=3, help="seeds for the visual simulation (0 = skip it)")
    a = ap.parse_args(argv)
    if (REPO / "heldout").is_dir() and any((REPO / "heldout").iterdir()):
        sys.exit("heldout/ inside the repository is not empty; keys belong outside it (default ~/sar_heldout/).")
    for d in (SCORES, LOOP, FIGS, SIM):
        shutil.rmtree(d, ignore_errors=True)
    demo = rd.Demo(OUT / "final_run_log.txt")
    commit = subprocess.run(["git", "rev-parse", "--short", "HEAD"], cwd=REPO, capture_output=True,
                            text=True).stdout.strip()
    demo.say(f"run_final_demo at commit {commit}; seeds {a.seeds}")

    demo.say("\n=== 0. Frozen v1 files ===")
    bad = [f for f, h in FROZEN.items() if sha(REPO / f) != h]
    demo.check("v1 files unchanged (forcing_tools.py, its SKILL.md, thresholds.yaml, baseline.py, sar_loop.py, "
               "make_loop_cases.py, inject_faults.py)", not bad, f"changed: {bad}" if bad else "7/7 SHA-256 match")

    demo.say("\n=== 1. Cases: regenerate and compare ===")
    tmp = Path(tempfile.mkdtemp(prefix="sar_final_"))
    try:
        cases_stage(demo, tmp)
    finally:
        shutil.rmtree(tmp, ignore_errors=True)

    demo.say("\n=== 2. Decide: rule tables rerun, agents replayed ===")
    b1 = rerun(demo, "baseline_v1_v2cases", "src/baseline.py", CASES, V2 / "baseline_v1")
    b2 = rerun(demo, "baseline_v2_v2cases", "src/baseline_v2.py", CASES, V2 / "baseline_v2")
    for r in AGENT_RUNS:
        replay_repairs(demo, r, CASES)
    loop_dec = {}
    for tag, _, cases_dir, runs, _, base_c, rules_c in LOOP_SETS:
        ids = sorted(p.name for p in cases_dir.iterdir() if p.is_dir())
        bl = rerun(demo, base_c, "src/baseline.py", cases_dir, V2 / base_c, ["--cases", *ids])
        lr = rerun(demo, rules_c, "src/loop_rules_v2.py", cases_dir, V2 / rules_c)
        for r in runs:
            replay_repairs(demo, r, cases_dir)
        loop_dec[tag] = (bl, lr)
    for x, y in (AGENT_RUNS[:2], AGENT_RUNS[2:], *[s[3] for s in LOOP_SETS]):
        n_same, n, _ = rd.same_decisions(decisions(REPO / "runs/results/agent" / x),
                                         decisions(REPO / "runs/results/agent" / y))
        demo.say(f"  agent repeat agreement {x} vs {y}: {n_same}/{n} identical decisions")

    demo.say("\n=== 3. Score core 4 (src/score_v2.py) ===")
    demo.run(REPO / "src" / "score_v2.py", "--policy", f"baseline_v1={b1[0]}:{b1[1]}",
             "--policy", f"baseline_v2={b2[0]}:{b2[1]}", "--agent-runs", *AGENT_RUNS, "--out", SCORES, label="score")
    keep = ("acceptable", "silent_errors", "radar_recovered", "needed_escalations", "missed_escalations",
            "unneeded_escalations", "silent_errors_shift_off_by_1h")
    pick = lambda f: {k: {m: v.get(m) for m in keep} for k, v in json.loads(f.read_text())["policies"].items()}  # noqa: E731
    new, old = pick(SCORES / "summary.json"), pick(V2 / "scores" / "summary.json")
    demo.check("core 4 scores equal runs/results/v2/scores", new == old,
               "; ".join(f"{k} {v['acceptable']}/24" for k, v in new.items()))

    demo.say(f"\n=== 4. Core 1 loop, seeds 0-{a.seeds - 1} (src/sar_loop_v2.py) ===")
    cols = ["scenario", "policy", "period", "seed", "choice", "silent_error", "pod_truth", "p_found_cum"]
    for tag, _, cases_dir, runs, committed, _, _ in LOOP_SETS:
        bl, lr = loop_dec[tag]
        out = LOOP / tag
        demo.run(REPO / "src" / "sar_loop_v2.py", "--cases-dir", cases_dir, "--baseline", bl[0],
                 "--baseline-work", bl[1],
                 "--decisions", f"loop_rules_v2={lr[0].relative_to(REPO)}:{lr[1].relative_to(REPO)}",
                 *[x for r in runs for x in ("--decisions", f"agent_{r}=runs/results/agent/{r}:runs/work/agent/{r}")],
                 "--seeds", a.seeds, "--refs", "perfect", f"agent_{runs[0]}", "--out", out, label=f"loop {tag}")
        new = pd.read_csv(out / "periods.csv")[cols].sort_values(cols[:4]).reset_index(drop=True)
        old = pd.read_csv(committed / "periods.csv")[cols]
        old = old[old["seed"] < a.seeds].sort_values(cols[:4]).reset_index(drop=True)
        ok = len(new) == len(old) and (new[cols[:6]].astype(str) == old[cols[:6]].astype(str)).all().all() and \
            ((new["p_found_cum"] - old["p_found_cum"]).abs().max() < 1e-9)
        demo.check(f"loop {tag} reproduces {committed.relative_to(REPO)} for seeds 0-{a.seeds - 1}", ok,
                   f"{len(new)} rows compared")
    rename = [f"agent_{r}=agent_rep{i}" for s in LOOP_SETS for i, r in enumerate(s[3], 1)]
    if a.seeds >= 30:
        all_dir = LOOP / "all"
        demo.run(REPO / "src" / "loop_combine.py", "--runs", *[LOOP / s[0] for s in LOOP_SETS], "--rename", *rename,
                 "--out", all_dir, label="combine")
    else:
        all_dir = ALL30

    demo.say("\n=== 5. Figures and report ===")
    demo.run(REPO / "src" / "final_viz.py", "--scores", SCORES / "summary.json", "--loop", all_dir, "--out", FIGS,
             label="figures")
    if a.sim_seeds:
        demo.say(f"\n=== 6. Visual simulation: before us, rule table, agent (seeds 0-{a.sim_seeds - 1}) ===")
        sets = {"v2": "L", "v3": "M"}
        demo.run(REPO / "src" / "final_sim_viz.py", "--seeds", a.sim_seeds, "--out", SIM,
                 *[x for tag, (_, lr) in loop_dec.items() for x in ("--rules", f"{sets[tag]}={lr[0]}:{lr[1]}")],
                 label="simulation")
        sim = pd.read_csv(SIM / "sim_runs.csv")
        sim = sim[sim["planner"] == "greedy"].assign(policy=lambda d: d["forcing"].map(
            {"no_qc": "no_qc", "rules": "loop_rules_v2", "agent": "agent_rep1", "perfect": "perfect"}))
        old = pd.read_csv(ALL30 / "periods.csv")
        key = ["scenario", "policy", "period", "seed"]
        m = sim.merge(old[old["seed"] < a.sim_seeds], on=key, suffixes=("", "_old"))
        ok = len(m) == len(sim) > 0 and (m["p_found_cum"] - m["p_found_cum_old"]).abs().max() < 1e-9 and \
            (m["choice"].astype(str) == m["choice_old"].astype(str)).all()
        demo.check("simulation's highest-odds runs equal runs/results/v2/loop_all_seeds30", ok,
                   f"{len(m)}/{len(sim)} rows matched")
    for k, d in enumerate(DRIFTERS_2026, 7):
        demo.say(f"\n=== {k}. A 2026 drifter: {d['name']} ===")
        drifter_stage(demo, d, a.seeds, a.sim_seeds)
    report(demo, commit, a.seeds, all_dir)
    failed = [c for c in demo.checks if not c[1]]
    demo.say(f"\nwrote demo_results/final_demo.md; checks {len(demo.checks) - len(failed)}/{len(demo.checks)} pass")
    return 1 if failed else 0


if __name__ == "__main__":
    sys.exit(main())
