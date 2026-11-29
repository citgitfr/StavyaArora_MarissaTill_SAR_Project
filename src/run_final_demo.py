"""Final-project demo in one command: v2 skill and rule table (core 4), agent judgement in the search loop (core 1).
No Claude calls: the agents' saved decisions are replayed and their repaired files rebuilt with the frozen tool.

  0. frozen     the v1 files are byte-for-byte what Lab 4 froze (SHA-256 below)
  1. cases      regenerate the 24 v2 cases and the 24 loop deliveries in a temporary folder; check they equal the
                repository's (or write them if missing); the v2 key (~/sar_heldout/labels_v2.json) is compared, never
                printed
  2. decide     rerun the rule tables (v1, v2, v1 on the loop, v2 loop rules) and check they equal the committed
                decisions; rebuild the agents' repaired files from their repair logs
  3. score      core 4: src/score_v2.py on all policies; check it equals runs/results/v2/scores
  4. loop       core 1: src/sar_loop_v2.py with --seeds N (default 3); check every row equals the committed 30-seed
                run (runs/results/v2/loop_v2_seeds30) for those seeds. Tables use the committed 30 seeds unless
                --seeds 30 (about 35 min) reruns them all.
  5. report     figures (src/final_viz.py) and demo_results/final_demo.md

  python src/run_final_demo.py              (about 8 min)
  python src/run_final_demo.py --seeds 30   (about 40 min)
Outputs (regenerated each run): demo_results/final_demo.md, final_run_log.txt, final_scores/, final_loop/,
final_figures/. Work folders: runs/results/_replay_*_v2*, runs/work/_replay_*_v2*.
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
V2 = REPO / "runs" / "results" / "v2"
CASES, LOOP_CASES = REPO / "runs" / "cases_v2", REPO / "runs" / "cases_loop_v2"
KEY = Path.home() / "sar_heldout" / "labels_v2.json"
AGENT_RUNS = ["v2c_skill1_rep1", "v2c_skill1_rep2", "v2c_skill2_rep1", "v2c_skill2_rep2"]
LOOP_RUNS = ["loopv2_rep1", "loopv2_rep2"]
SEEDS30 = V2 / "loop_v2_seeds30"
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
              "loop_rules_v2": "Loop rules v2", "agent_loopv2_rep1": "Loop agent (repeat 1)",
              "agent_loopv2_rep2": "Loop agent (repeat 2)", "perfect": "Perfect radar (reference)"}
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
    demo.run(REPO / "src" / "make_loop_cases_v2.py", "--out", tmp / "cases_loop_v2", label="loop deliveries")
    for tag, new, old in (("v2 cases", tmp / "cases_v2", CASES), ("loop deliveries", tmp / "cases_loop_v2", LOOP_CASES)):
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


def report(demo, commit, seeds_run, loop_dir):
    s4 = json.loads((SCORES / "summary.json").read_text(encoding="utf-8"))["policies"]
    sl = json.loads((loop_dir / "summary.json").read_text(encoding="utf-8"))
    per = pd.read_csv(loop_dir / "periods.csv")
    seeds = sl.get("seeds", 1)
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
          f"## Core 1: the search loop, 6 scenarios x 4 periods (seed 1209), {seeds} forecast seeds",
          "*P(found by 24 h)* = 1 - product of (1 - chance each period's plan would have found the real drifter). "
          "*Silent error* = radar used that differs from the clean radar over the period. *Paired difference* = per "
          "seed, the mean over scenarios of (policy - perfect radar), then mean and standard error over seeds."]
    if seeds_run < seeds:
        L += ["", f"This run reran seeds 0-{seeds_run - 1} and checked every row against the committed {seeds}-seed "
              f"run; the tables below are that committed run (`python src/run_final_demo.py --seeds {seeds}` "
              "reruns all of it)."]
    pol = {p["policy"]: p for p in sl["policies"]}
    over = {p["policy"]: p for p in sl.get("over_seeds", [])}
    paired = {d["policy"]: d for d in sl.get("paired", []) if d["reference"] == "perfect"}
    rows = []
    for k, label in LOOP_NAMES.items():
        if k in pol:
            p, o, d = pol[k], over.get(k, {}), paired.get(k)
            rows.append([label, p["silent_errors"], p["escalations"], f"{p['reforecasts']} ({p['reforecasts_unclean']})",
                         f"{o.get('mean_p_found_24h', p['mean_p_found_24h']):.3f}",
                         f"{d['mean_diff']:+.4f} ({d['se_over_seeds']:.4f})" if d else "—"])
    L += ["", rd.table(["Policy", "Silent errors (of 24)", "Escalations", "Re-forecasts (with faulty radar)",
                        "Mean P(found by 24 h)", "Paired difference vs perfect (SE)"], rows), "",
          fig("final_core1.png", "Core 1 per policy"), ""]
    by = sl.get("p_found_24h_by_scenario_mean_over_seeds", sl["p_found_24h_by_scenario"])
    cols = [k for k in LOOP_NAMES if k in next(iter(by.values())) and k != "agent_loopv2_rep2"]
    L += ["**Mean P(found by 24 h) per scenario**", "",
          rd.table(["Scenario", *[LOOP_NAMES[c].replace(" (repeat 1)", "") for c in cols]],
                   [[sid, *[f"{v[c]:.3f}" for c in cols]] for sid, v in by.items()]), "",
          "One run is noisy: the same decisions with another forecast seed move one scenario's P(found) by "
          "0.02 to 0.12, more than the gaps between the careful policies. Averaging over seeds removes that noise:", "",
          fig("final_noise.png", "P(found) per seed, perfect radar vs the loop agent"), ""]

    agent = decisions(REPO / "runs" / "results" / "agent" / LOOP_RUNS[0])
    rules = decisions(V2 / "loop_rules_v2")
    v1 = decisions(V2 / "baseline_loop_v2")
    s0 = per[per["seed"] == 0].set_index(["policy", "case"])
    L += ["## Core 1, delivery by delivery: where the policies differ", "",
          "Silent error marked with **(SE)**. Scenario faults: L1 clean; L2 x100 in periods 2-3; L3 x1.25 from "
          "period 3; L4 +2 h shift from period 2; L5 x100 + 3 h shift from period 3; L6 swapped components from "
          "period 2.", ""]
    rows = []
    for c in sorted(agent):
        texts = [steps_text(x.get(c, {})) for x in (v1, rules, agent)]
        if len(set(texts)) == 1:
            continue
        marks = [" **(SE)**" if bool(s0.loc[(p, c), "silent_error"]) else ""
                 for p in ("scripted", "loop_rules_v2", "agent_loopv2_rep1")]
        rows.append([c, *[t + m for t, m in zip(texts, marks)]])
    L += [rd.table(["Delivery", "Rule table v1", "Loop rules v2", "Loop agent"], rows), ""]
    for c in ("L4_p2", "L3_p3"):
        if c in agent:
            L += [f"**{c}**, loop agent's reason: {agent[c].get('reason', 'not stated')}", ""]
    L += ["## What the demo shows, and its limits",
          "- **Decisions:** v2 made the rule table and the agent safer on fresh cases (more broken models escalated, "
          "every shift + fault case handled), and in the loop the agent with memory made no silent errors.",
          "- **Searches:** finding the drifter does not reward correct decisions in these scenarios. Faulty radar "
          "can land closer to this one drifter than clean radar (L3, L4), so silent errors stay the measure of "
          "decision quality.",
          "- **Not tested:** a scenario where re-forecasting can help (the agent never had a reason to); more than "
          "one drifter and 6 scenarios (the seed standard error covers forecast noise only); the v2 skill on "
          "different data.", "",
          "Commands: docs/pipeline.md (F1-F13). Work log: LOG.md. Run log: `demo_results/final_run_log.txt`."]
    (OUT / "final_demo.md").write_text("\n".join(L) + "\n", encoding="utf-8")


def main(argv=None):
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--seeds", type=int, default=3, help="forecast seeds to rerun in the loop (30 = all)")
    a = ap.parse_args(argv)
    if (REPO / "heldout").is_dir() and any((REPO / "heldout").iterdir()):
        sys.exit("heldout/ inside the repository is not empty; keys belong outside it (default ~/sar_heldout/).")
    for d in (SCORES, LOOP, FIGS):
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
    loop_ids = sorted(p.name for p in LOOP_CASES.iterdir() if p.is_dir())
    bl = rerun(demo, "baseline_loop_v2", "src/baseline.py", LOOP_CASES, V2 / "baseline_loop_v2",
               ["--cases", *loop_ids])
    lr = rerun(demo, "loop_rules_v2", "src/loop_rules_v2.py", LOOP_CASES, V2 / "loop_rules_v2")
    for r in AGENT_RUNS:
        replay_repairs(demo, r, CASES)
    for r in LOOP_RUNS:
        replay_repairs(demo, r, LOOP_CASES)
    for x, y in (AGENT_RUNS[:2], AGENT_RUNS[2:], LOOP_RUNS):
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
    demo.run(REPO / "src" / "sar_loop_v2.py", "--cases-dir", LOOP_CASES, "--baseline", bl[0], "--baseline-work", bl[1],
             "--decisions", f"loop_rules_v2={lr[0].relative_to(REPO)}:{lr[1].relative_to(REPO)}",
             *[x for r in LOOP_RUNS for x in ("--decisions", f"agent_{r}=runs/results/agent/{r}:runs/work/agent/{r}")],
             "--seeds", a.seeds, "--refs", "perfect", "agent_loopv2_rep1", "--out", LOOP, label="loop")
    cols = ["scenario", "policy", "period", "seed", "choice", "silent_error", "pod_truth", "p_found_cum"]
    new = pd.read_csv(LOOP / "periods.csv")[cols].sort_values(cols[:4]).reset_index(drop=True)
    old = pd.read_csv(SEEDS30 / "periods.csv")[cols]
    old = old[old["seed"] < a.seeds].sort_values(cols[:4]).reset_index(drop=True)
    ok = len(new) == len(old) and (new[cols[:6]].astype(str) == old[cols[:6]].astype(str)).all().all() and \
        ((new["p_found_cum"] - old["p_found_cum"]).abs().max() < 1e-9)
    demo.check(f"loop reproduces {SEEDS30.relative_to(REPO)} for seeds 0-{a.seeds - 1}", ok,
               f"{len(new)} rows compared")
    loop_dir = LOOP if a.seeds >= 30 else SEEDS30

    demo.say("\n=== 5. Figures and report ===")
    demo.run(REPO / "src" / "final_viz.py", "--scores", SCORES / "summary.json", "--loop", loop_dir, "--out", FIGS,
             label="figures")
    report(demo, commit, a.seeds, loop_dir)
    failed = [c for c in demo.checks if not c[1]]
    demo.say(f"\nwrote demo_results/final_demo.md; checks {len(demo.checks) - len(failed)}/{len(demo.checks)} pass")
    return 1 if failed else 0


if __name__ == "__main__":
    sys.exit(main())
