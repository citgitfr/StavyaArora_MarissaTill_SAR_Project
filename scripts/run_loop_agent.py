"""Run the loop agent (loop-judge skill) on the v2 loop deliveries, period by period, in an isolated workspace.

Final project, core 1. For each scenario in <cases-dir>/mapping.json and each period k in order:
  1. write runs/cases/<scenario>_p<k>/state.json in the workspace: the agent's OWN earlier choices in this scenario
     and the radar file it used in each (src/loop_rules_v2.state, paths relative to the workspace)
  2. run `claude -p` inside the workspace (frozen settings, dontAsk, memory locked; as scripts/run_agent_batch.py)
  3. read its decision and find the radar it approved (the delivered file or its last repaired file), for step 1 of
     the next period
Decisions and repaired files come back to runs/results/agent/<run_id>/<scenario>_p<k>.json and
runs/work/agent/<run_id>/<scenario>_p<k>/. Transcripts: eval/transcripts/<run_id>/; batch log: eval/batches/<run_id>.json.
The loop itself (forecasts, searches, scores) runs afterwards without Claude: src/sar_loop_v2.py --decisions.

  python scripts/run_loop_agent.py --run-id loopv2_rep1
  python scripts/run_loop_agent.py --run-id dry_x --dry-run      # build the workspace, print the first prompt
"""
import argparse
import importlib.util
import json
import shutil
import subprocess
import sys
import time
from datetime import datetime, timezone
from pathlib import Path

REPO = Path(__file__).resolve().parents[1]


def _load(name, rel):
    spec = importlib.util.spec_from_file_location(name, REPO / rel)
    mod = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(mod)
    return mod


rab = _load("run_agent_batch", "scripts/run_agent_batch.py")
lr = _load("loop_rules_v2", "src/loop_rules_v2.py")
sc = lr.sc

PROMPT = ("Evaluation run, search loop. Use the loop-judge skill to decide runs/cases/{case} (its state is "
          "runs/cases/{case}/state.json). Write any repaired file under runs/work/agent/{case}/ and the decision to "
          "runs/results/agent/{case}.json. The output folders already exist. Do not edit memory. Do not commit.")
TOOL_CMDS = (rab.TOOL_CMD, rab.TOOL_CMD_V2, "python .claude/skills/loop-judge/loop_tools.py")


def critical(denial):
    """As run_agent_batch.critical, with the loop tool counted as a tool the agent needs."""
    if denial.get("tool_name") == "Bash":
        cmd = str((denial.get("tool_input") or {}).get("command", ""))
        for op in ("&&", "||", ";", "|"):
            cmd = cmd.replace(op, "\n")
        parts = [p.strip() for p in cmd.splitlines() if p.strip()]
        return bool(parts) and all(p.startswith(TOOL_CMDS) for p in parts)
    return rab.critical(denial)


def main(argv=None):
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--run-id", required=True)
    ap.add_argument("--cases-dir", default="runs/cases_loop_v2")
    ap.add_argument("--scenarios", nargs="*", help="scenario ids (default: all)")
    ap.add_argument("--dest", default=str(rab.DEFAULT_DEST))
    ap.add_argument("--dry-run", action="store_true")
    a = ap.parse_args(argv)

    results = REPO / "runs" / "results" / "agent" / a.run_id
    work = REPO / "runs" / "work" / "agent" / a.run_id
    transcripts = REPO / "eval" / "transcripts" / a.run_id
    batch_log = REPO / "eval" / "batches" / f"{a.run_id}.json"
    for p in (results, work, transcripts, batch_log):
        if p.exists():
            sys.exit(f"{p} already exists; not overwriting. Pick another --run-id.")
    claude = shutil.which("claude")
    if not a.dry_run:
        if claude is None:
            sys.exit("claude is not on PATH.")
        if not rab.venv_python_active():
            sys.exit("`python` is not the repository's .venv; activate it first (source .venv/bin/activate).")
    cases_dir = REPO / a.cases_dir
    mp = json.loads((cases_dir / "mapping.json").read_text(encoding="utf-8"))
    by_scen = lr.by_scenario(mp)
    sids = a.scenarios or sorted(by_scen)

    ws = rab.mew.main(["--run-id", a.run_id, "--dest", a.dest, "--cases-dir", a.cases_dir, "--loop"]
                      + (["--allow-dirty"] if a.dry_run else []))
    (ws / "runs" / "results" / "agent").mkdir(parents=True, exist_ok=True)
    for cases in by_scen.values():
        for case in cases.values():
            (ws / "runs" / "work" / "agent" / case).mkdir(parents=True, exist_ok=True)
    if a.dry_run:
        first = by_scen[sids[0]][1]
        print("\n[dry run] first call: claude -p " + json.dumps(PROMPT.format(case=first)) + " " + " ".join(rab.FLAGS))
        return

    for p in (results, work, transcripts, batch_log.parent):
        p.mkdir(parents=True, exist_ok=True)
    log = {"run_id": a.run_id, "workspace": str(ws), "started_utc": datetime.now(timezone.utc).isoformat(),
           "prompt_template": PROMPT, "flags": rab.FLAGS, "cases": {}, "stopped_early": None}
    total = 0.0

    def save_log():
        batch_log.write_text(json.dumps(log, indent=2) + "\n", encoding="utf-8")

    for sid in sids:
        earlier = []
        for k in sorted(by_scen[sid]):
            case = by_scen[sid][k]
            st = lr.state(sid, k, mp["scenarios"][sid], earlier)
            (ws / "runs" / "cases" / case / "state.json").write_text(json.dumps(st, indent=2) + "\n", encoding="utf-8")
            tpath = transcripts / f"{case}.jsonl"
            t0 = time.time()
            print(f"{case} ...", end=" ", flush=True)
            with open(tpath, "w", encoding="utf-8") as f:
                try:
                    p = subprocess.run([claude, "-p", PROMPT.format(case=case), *rab.FLAGS], cwd=ws, stdout=f,
                                       stderr=subprocess.PIPE, text=True, timeout=rab.TIMEOUT_S)
                    code, err = p.returncode, p.stderr.strip()[-500:]
                except subprocess.TimeoutExpired:
                    code, err = None, f"timed out after {rab.TIMEOUT_S} s"
            res = rab.last_result(tpath)
            denials = res.get("permission_denials") or []
            crit = [d for d in denials if critical(d)]
            dec_src = ws / "runs" / "results" / "agent" / f"{case}.json"
            shutil.copytree(ws / "runs" / "work" / "agent" / case, work / case, dirs_exist_ok=True)
            shutil.copy2(ws / "runs" / "cases" / case / "state.json", work / case / "state.json")
            cost = res.get("total_cost_usd") or 0.0
            total += cost
            dec = json.loads(dec_src.read_text(encoding="utf-8")) if dec_src.exists() else None
            if dec is not None:
                shutil.copy2(dec_src, results / f"{sid}_p{k}.json")
            log["cases"][case] = {"seconds": round(time.time() - t0, 1), "exit_code": code,
                                  "turns": res.get("num_turns"), "cost_usd": cost, "decision_written": dec is not None,
                                  "denials": [{"tool": d.get("tool_name"), "input": d.get("tool_input")} for d in denials],
                                  "critical_denials": len(crit), "stderr_tail": err or None}
            choice = dec.get("choice") if dec else "NO DECISION"
            print(f"{choice}{' reforecast' if dec and dec.get('reforecast') else ''}  "
                  f"({res.get('num_turns')} turns, ${cost:.2f}, {len(denials)} denial(s))")
            save_log()
            if crit or dec is None:
                log["stopped_early"] = (f"no decision in {case}" if dec is None else
                                        f"critical permission denial in {case}: " + json.dumps(crit)[:400])
                print("STOPPING: " + log["stopped_early"])
                save_log()
                sys.exit(1)
            radar = None
            if dec.get("choice") in sc.RADAR_CHOICES:
                r = sc.radar_used(dec, case, ws / "runs" / "work" / "agent", ws / "runs" / "cases")
                if r is None:
                    log["stopped_early"] = f"{case}: chose {dec['choice']} but its radar file was not found"
                    print("STOPPING: " + log["stopped_early"])
                    save_log()
                    sys.exit(1)
                radar = Path(r).resolve().relative_to(ws.resolve()).as_posix()
            earlier.append((dec, radar))

    log["finished_utc"] = datetime.now(timezone.utc).isoformat()
    log["total_cost_usd"] = round(total, 4)
    save_log()
    print(f"\n{len(log['cases'])} decisions in {results.relative_to(REPO)}; total ${total:.2f}")


if __name__ == "__main__":
    main()
