"""Combine several seeded loop runs (src/sar_loop_v2.py --seeds) into one summary over all their scenarios.
LLM-free; reads periods.csv only.

Policy names are mapped to shared names first (e.g. agent_loopv2_rep1 and agent_loopv3_rep1 -> agent_rep1), so each
policy covers every scenario. The same seeds must be in every run. Summary as in sar_loop_v2.seed_summary (mean over
scenarios and seeds, paired differences per seed), plus counts per policy over all periods.

  python src/loop_combine.py --runs runs/results/v2/loop_v2_seeds30 runs/results/v2/loop_v3_seeds30 \\
      --rename agent_loopv2_rep1=agent_rep1 agent_loopv2_rep2=agent_rep2 agent_loopv3_rep1=agent_rep1 \\
               agent_loopv3_rep2=agent_rep2 --out runs/results/v2/loop_all_seeds30
"""
import argparse
import importlib.util
import json
import sys
from pathlib import Path

import pandas as pd

REPO = Path(__file__).resolve().parents[1]
_spec = importlib.util.spec_from_file_location("sar_loop_v2", REPO / "src" / "sar_loop_v2.py")
sv = importlib.util.module_from_spec(_spec)
_spec.loader.exec_module(sv)


def combine(frames, rename):
    df = pd.concat(frames, ignore_index=True)
    df["policy"] = df["policy"].replace(rename)
    dup = df.duplicated(["scenario", "policy", "period", "seed"])
    if dup.any():
        raise ValueError(f"{int(dup.sum())} rows share scenario, policy, period and seed; scenario ids must differ")
    return df


def summarize(df, refs):
    seeds = sorted(df["seed"].unique())
    per_run = df.groupby("scenario")["seed"].nunique()
    if (per_run != len(seeds)).any():
        raise ValueError("every scenario needs the same seeds")
    policies = list(dict.fromkeys(df["policy"]))
    for p in policies:
        if df[df.policy == p]["scenario"].nunique() != df["scenario"].nunique():
            raise ValueError(f"policy {p} does not cover every scenario (check --rename)")
    last = df[df["period"] == df.groupby("scenario")["period"].transform("max")]
    s0 = df[df["seed"] == 0]
    counts = (s0.groupby("policy", sort=False)
                .agg(periods=("period", "size"), radar_periods=("radar_used", "sum"),
                     silent_errors=("silent_error", "sum"), false_alarms=("false_alarm", "sum"),
                     escalations=("escalated", "sum"), reforecasts=("reforecast", "sum"),
                     reforecasts_unclean=("reforecast_radar_clean",
                                          lambda x: int((x.astype(str) == "False").sum())))
                .reset_index())
    out = {"scenarios": sorted(df["scenario"].unique()), "seeds": len(seeds),
           "policies": json.loads(counts.to_json(orient="records"))}
    out.update(sv.seed_summary(last, policies, [r for r in refs if r in policies]))
    return out


def main(argv=None):
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--runs", nargs="+", required=True, help="folders with periods.csv from sar_loop_v2.py --seeds")
    ap.add_argument("--rename", nargs="*", default=[], help="old=new policy names")
    ap.add_argument("--refs", nargs="*", default=["perfect", "agent_rep1"])
    ap.add_argument("--out", required=True)
    a = ap.parse_args(argv)
    out = Path(a.out)
    if (out / "summary.json").exists():
        sys.exit(f"{out}/summary.json already exists; not overwriting")
    rename = dict(r.split("=", 1) for r in a.rename)
    df = combine([pd.read_csv(Path(r) / "periods.csv") for r in a.runs], rename)
    s = summarize(df, a.refs)
    s["runs"] = [str(r) for r in a.runs]
    out.mkdir(parents=True, exist_ok=True)
    (out / "summary.json").write_text(json.dumps(s, indent=2) + "\n", encoding="utf-8")
    df.to_csv(out / "periods.csv", index=False)
    print(pd.DataFrame(s["policies"]).to_string(index=False))
    print(f"\nOver {s['seeds']} seeds, {len(s['scenarios'])} scenarios")
    print(pd.DataFrame(s["over_seeds"]).round(4).to_string(index=False))
    print(pd.DataFrame(s["paired"]).round(4).to_string(index=False))
    print(f"\nwrote {out}/summary.json")


if __name__ == "__main__":
    sys.exit(main())
