"""Scripted baseline v2 (final project, core 4): the v1 rule table plus the v2 escalation rules. No LLM.

Per case folder (radar.nc + model.nc):
  1. check_model (forcing_tools_v2.py) fails or errors  -> "escalate", criterion "model_fails" (no repair tried)
  2. otherwise the frozen v1 rule table (src/baseline.decide, unchanged) decides
  3. its "repair" choice is turned into "escalate", criterion "shift_plus_repair", when the repairs include
     shift_time together with any other repair (the shift can be off by about 1 h; scripts/clean_lag_windows.py)
  4. a v1 "escalate" (a tool error) gets criterion "tool_error"
A single shift_time repair is kept. Decisions use the agent's JSON schema plus "criterion" (null unless escalate).
Rules come from docs/escalation.md criteria 1-3 and .claude/skills/forcing-tools-v2/SKILL.md, frozen before any
v2 case was generated. Never reads heldout/.

  python src/baseline_v2.py --cases-dir runs/cases_v2 --results runs/results/baseline_v2 --work runs/work/baseline_v2
"""
import argparse
import importlib.util
import json
import subprocess
import sys
from pathlib import Path

REPO = Path(__file__).resolve().parents[1]
TOOL_V2 = REPO / ".claude" / "skills" / "forcing-tools-v2" / "forcing_tools_v2.py"
_spec = importlib.util.spec_from_file_location("baseline", REPO / "src" / "baseline.py")
v1 = importlib.util.module_from_spec(_spec)
_spec.loader.exec_module(v1)


def check_model(model):
    """check_model JSON from the v2 tool, run as the agent runs it; None result means a tool error."""
    p = subprocess.run([sys.executable, str(TOOL_V2), "check_model", "--model", str(model)],
                       cwd=REPO, capture_output=True, text=True)
    try:
        return json.loads(p.stdout)
    except json.JSONDecodeError:
        return {"error": f"no JSON output (exit {p.returncode}): {p.stderr.strip()[-300:]}"}


def actions(rep):
    if rep is None:
        return []
    return [r["action"] for r in (rep if isinstance(rep, list) else [rep])]


def decide(case_dir, work_dir, thr):
    case_dir = Path(case_dir)
    cm = check_model(case_dir / "model.nc")
    if "error" in cm or cm.get("result") != "pass":
        ev = ([f"check_model.error = {cm['error']}"] if "error" in cm else
              [f"check_model.result = {cm['result']}"] +
              [f"check_model.tests.{n}.{k} = {v}" for n, t in cm["tests"].items() if not t["pass"]
               for k, v in t.items() if k != "pass"])
        return {"case_id": case_dir.name, "choice": "escalate", "repair": None, "criterion": "model_fails",
                "evidence": ev, "reason": "The model fails its own checks, so no automatic choice is safe."}
    dec = v1.decide(case_dir, Path(work_dir), thr)
    dec["evidence"] = ["check_model.result = pass"] + dec["evidence"]
    acts = actions(dec["repair"])
    if dec["choice"] == "repair" and "shift_time" in acts and len(acts) > 1:
        dec.update(choice="escalate", criterion="shift_plus_repair",
                   reason="check passes after a time shift combined with another repair; the shift may be off by "
                          "about 1 h, which check cannot see, so a person should confirm.")
    else:
        dec["criterion"] = "tool_error" if dec["choice"] == "escalate" else None
    return {k: dec[k] for k in ("case_id", "choice", "repair", "criterion", "evidence", "reason")}


def main(argv=None):
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--cases", nargs="*", help="case ids (default: every case* in --cases-dir)")
    ap.add_argument("--cases-dir", required=True)
    ap.add_argument("--results", required=True)
    ap.add_argument("--work", required=True)
    a = ap.parse_args(argv)
    cases_dir, results, work = Path(a.cases_dir), Path(a.results), Path(a.work)
    ids = a.cases or sorted(p.name for p in cases_dir.glob("case*") if p.is_dir())
    if not ids:
        sys.exit(f"no cases in {cases_dir}")
    for d in (results, work):
        if d.exists() and any(d.iterdir()):
            sys.exit(f"{d} is not empty; not overwriting. Pass another folder.")
    thr = v1.ft.load_thresholds()
    v1.ft.require(thr)
    results.mkdir(parents=True, exist_ok=True)
    for cid in ids:
        dec = decide(cases_dir / cid, work / cid, thr)
        (results / f"{cid}.json").write_text(json.dumps(dec, indent=2) + "\n", encoding="utf-8")
        rep = "" if dec["repair"] is None else " " + json.dumps(dec["repair"])
        crit = f" ({dec['criterion']})" if dec["criterion"] else ""
        print(f"{cid}: {dec['choice']}{crit}{rep}")


if __name__ == "__main__":
    main()
