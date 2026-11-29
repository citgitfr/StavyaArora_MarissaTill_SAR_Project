"""Where does the cleaning agent beat the rule table, how consistent is it, and which escalations were needed? LLM-free.

Reads only outputs already scored elsewhere (nothing is re-decided):
  runs/results/scores_oct/cases.csv, runs/results/scores_cmp/cases.csv   Lab 3 decisions vs the answer key
  runs/results/<loop>/periods.csv                                         Lab 4 loop decisions vs the clean radar
  runs/results/agent/<run>/caseNN.json, eval/batches/<run>.json           agent decisions and cost per repeat
Fault names for the loop come from the plan in src/make_loop_cases.py (no answer key exists for the loop).

Escalation classes (per decision):
  needed_escalated     the only acceptable choice was escalate, and the policy escalated
  needed_missed        the only acceptable choice was escalate, and the policy did not
  unneeded_escalated   the policy escalated although an automatic choice was acceptable
  silent_error         radar that should not have been used was used (a fault let through)
  false_alarm          clean radar rejected (radar lost, no safety risk)

  python src/agent_value.py --loop runs/results/loop_rep12
Outputs (never overwritten): runs/results/agent_value/{decisions.csv, by_fault.csv, consistency.csv, summary.json}
"""
import argparse
import importlib.util
import json
import sys
from pathlib import Path

import pandas as pd

REPO = Path(__file__).resolve().parents[1]
RES = REPO / "runs" / "results"
COLS = ["set", "case", "fault_type", "policy", "choice", "repair", "acceptable", "silent_error", "radar_recovered",
        "needs_escalation", "false_alarm"]


def loop_faults():
    spec = importlib.util.spec_from_file_location("mlc", REPO / "src" / "make_loop_cases.py")
    mlc = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(mlc)
    return {(s, k): (f or "clean") for s, k, _, f, _ in mlc.deliveries()}


def lab3(name, path):
    c = pd.read_csv(path)
    keep = {"baseline": "rule_table"}
    keep.update({p: "agent_" + p.split("agent_")[1] for p in c.policy.unique() if p.startswith("agent_")})
    # a case where escalate is the only acceptable choice: the oracle escalated
    esc_only = set(c[(c.policy == "oracle") & (c.choice == "escalate")].case)
    c = c[c.policy.isin(keep)].assign(policy=lambda d: d.policy.map(keep), set=name)
    c["needs_escalation"] = c.case.isin(esc_only)
    c["false_alarm"] = (c.fault_type == "clean") & (c.choice == "model_only")
    return c[COLS]


def loop(path):
    p = pd.read_csv(path)
    faults = loop_faults()
    p = p[p.policy.isin(["scripted"]) | p.policy.str.startswith("agent_")].copy()
    p["policy"] = p.policy.replace({"scripted": "rule_table"})
    p["fault_type"] = [faults[(s, k)] for s, k in zip(p.scenario, p.period)]
    p["set"] = "loop"
    p["repair"] = ""
    p["acceptable"] = ~(p.silent_error | p.false_alarm)
    p["needs_escalation"] = False
    p["radar_recovered"] = p.radar_used & ~p.silent_error
    return p[COLS]


def esc_class(r):
    if r.needs_escalation:
        return "needed_escalated" if r.choice == "escalate" else "needed_missed"
    if r.choice == "escalate":
        return "unneeded_escalated"
    if r.silent_error:
        return "silent_error"
    if r.false_alarm:
        return "false_alarm"
    return "ok"


def agent_actions(run):
    out = {}
    for f in sorted((RES / "agent" / run).glob("case*.json")):
        d = json.loads(f.read_text(encoding="utf-8"))
        rep = d.get("repair")
        acts = rep if isinstance(rep, list) else ([rep] if rep else [])
        out[f.stem] = (d["choice"], tuple(a.get("action") for a in acts if isinstance(a, dict)))
    return out


def consistency(pairs):
    rows = []
    for a, b in pairs:
        x, y = agent_actions(a), agent_actions(b)
        common = sorted(set(x) & set(y))
        same_choice = sum(x[c][0] == y[c][0] for c in common)
        same_action = sum(x[c] == y[c] for c in common)
        cost = [json.loads((REPO / "eval" / "batches" / f"{r}.json").read_text()).get("total_cost_usd")
                if (REPO / "eval" / "batches" / f"{r}.json").exists() else None for r in (a, b)]
        rows.append({"run_a": a, "run_b": b, "cases": len(common), "same_choice": same_choice,
                     "same_choice_and_actions": same_action, "cost_a_usd": cost[0], "cost_b_usd": cost[1]})
    return pd.DataFrame(rows)


def main(argv=None):
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--loop", default=str(RES / "loop"), help="folder with the loop's periods.csv")
    ap.add_argument("--pairs", nargs="*", default=["rep1:rep2", "cmp_rep1:cmp_rep2", "loop_rep1:loop_rep2"],
                    help="agent repeats to compare, a:b")
    ap.add_argument("--out", default=str(RES / "agent_value"))
    a = ap.parse_args(argv)
    out = Path(a.out)
    if (out / "summary.json").exists():
        sys.exit(f"{out}/summary.json already exists; not overwriting")
    d = pd.concat([lab3("single_fault", RES / "scores_oct" / "cases.csv"),
                   lab3("harder", RES / "scores_cmp" / "cases.csv"),
                   loop(Path(a.loop) / "periods.csv")], ignore_index=True)
    d["escalation_class"] = d.apply(esc_class, axis=1)
    pairs = [p.split(":") for p in a.pairs if all((RES / "agent" / r).is_dir() for r in p.split(":"))]
    cons = consistency(pairs)

    by_fault = (d.groupby(["set", "fault_type", "policy"])
                  .agg(decisions=("case", "size"), acceptable=("acceptable", "sum"),
                       radar_recovered=("radar_recovered", "sum"), silent_errors=("silent_error", "sum"), false_alarms=("false_alarm", "sum"),
                       choices=("choice", lambda s: ", ".join(f"{k} {v}" for k, v in s.value_counts().items())))
                  .reset_index())
    # where the agent's decision differs from the rule table on the same delivery
    rt = d[d.policy == "rule_table"].set_index(["set", "case"])
    diff = []
    for _, r in d[d.policy.str.startswith("agent_")].iterrows():
        b = rt.loc[(r.set, r.case)]
        if r.choice != b.choice or r.acceptable != b.acceptable or r.radar_recovered != b.radar_recovered:
            diff.append({"set": r.set, "case": r.case, "fault_type": r.fault_type, "agent_run": r.policy,
                         "agent": r.choice, "agent_ok": bool(r.acceptable),
                         "rule_table": b.choice, "rule_table_ok": bool(b.acceptable)})
    summ = {
        "policies": (d.groupby(["set", "policy"])
                      .agg(decisions=("case", "size"), acceptable=("acceptable", "sum"),
                           radar_recovered=("radar_recovered", "sum"), silent_errors=("silent_error", "sum"), false_alarms=("false_alarm", "sum"))
                      .reset_index().to_dict("records")),
        "escalation": (d.groupby(["policy", "escalation_class"]).size().rename("n").reset_index()
                         .to_dict("records")),
        "agent_vs_rule_table_differences": diff,
        "consistency": cons.to_dict("records"),
    }
    out.mkdir(parents=True, exist_ok=True)
    d.to_csv(out / "decisions.csv", index=False)
    by_fault.to_csv(out / "by_fault.csv", index=False)
    cons.to_csv(out / "consistency.csv", index=False)
    (out / "summary.json").write_text(json.dumps(summ, indent=2, default=int), encoding="utf-8")
    print(by_fault.to_string(index=False))
    print(pd.DataFrame(diff).to_string(index=False))
    print(cons.to_string(index=False))


if __name__ == "__main__":
    main()
