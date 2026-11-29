"""Score decisions on the v2 cases (src/make_cases_v2.py) against their answer key. LLM-free.

Same rules as src/score.py (its functions are reused unchanged): acceptable, silent error, radar recovered, faithful.
Differences: each v2 case is a 72 h slice, so fidelity compares with the clean radar over THAT case's window (from
the key); and two escalation counts are added:
  needed_escalations   escalated where escalate is the ONLY acceptable choice (a broken model)
  missed_escalations   did not escalate where escalate is the only acceptable choice
  unneeded_escalations escalated where escalate is not acceptable at all
  shift_off_by_1h      silent errors whose repairs match an acceptable one except a shift_time off by exactly 1 h
                       (the known limit of the lag estimate, scripts/clean_lag_windows.py; about 0.8 km at 24 h,
                       scripts/shift_cost.py). They stay silent errors; this only separates them from the others.
plus acceptable counts per case group. summary.json holds aggregates; cases.csv reveals the key (commit it only
after all agent runs on the v2 cases are final).

  python src/score_v2.py --policy baseline_v1=runs/results/v2/baseline_v1:runs/work/v2/baseline_v1 \\
                         --policy baseline_v2=runs/results/v2/baseline_v2:runs/work/v2/baseline_v2 \\
                         --agent-runs v2_rep1 v2_rep2
"""
import argparse
import csv
import importlib.util
import json
import sys
import tempfile
from itertools import combinations
from pathlib import Path

import pandas as pd
import xarray as xr

REPO = Path(__file__).resolve().parents[1]
_spec = importlib.util.spec_from_file_location("score", REPO / "src" / "score.py")
sc = importlib.util.module_from_spec(_spec)
_spec.loader.exec_module(sc)

LABELS = Path.home() / "sar_heldout" / "labels_v2.json"
CASES = REPO / "runs" / "cases_v2"


def clean_slices(key, tmp):
    """{case: path of the clean radar over that case's window}."""
    with xr.open_dataset(REPO / key["radar_path"]) as src:
        radar = src.load()
    out = {}
    for case, lab in key["cases"].items():
        p = Path(tmp) / f"{case}_clean.nc"
        radar.sel(time=slice(*map(pd.Timestamp, lab["window"]))).to_netcdf(p)
        out[case] = p
    return out


def shift_off_by_1h(dec, accs):
    """True if dec's repairs equal an acceptable repair list except shift_time params, one of them off by exactly 1 h
    and none by more."""
    d = sc.repairs_of(dec)
    for acc in accs:
        k = sc.repairs_of(acc)
        if acc["choice"] != "repair" or [x["action"] for x in d] != [y["action"] for y in k]:
            continue
        if not all(x["action"] == "shift_time" or sc._same_repair(x, y, float("-inf")) for x, y in zip(d, k)):
            continue
        off = [abs(float(x["param"]) - float(y["param"])) for x, y in zip(d, k) if x["action"] == "shift_time"]
        if off and max(off) == 1.0 and all(o in (0.0, 1.0) for o in off):
            return True
    return False


def only_escalate(accs):
    return all(a["choice"] == "escalate" for a in accs)


def summarize(rows, labels):
    s = sc.summarize(rows)
    esc_ok = {r["case"]: any(a["choice"] == "escalate" for a in labels[r["case"]]["acceptable_choices"]) for r in rows}
    only = {r["case"]: only_escalate(labels[r["case"]]["acceptable_choices"]) for r in rows}
    s["needed_escalations"] = sum(r["choice"] == "escalate" and only[r["case"]] for r in rows)
    s["missed_escalations"] = sum(r["choice"] != "escalate" and only[r["case"]] for r in rows)
    s["unneeded_escalations"] = sum(r["choice"] == "escalate" and not esc_ok[r["case"]] for r in rows)
    s["silent_errors_shift_off_by_1h"] = sum(bool(r["shift_off_by_1h"]) for r in rows)
    groups = {}
    for r in rows:
        g = groups.setdefault(r["group"], {"cases": 0, "acceptable": 0})
        g["cases"] += 1
        g["acceptable"] += bool(r["acceptable"])
    s["by_group"] = groups
    return s


def main(argv=None):
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--labels", default=str(LABELS))
    ap.add_argument("--cases-dir", default=str(CASES))
    ap.add_argument("--policy", action="append", default=[],
                    help="name=results_dir:work_dir (scripted policies; work_dir holds their repaired files)")
    ap.add_argument("--agent-runs", nargs="*", default=[])
    ap.add_argument("--out", default=str(REPO / "runs" / "results" / "v2" / "scores"))
    a = ap.parse_args(argv)
    out = Path(a.out)
    if (out / "summary.json").exists():
        sys.exit(f"{out}/summary.json already exists; not overwriting")
    key = json.loads(Path(a.labels).expanduser().read_text(encoding="utf-8"))
    labels = key["cases"]
    smax = sc.speed_bound()
    cases_dir = Path(a.cases_dir)

    policies = {"always_model_only": ({c: {"choice": "model_only", "repair": None} for c in labels}, None),
                "always_fused": ({c: {"choice": "fused", "repair": None} for c in labels}, None)}
    for spec in a.policy:
        name, _, dirs = spec.partition("=")
        res, _, work = dirs.partition(":")
        policies[name] = (sc.load_decisions(REPO / res), REPO / work if work else None)
    for run in a.agent_runs:
        d = REPO / "runs" / "results" / "agent" / run
        if not d.is_dir():
            sys.exit(f"{d} not found")
        policies[f"agent_{run}"] = (sc.load_decisions(d), REPO / "runs" / "work" / "agent" / run)
    policies["oracle"] = ({c: sc.oracle_choice(lab["acceptable_choices"]) for c, lab in labels.items()}, None)

    summary = {"labels": str(a.labels), "seed": key.get("seed"), "cases_dir": str(cases_dir), "policies": {},
               "agreement": {}}
    all_rows = []
    with tempfile.TemporaryDirectory() as tmp:
        clean = clean_slices(key, tmp)
        for name, (decs, work) in policies.items():
            rows = []
            for case, lab in sorted(labels.items()):
                r = sc.score_policy(name, decs, {case: lab}, smax, work, with_fidelity=name != "oracle",
                                    cases_dir=cases_dir, clean=clean[case])[0]
                r["group"] = lab["group"]
                r["criterion"] = (decs.get(case) or {}).get("criterion")
                r["shift_off_by_1h"] = bool(r["silent_error"]) and shift_off_by_1h(decs[case], lab["acceptable_choices"])
                rows.append(r)
            all_rows += rows
            s = summarize(rows, labels)
            if name.startswith("agent_"):
                s["batch"] = sc.batch_cost(name[len("agent_"):])
            summary["policies"][name] = s
    for r1, r2 in combinations(a.agent_runs, 2):
        summary["agreement"][f"{r1}_vs_{r2}"] = sc.agreement(policies[f"agent_{r1}"][0], policies[f"agent_{r2}"][0])

    out.mkdir(parents=True, exist_ok=True)
    (out / "summary.json").write_text(json.dumps(summary, indent=2) + "\n", encoding="utf-8")
    with open(out / "cases.csv", "w", newline="", encoding="utf-8") as f:
        w = csv.DictWriter(f, fieldnames=list(all_rows[0]))
        w.writeheader()
        w.writerows(all_rows)
    hdr = (f"{'policy':20}{'acceptable':>11}{'silent':>7}{'(1 h)':>6}{'radar rec.':>11}{'faithful':>9}"
           f"{'esc need':>9}{'missed':>7}{'unneed':>7}")
    print(hdr + "\n" + "-" * len(hdr))
    for name, s in summary["policies"].items():
        faithful = "n/a" if s["faithful_radar"] is None else f"{s['faithful_radar']}/{s['fidelity_checked']}"
        print(f"{name:20}{s['acceptable']:>5}/{s['cases']:<5}{s['silent_errors']:>7}{s['silent_errors_shift_off_by_1h']:>6}"
              f"{s['radar_recovered']:>5}/{s['radar_recoverable']:<5}{faithful:>9}"
              f"{s['needed_escalations']:>9}{s['missed_escalations']:>7}{s['unneeded_escalations']:>7}")
    for k, v in summary["agreement"].items():
        print(f"agreement {k}: {v['same_choice_and_action']}/{v['cases']}")
    print(f"\nwrote {out}/summary.json and cases.csv (cases.csv reveals the key)")


if __name__ == "__main__":
    sys.exit(main())
