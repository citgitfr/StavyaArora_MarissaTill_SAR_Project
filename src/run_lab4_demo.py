"""Lab 4 demo in one command: the multi-period search loop, cleaning agent vs rule table. No Claude calls.

What happens to every radar delivery (6 scenarios x 4 periods of 6 h, runs/cases_loop/, faults start mid-stream):
  1. decide     the rule table (src/baseline.py, rerun now) and the cleaning agent (saved decisions, replayed) each
                choose fused / repair / model_only / escalate with the same frozen tools; repaired files are rebuilt
                with the frozen tool from the agent's repair log
  2. forcing    approved radar -> one file, radar where it has data, model elsewhere (src/blend.py hard_switch)
  3. forecast   OpenDrift, 500 particles, currents only, K = 1600 m2/s (src/sar_loop.py)
  4. search     highest-odds plan, 3 assets; scored at the real drifter's position; Bayes update; next period
Checks that the replay reproduces the committed results (rule table decisions, agent repaired files, loop summary
runs/results/loop_rep12/summary.json), then writes demo_results/lab4_demo.md.

  python src/run_lab4_demo.py          (about 10 min)
Outputs (regenerated each run): demo_results/lab4_demo.md, demo_results/lab4_run_log.txt, demo_results/lab4_loop/,
demo_results/lab4_figures/ (src/lab4_viz.py: search maps and GIF, planners, spread, wind, Lab 3 vs Lab 4).
"""
import importlib.util
import json
import shutil
import subprocess
import sys
from pathlib import Path

import pandas as pd

REPO = Path(__file__).resolve().parents[1]
_spec = importlib.util.spec_from_file_location("run_demo", REPO / "src" / "run_demo.py")
rd = importlib.util.module_from_spec(_spec)
_spec.loader.exec_module(rd)

CASES = REPO / "runs" / "cases_loop"
OUT = REPO / "demo_results"
LOOP_OUT = OUT / "lab4_loop"
FIGS = OUT / "lab4_figures"
COMMITTED = REPO / "runs" / "results" / "loop_rep12" / "summary.json"
NAMES = {"no_qc": "No QC (radar as delivered)", "model_only": "Model only", "scripted": "Rule table",
         "perfect": "Perfect radar (reference)"}


def name(p):
    return NAMES.get(p, f"Claude agent ({p.removeprefix('agent_')})")


def steps(d):
    s = [f"{x.get('action')}({x['param']:g})" if isinstance(x.get("param"), (int, float))
         else f"{x.get('action')}({x['param']})" if x.get("param") is not None else str(x.get("action"))
         for x in rd._steps(d)]
    ch = d.get("choice", "missing")
    if not s:
        return ch
    return f"{ch} (after trying {', '.join(s)})" if ch not in ("repair", "fused") else f"{ch}: {', '.join(s)}"


def fig(name, alt):
    return f"![{alt}](lab4_figures/{name})"


def report(demo, commit, runs, base_res):
    s = json.loads((LOOP_OUT / "summary.json").read_text(encoding="utf-8"))
    per = pd.read_csv(LOOP_OUT / "periods.csv")
    mp = json.loads((CASES / "mapping.json").read_text(encoding="utf-8"))
    base = rd.decisions(base_res)
    agent = rd.decisions(REPO / "runs" / "results" / "agent" / runs[0])
    a_pol = f"agent_{runs[0]}"
    L = [f"# Lab 4 demo: cleaning agent vs rule table in the search loop", "",
         f"Written by `python src/run_lab4_demo.py` at commit `{commit}`. No Claude calls: the agent's saved decisions "
         "are replayed. One real drifter (October 2021), 6 scenarios x 4 periods of 6 h, radar faults starting "
         "mid-stream. Small differences come from 6 overlapping scenarios; there are no confidence intervals.", "",
         "## Checks", rd.table(["Check", "Result", "Detail"],
                               [[n, "PASS" if ok else "FAIL", d] for n, ok, d in demo.checks]), "",
         "## What happens to each radar delivery",
         "1. **Decide:** the rule table and the agent each choose fused / repair / model_only / escalate, using the "
         "same frozen tools.",
         "2. **Forcing:** approved radar becomes one file with radar where it has data and the model elsewhere; "
         "otherwise the model alone.",
         f"3. **Forecast:** OpenDrift, {s['particles']} particles, currents only, K = {s['K']:g} m2/s.",
         f"4. **Search:** highest-odds plan, {s['assets_per_period']} assets ({s['effort_km2_per_period']} km2 per "
         "period), scored at the real drifter's position; the odds are lowered where nothing was found.", "",
         fig("lab4_lab3_vs_lab4.png", "Lab 3 vs Lab 4 per policy"), "",
         "## Result per policy (6 scenarios x 4 periods)",
         "*Chance found by 24 h* = 1 - product of (1 - chance each period's plan would have found the drifter). "
         "*Silent error* = radar used that differs from the clean radar. *False alarm* = clean radar not used.", ""]
    cost = s.get("agent_cost_usd", {})
    L.append(rd.table(["Policy", "Chance found by 24 h", "Radar periods (of 24)", "Silent errors", "False alarms",
                       "Escalations", "Cost"],
                      [[name(p["policy"]), f"{p['mean_p_found_24h']:.3f}", p["radar_periods"], p["silent_errors"],
                        p["false_alarms"], p["escalations"],
                        f"${cost[p['policy']]:.2f}" if cost.get(p["policy"]) else "$0"] for p in s["policies"]]))
    by = s["p_found_24h_by_scenario"]
    pols = list(next(iter(by.values())))
    L += ["", "## Chance found by 24 h, per scenario",
          rd.table(["Scenario", *map(name, pols)], [[sid, *[f"{v[p]:.3f}" for p in pols]] for sid, v in by.items()])]

    diff = [c for c in sorted(agent) if steps(agent[c]) != steps(base.get(c, {}))]
    L += ["", f"## Agent vs rule table, delivery by delivery",
          f"Same decision on {len(agent) - len(diff)} of {len(agent)} deliveries. Where they differ:", ""]
    rows = []
    for c in diff:
        r = per[(per.case == c) & (per.policy.isin(["scripted", a_pol]))].set_index("policy")
        info = mp["cases"][c]
        rows.append([c, info["scenario"], info["period"], steps(base.get(c, {})), steps(agent[c]),
                     "yes" if r.loc["scripted", "silent_error"] else "no", "yes" if r.loc[a_pol, "silent_error"] else "no"])
    L.append(rd.table(["Delivery", "Scenario", "Period", "Rule table", "Agent", "Rule table silent error",
                       "Agent silent error"], rows) if rows else "none")

    gain = {sid: v[a_pol] - v["scripted"] for sid, v in by.items()}
    best = max(gain, key=gain.get)
    L += ["", f"## Best case for the agent: scenario {best} (+{gain[best]:.3f} chance found)", ""]
    sub = per[(per.scenario == best) & (per.policy.isin(["scripted", a_pol]))]
    L.append(rd.table(["Period", "Delivery", "Policy", "Choice", "Radar used", "Silent error", "Found this period",
                       "Found so far"],
                      [[r.period, r.case, name(r.policy), r.choice, r.radar_used, r.silent_error,
                        f"{r.p_found_this_period:.3f}", f"{r.p_found_cum:.3f}"] for r in sub.itertuples()]))
    for c in [c for c in diff if mp["cases"][c]["scenario"] == best]:
        L += ["", f"**{c}**, agent's reason: {agent[c].get('reason', 'not stated')}",
              f"**{c}**, rule table's reason: {base[c].get('reason', 'not stated')}"]
    if (FIGS / f"lab4_search_{best}.png").exists():
        L += ["", "Blue: probability map from the forecast; orange: the cells the plan searches; star: where the "
              "drifter really was. Each period the odds drop where the search found nothing.", "",
              fig(f"lab4_search_{best}.png", f"Search maps, scenario {best}"), "",
              "The same search hour by hour, as it would unfold: particles drift with the currents each side "
              "approved, a search every 6 h, and the odds fade where nothing was found:", "",
              fig(f"lab4_search_{best}_hourly.gif", f"Search, scenario {best}, hour by hour"), "",
              "Same forecast and effort, two ways to plan the search (here the square happened to cover the drifter "
              "slightly better; over the whole loop the highest-odds plan wins, 0.867 vs 0.810):", "",
              fig(f"lab4_planners_{best}.png", "Greedy vs IAMSAR plan")]

    shared = per[(per.policy == a_pol) & (per.silent_error | per.false_alarm)]
    L += ["", "## Where the agent still fails",
          rd.table(["Delivery", "Scenario", "Period", "Agent", "Rule table", "Problem"],
                   [[r.case, r.scenario, r.period, steps(agent[r.case]), steps(base.get(r.case, {})),
                     "silent error" if r.silent_error else "false alarm"] for r in shared.itertuples()]),
          "", "## Forecast and probability maps across 24 drifters", fig("lab4_wind.png", "Wind vs miss"), "",
          fig("lab4_spread.png", "Spread calibration"), "",
          "More Lab 4 results (blend recipes, IAMSAR vs greedy, wind): README.md and LOG.md. "
          "Run log: `demo_results/lab4_run_log.txt`."]
    (OUT / "lab4_demo.md").write_text("\n".join(L) + "\n", encoding="utf-8")


def main():
    if (REPO / "heldout").is_dir() and any((REPO / "heldout").iterdir()):
        sys.exit("heldout/ inside the repository is not empty; keys belong outside it (default ~/sar_heldout/).")
    shutil.rmtree(LOOP_OUT, ignore_errors=True)
    demo = rd.Demo(OUT / "lab4_run_log.txt")
    commit = subprocess.run(["git", "rev-parse", "--short", "HEAD"], cwd=REPO, capture_output=True, text=True).stdout.strip()
    runs = sorted(p.name for p in (REPO / "runs" / "results" / "agent").glob("loop_rep*") if p.is_dir())
    if not runs:
        sys.exit("no saved agent runs runs/results/agent/loop_rep*; see docs/pipeline.md L11")
    demo.say(f"run_lab4_demo at commit {commit}; agent runs {runs}")

    demo.say("\n=== 1. Decide: rule table rerun, agent replayed ===")
    base_res, base_work = rd.baseline_stage(demo, "loop", CASES, REPO / "runs" / "results" / "baseline_loop")
    for r in runs:
        rd.replay_agent(demo, "loop", r, CASES)
    if len(runs) > 1:
        same, n, d = rd.same_decisions(rd.decisions(REPO / "runs/results/agent" / runs[0]),
                                       rd.decisions(REPO / "runs/results/agent" / runs[1]))
        demo.check(f"agent repeat agreement {runs[0]} vs {runs[1]}", same == n, f"{same}/{n} identical")

    demo.say("\n=== 2-4. Forcing, forecast, search, update (src/sar_loop.py) ===")
    demo.run(REPO / "src" / "sar_loop.py", "--agent-runs", *runs, "--baseline", base_res, "--baseline-work", base_work,
             "--out", LOOP_OUT, label="loop")
    if COMMITTED.exists():
        key = lambda f: {p["policy"]: round(p["mean_p_found_24h"], 4) for p in json.loads(f.read_text())["policies"]}
        new, old = key(LOOP_OUT / "summary.json"), key(COMMITTED)
        demo.check(f"loop reproduces {COMMITTED.relative_to(REPO)}", new == old,
                   ", ".join(f"{p} {new.get(p)}" for p in old))

    best = max(json.loads((LOOP_OUT / "summary.json").read_text())["p_found_24h_by_scenario"].items(),
               key=lambda kv: kv[1][f"agent_{runs[0]}"] - kv[1]["scripted"])[0]
    shutil.rmtree(FIGS, ignore_errors=True)
    demo.run(REPO / "src" / "lab4_viz.py", "--out", FIGS, "--scenario", best, "--policies", "scripted",
             f"agent_{runs[0]}", "--baseline", base_res, "--baseline-work", base_work, label="figures")
    report(demo, commit, runs, base_res)
    failed = [c for c in demo.checks if not c[1]]
    demo.say(f"\nwrote demo_results/lab4_demo.md; checks {len(demo.checks) - len(failed)}/{len(demo.checks)} pass")
    return 1 if failed else 0


if __name__ == "__main__":
    sys.exit(main())
