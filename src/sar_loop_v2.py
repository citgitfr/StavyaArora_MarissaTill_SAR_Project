"""The multi-period SAR loop with re-forecasting (final project, core 1). LLM-free: it replays saved decisions.

Same loop as src/sar_loop.py (whose functions it reuses unchanged; that file stays as it is): each scenario starts with
500 particles at the drifter's real position; each 6 h period: forcing from the radar the policy approved for that
period's delivery (hard_switch blend, else the model), OceanDrift K = 1600, greedy plan with 3 assets, POD at the
drifter's TRUE position, Bayes update. New: a decision may set "reforecast": true. Then, before period k is forecast,
periods 1..k-1 are run again from the start with period k's forcing (each delivery holds the latest 72 h of radar, so
it covers every earlier period), and the searches already flown (their plans are fixed) are applied again as Bayes
updates. Earlier plans and their scores do not change; only the particle cloud, and so the later plans, do.

Policies:
  old ones, as in sar_loop.py (no_qc, model_only, scripted, agent_<run>, perfect), never re-forecast. On the Lab 4
  deliveries (runs/cases_loop) this reproduces runs/results/loop_rep12 exactly (144/144 rows, 2026-11-28).
  --decisions name=results_dir:work_dir   per-period decisions <scenario>_p<k>.json (src/loop_rules_v2.py, the
  loop agent): {"choice", "repair", "reforecast", ...}; the delivery is the case folder mapping.json names for
  that scenario and period, and its repaired radar is found in work_dir/<case>/ as in src/score.py.

--spread constant / disagreement replaces K = 1600 by K = 10 plus the linear spread fitted in src/spread_v2.py
(per particle a constant random velocity; for disagreement, sigma grows with the radar - model gap each period).

Extra columns: reforecast, reforecast_radar_clean (the radar used for the re-run equals the clean radar over periods
1..k-1; None if the re-run used the model), seed.

--seeds N (default 1) runs every scenario and policy N times with seeds 0..N-1: the seed sets the release jitter and
OpenDrift's random spread (seed 0 is the single run every earlier result used). One run's P(found) jumps when the true
position sits at the edge of the searched area, so the summary also gives, per policy, the mean over seeds and the
paired difference from each reference policy (--refs): per seed, the mean over scenarios of (policy - reference),
then the mean and standard error over seeds. The standard error covers forecast noise only; with 6 scenarios, which
scenarios were chosen is a larger, unmeasured uncertainty.

--clean / --model / --drifters / --drifter-id / --track FROM TO run the loop on another period (default: the October
2021 fixtures). --clean is also the "perfect" policy's radar and the reference for silent errors.

  python src/sar_loop_v2.py --cases-dir runs/cases_loop --agent-runs loop_rep1 loop_rep2 \\
      --baseline-work runs/work/_replay_baseline_loop --out runs/results/loop_v2_repro
"""
import argparse
import importlib.util
import json
import sys
import warnings
from pathlib import Path

import numpy as np
import pandas as pd
import xarray as xr

REPO = Path(__file__).resolve().parents[1]
_spec = importlib.util.spec_from_file_location("sar_loop", REPO / "src" / "sar_loop.py")
sl = importlib.util.module_from_spec(_spec)
_spec.loader.exec_module(sl)
se, de, sc = sl.se, sl.de, sl.sc
_spec2 = importlib.util.spec_from_file_location("spread_v2", REPO / "src" / "spread_v2.py")
SPREAD = importlib.util.module_from_spec(_spec2)
_spec2.loader.exec_module(SPREAD)
SPREAD_K = SPREAD.K_TRACK                     # with a linear spread the diffusion is only K = 10 m2/s


def old_policy(policy, cases, cases_dir, decisions):
    """decide(k) for a sar_loop.py policy: (radar or None, choice, reforecast=False)."""
    def decide(k):
        radar, choice = sl.policy_radar(policy, cases[k], cases_dir, decisions)
        return radar, choice, False
    return decide


def new_policy(results_dir, work_dir, sid, cases, cases_dir):
    """decide(k) from per-period decision files <sid>_p<k>.json; the delivery (and its repairs in work_dir) is the
    case folder named in mapping.json, cases[k]."""
    def decide(k):
        case = cases[k]
        p = Path(results_dir) / f"{sid}_p{k}.json"
        if not p.exists():
            return None, "missing", False
        dec = json.loads(p.read_text(encoding="utf-8"))
        ch, refc = dec.get("choice"), bool(dec.get("reforecast"))
        if ch in sc.RADAR_CHOICES:
            r = sc.radar_used(dec, case, work_dir, Path(cases_dir))
            return (Path(r) if r else None), (ch if r else "repair_file_missing"), refc
        return None, ch, refc
    return decide


def release(track, t0, seed=0):
    """The 500 starting particles (seed 0: the same as sar_loop.run_scenario)."""
    lons = np.full(sl.PARTICLES, track.loc[t0, "lon"])
    lats = np.full(sl.PARTICLES, track.loc[t0, "lat"])
    rng = np.random.default_rng(seed)
    lons = lons + rng.normal(0, 0.1, sl.PARTICLES) / (111.195 * np.cos(np.radians(lats[0]))) / 2
    lats = lats + rng.normal(0, 0.1, sl.PARTICLES) / 111.195 / 2
    return lons, lats


def run_from(readers, lons, lats, start, hours, seed=0, k=None):
    """sar_loop.run_from (OceanDrift, K = 1600 unless k) with OpenDrift's random spread seeded by `seed`."""
    return sl.fe.run([str(p) for p in readers], np.asarray(lons), np.asarray(lats), start, hours,
                     sl.K if k is None else k, 0.0, False, number=len(lons), radius=0, rng_seed=seed)


def advance(forcing, radar, sid, lons, lats, start, hours, seed, spread=None, z=None):
    """Move particles one period. spread None: OceanDrift K = 1600 (the default). Otherwise a dict from
    src/spread_v2.py, {"kind": "constant" | "disagreement", "fit": {...}}: K = 10 plus a linear spread, each particle
    moving with its own constant random velocity z * sigma (z: unit normals, (2, n), fixed per scenario run), sigma
    from spread_v2.sigma_of. For the disagreement spread with radar, g is the gap between this period's forecast
    centre and a model-only forecast's centre, scaled to 24 h."""
    readers = forcing.readers(radar, sid)
    if spread is None:
        return run_from(readers, lons, lats, start, hours, seed)
    plon, plat = run_from(readers, lons, lats, start, hours, seed, k=SPREAD_K)
    gap = None
    if spread["kind"] == "disagreement" and radar is not None:
        mlon, mlat = run_from(forcing.readers(None, sid), lons, lats, start, hours, seed, k=SPREAD_K)
        gap = float(de.haversine_km(plon[:, -1].mean(), plat[:, -1].mean(), mlon[:, -1].mean(),
                                    mlat[:, -1].mean())) * 24.0 / hours
    sigma = SPREAD.sigma_of(spread["fit"], spread["kind"], gap)
    t = np.arange(plon.shape[1]) * 3600.0
    return sl.fe.offset(plon, plat, z[0][:, None] * sigma * t, z[1][:, None] * sigma * t)


def run_scenario(sid, scen, policy, decide, case_of, cases_dir, forcing, track, clean, seed=0, spread=None,
                 planner="greedy", frames=None):
    """planner: greedy (default) or iamsar (src/search.py). frames: optional list; each period appends what the
    figures need (src/final_sim_viz.py): hourly particles, weights, the plan, the true position, the choice."""
    t0, ph = pd.Timestamp(scen["t0"]), int(scen["period_h"])
    lon0, lat0 = release(track, t0, seed)
    z = np.random.default_rng(1000 + seed).normal(size=(2, sl.PARTICLES)) if spread else None
    lons, lats = lon0, lat0
    w = np.ones(sl.PARTICLES) / sl.PARTICLES
    miss_all, rows, plans = 1.0, [], []
    for k in range(1, int(scen["periods"]) + 1):
        ta, tb = t0 + pd.Timedelta(hours=ph * (k - 1)), t0 + pd.Timedelta(hours=ph * k)
        radar, choice, refc = decide(k)
        refc_clean = None
        if refc and k > 1:                      # re-run periods 1..k-1 with this period's forcing, same searches
            lons, lats = lon0, lat0
            w = np.ones(sl.PARTICLES) / sl.PARTICLES
            for j in range(1, k):
                tj = t0 + pd.Timedelta(hours=ph * (j - 1))
                plon, plat = advance(forcing, radar, sid, lons, lats, tj, ph, seed, spread, z)
                lons, lats = plon[:, -1], plat[:, -1]
                w, _ = se.bayes_update(w, plans[j - 1], lons, lats)
            if radar is not None:
                refc_clean = sl.faithful(radar, clean, t0, ta)
        delivered_ok = sl.faithful(Path(cases_dir) / case_of(k) / "radar.nc", clean, ta, tb)
        used_ok = sl.faithful(radar, clean, ta, tb) if radar is not None else None
        w_start = w
        plon, plat = advance(forcing, radar, sid, lons, lats, ta, ph, seed, spread, z)
        lons, lats = plon[:, -1], plat[:, -1]
        truth = track.loc[tb]
        plan = se.plan(lons, lats, w, effort=se.effort_km2(assets=sl.ASSETS), planner=planner)
        plans.append(plan)
        pod_truth = float(se.pod_at(plan, truth["lon"], truth["lat"])[0])
        p_found_now = miss_all * pod_truth
        miss_all *= 1 - pod_truth
        g = plan["grid"]
        rows.append({"scenario": sid, "policy": policy, "period": k, "case": case_of(k), "t_end": str(tb),
                     "choice": choice, "radar_used": radar is not None, "delivered_clean": delivered_ok,
                     "silent_error": radar is not None and not used_ok,
                     "false_alarm": radar is None and delivered_ok and policy not in ("model_only",),
                     "escalated": choice == "escalate", "pod_truth": pod_truth, "p_found_this_period": p_found_now,
                     "p_found_cum": 1 - miss_all, "pos_pred": plan["pos_predicted"],
                     "datum_to_truth_km": float(de.haversine_km(g.lon0, g.lat0, truth["lon"], truth["lat"])),
                     "reforecast": bool(refc and k > 1), "reforecast_radar_clean": refc_clean, "seed": seed})
        if frames is not None:
            frames.append({"period": k, "t_end": tb, "lons": lons, "lats": lats, "weights": w, "plan": plan,
                           "hourly": (plon, plat), "w_start": w_start, "radar": radar,
                           "truth": (float(truth["lon"]), float(truth["lat"])), "choice": choice,
                           "reforecast": bool(refc and k > 1), "silent_error": rows[-1]["silent_error"],
                           "pod_truth": pod_truth, "p_found_cum": 1 - miss_all})
        w, _ = se.bayes_update(w, plan, lons, lats)
    return rows


def seed_summary(last, policies, refs):
    """From the last period's rows of every seed: per policy the mean P(found) by 24 h over scenarios and seeds, with
    its standard error over seeds; per scenario the mean and std over seeds; and paired differences from each ref."""
    t = last.pivot_table(index=["seed", "scenario"], columns="policy", values="p_found_cum")[policies]
    by_seed = t.groupby(level="seed").mean()                      # seed x policy: mean over scenarios
    n = len(by_seed)
    over = [{"policy": p, "mean_p_found_24h": float(by_seed[p].mean()),
             "se_over_seeds": float(by_seed[p].std(ddof=1) / np.sqrt(n))} for p in policies]
    paired = []
    for ref in refs:
        d = by_seed.sub(by_seed[ref], axis=0)
        win = t.sub(t[ref], axis=0)
        for p in policies:
            if p != ref:
                paired.append({"policy": p, "reference": ref, "mean_diff": float(d[p].mean()),
                               "se_over_seeds": float(d[p].std(ddof=1) / np.sqrt(n)),
                               "share_runs_better": float((win[p] > 1e-9).mean()),
                               "share_runs_worse": float((win[p] < -1e-9).mean())})
    sc_mean = t.groupby(level="scenario").mean()
    sc_std = t.groupby(level="scenario").std(ddof=1)
    return {"over_seeds": over, "paired": paired,
            "p_found_24h_by_scenario_mean_over_seeds": json.loads(sc_mean.round(4).to_json(orient="index")),
            "p_found_24h_by_scenario_std_over_seeds": json.loads(sc_std.round(4).to_json(orient="index"))}


def main(argv=None):
    import logging
    logging.getLogger("opendrift").setLevel(logging.ERROR)
    warnings.filterwarnings("ignore")
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--cases-dir", required=True)
    ap.add_argument("--baseline", help="scripted (src/baseline.py) decisions on Lab 4-style shuffled cases")
    ap.add_argument("--baseline-work")
    ap.add_argument("--agent-runs", nargs="*", default=[], help="Lab 4-style cleaning-agent runs (shuffled cases)")
    ap.add_argument("--decisions", action="append", default=[], help="name=results_dir:work_dir (per-period files)")
    ap.add_argument("--out", required=True)
    ap.add_argument("--work", default=str(REPO / "runs" / "work" / "loop"))
    ap.add_argument("--seeds", type=int, default=1, help="run with seeds 0..N-1 (default 1: seed 0 only)")
    ap.add_argument("--refs", nargs="*", default=["perfect"], help="reference policies for the paired differences")
    ap.add_argument("--scenarios", nargs="*", help="scenario ids (default: all)")
    ap.add_argument("--spread", choices=("random_walk", "constant", "disagreement"), default="random_walk",
                    help="random_walk: K = 1600 (default); constant / disagreement: src/spread_v2.py fit")
    ap.add_argument("--clean", default=str(sl.CLEAN), help="clean radar (default: the October 2021 fixture)")
    ap.add_argument("--model", default=str(sl.MODEL))
    ap.add_argument("--drifters", default=str(sl.fe.DEF_DRIFTERS))
    ap.add_argument("--drifter-id", type=int, default=de.DEF_ID)
    ap.add_argument("--track", nargs=2, default=["2021-10-18", "2021-10-28 23:00"], metavar=("FROM", "TO"))
    ap.add_argument("--spread-summary", default=str(REPO / "runs" / "results" / "spread_v2" / "summary.json"))
    a = ap.parse_args(argv)
    out = Path(a.out)
    if (out / "summary.json").exists():
        sys.exit(f"{out}/summary.json already exists; not overwriting")
    cases_dir = Path(a.cases_dir)
    mp = json.loads((cases_dir / "mapping.json").read_text(encoding="utf-8"))
    by_scen = {}
    for case, info in mp["cases"].items():
        by_scen.setdefault(info["scenario"], {})[info["period"]] = case
    old = {}
    if a.baseline:
        old["scripted"] = (a.baseline, a.baseline_work)
    for run in a.agent_runs:
        old[f"agent_{run}"] = (REPO / "runs" / "results" / "agent" / run, REPO / "runs" / "work" / "agent" / run)
    new = {}
    for spec in a.decisions:
        name, _, dirs = spec.partition("=")
        res, _, work = dirs.partition(":")
        new[name] = (REPO / res, REPO / work if work else None)
    policies = ["no_qc", "model_only", *old, *new, "perfect"]
    track = de.drifter_track(a.drifters, a.drifter_id, pd.Timestamp(a.track[0]), pd.Timestamp(a.track[1]))
    sl.CLEAN = Path(a.clean)                  # sar_loop.policy_radar reads it for "perfect" (the file stays unchanged)
    clean = xr.open_dataset(sl.CLEAN).load()
    forcing = sl.Forcing(a.work, model=a.model)
    spread = None
    if a.spread != "random_walk":
        spread = {"kind": a.spread, "fit": json.loads(Path(a.spread_summary).read_text(encoding="utf-8"))["fit"]}
    rows = []
    for seed in range(a.seeds):
        for sid in a.scenarios or sorted(by_scen):
            cases = by_scen[sid]
            for pol in policies:
                if pol in new:
                    decide = new_policy(*new[pol], sid, cases, cases_dir)
                else:
                    decide = old_policy(pol, cases, cases_dir, old)
                rows += run_scenario(sid, mp["scenarios"][sid], pol, decide, cases.__getitem__, cases_dir, forcing,
                                     track, clean, seed, spread)
            print(f"  seed {seed} {sid} done", flush=True)
    df = pd.DataFrame(rows)
    bad = df[df["choice"].isin(["repair_file_missing", "missing"])]
    if len(bad):
        sys.exit(f"{len(bad)} decisions or repaired files are missing ({sorted(set(bad['policy']))}); nothing written")
    out.mkdir(parents=True, exist_ok=True)
    df.to_csv(out / "periods.csv", index=False)
    last = df[df["period"] == df.groupby("scenario")["period"].transform("max")]
    s0 = df[df["seed"] == 0]
    last0 = last[last["seed"] == 0]
    summ = (s0.groupby("policy", sort=False)
              .agg(radar_periods=("radar_used", "sum"), silent_errors=("silent_error", "sum"),
                   false_alarms=("false_alarm", "sum"), escalations=("escalated", "sum"),
                   reforecasts=("reforecast", "sum"),
                   reforecasts_unclean=("reforecast_radar_clean", lambda x: int((x == False).sum())),  # noqa: E712
                   mean_datum_to_truth_km=("datum_to_truth_km", "mean"))
              .join(last0.groupby("policy", sort=False)["p_found_cum"].mean().rename("mean_p_found_24h"))
              .reset_index())
    per_scen = last0.pivot(index="scenario", columns="policy", values="p_found_cum")[policies]
    summary = {"cases_dir": str(cases_dir), "clean": str(a.clean), "model": str(a.model),
               "drifter": a.drifter_id, "K": sl.K if spread is None else SPREAD_K,
               "spread": a.spread if spread is None else spread, "planner": "greedy", "assets_per_period": sl.ASSETS,
               "particles": sl.PARTICLES, "seeds": a.seeds,
               "policies": json.loads(summ.round(4).to_json(orient="records")),
               "p_found_24h_by_scenario": json.loads(per_scen.round(4).to_json(orient="index"))}
    if a.seeds > 1:
        summary.update(seed_summary(last, policies, [r for r in a.refs if r in policies]))
    (out / "summary.json").write_text(json.dumps(summary, indent=2) + "\n", encoding="utf-8")
    print(summ.round(3).to_string(index=False))
    print("\nP(found) by 24 h, per scenario (seed 0)\n" + per_scen.round(3).to_string())
    if a.seeds > 1:
        print(f"\nOver {a.seeds} seeds (mean, standard error over seeds)")
        print(pd.DataFrame(summary["over_seeds"]).round(4).to_string(index=False))
        print("\nPaired difference in P(found) by 24 h, policy - reference")
        print(pd.DataFrame(summary["paired"]).round(4).to_string(index=False))
    print(f"\nwrote {out}/periods.csv, summary.json")


if __name__ == "__main__":
    sys.exit(main())
