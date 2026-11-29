"""Scripted loop policy v2 (final project, core 1): the v2 rule table per delivery, plus a re-forecast rule. No LLM.

For each scenario in mapping.json (src/make_loop_cases.py or src/make_loop_cases_v2.py), period by period:
  1. decide the delivery with src/baseline_v2.decide (frozen v1 rules + v2 escalation rules)
  2. write the state file the loop agent would see (earlier periods: choice, repair, radar used) to
     <work>/<case>/state.json
  3. if radar is approved now (fused or repair) and k > 1, run loop_tools history: re-forecast if any earlier period
     used no radar, or used radar that differs from the radar approved now over that period's hours
The rule trusts the newest approved delivery; it never escalates for a change in the feed (owner decision,
docs/escalation.md criterion 4 is left to the agent). Decisions: <results>/<scenario>_p<k>.json, the baseline_v2
schema plus "reforecast" and "history".

  python src/loop_rules_v2.py --cases-dir runs/cases_loop_v2 --results runs/results/v2/loop_rules_v2 \\
      --work runs/work/v2/loop_rules_v2
"""
import argparse
import importlib.util
import json
import sys
from pathlib import Path

import pandas as pd

REPO = Path(__file__).resolve().parents[1]


def _load(name, rel):
    spec = importlib.util.spec_from_file_location(name, REPO / rel)
    mod = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(mod)
    return mod


b2 = _load("baseline_v2", "src/baseline_v2.py")
lt = _load("loop_tools", ".claude/skills/loop-judge/loop_tools.py")
sc = _load("score", "src/score.py")


def by_scenario(mapping):
    out = {}
    for case, info in mapping["cases"].items():
        out.setdefault(info["scenario"], {})[info["period"]] = case
    return out


def state(sid, k, scen, earlier):
    """The state file for period k. earlier: [(decision, radar path or None)] for periods 1..k-1."""
    t0, ph = pd.Timestamp(scen["t0"]), int(scen["period_h"])
    hist = []
    for j, (dec, radar) in enumerate(earlier, 1):
        hist.append({"period": j, "t_start": str(t0 + pd.Timedelta(hours=ph * (j - 1))),
                     "t_end": str(t0 + pd.Timedelta(hours=ph * j)), "choice": dec["choice"], "repair": dec["repair"],
                     "reforecast": bool(dec.get("reforecast")), "radar_file": None if radar is None else str(radar)})
    return {"scenario": sid, "period": k, "t0": str(t0), "period_h": ph,
            "t_start": str(t0 + pd.Timedelta(hours=ph * (k - 1))), "t_end": str(t0 + pd.Timedelta(hours=ph * k)),
            "history": hist}


def main(argv=None):
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--cases-dir", required=True)
    ap.add_argument("--results", required=True)
    ap.add_argument("--work", required=True)
    a = ap.parse_args(argv)
    cases_dir, results, work = Path(a.cases_dir), Path(a.results), Path(a.work)
    for d in (results, work):
        if d.exists() and any(d.iterdir()):
            sys.exit(f"{d} is not empty; not overwriting. Pass another folder.")
    mp = json.loads((cases_dir / "mapping.json").read_text(encoding="utf-8"))
    thr = b2.v1.ft.load_thresholds()
    b2.v1.ft.require(thr)
    results.mkdir(parents=True, exist_ok=True)
    for sid, cases in sorted(by_scenario(mp).items()):
        earlier = []
        for k in sorted(cases):
            case = cases[k]
            dec = b2.decide(cases_dir / case, work / case, thr)
            radar = sc.radar_used(dec, case, work, cases_dir) if dec["choice"] in sc.RADAR_CHOICES else None
            st = state(sid, k, mp["scenarios"][sid], earlier)
            (work / case).mkdir(parents=True, exist_ok=True)
            (work / case / "state.json").write_text(json.dumps(st, indent=2) + "\n", encoding="utf-8")
            dec["reforecast"], dec["history"] = False, None
            if radar is not None and k > 1:
                h = lt.history(work / case / "state.json", radar)
                dec["history"] = h["summary"]
                dec["reforecast"] = h["summary"]["periods_without_radar"] + h["summary"]["periods_differing"] > 0
            dec["case"] = case
            (results / f"{sid}_p{k}.json").write_text(json.dumps(dec, indent=2) + "\n", encoding="utf-8")
            earlier.append((dec, radar))
            crit = f" ({dec['criterion']})" if dec["criterion"] else ""
            print(f"{sid} p{k} {case}: {dec['choice']}{crit}{' reforecast' if dec['reforecast'] else ''}")


if __name__ == "__main__":
    main()
