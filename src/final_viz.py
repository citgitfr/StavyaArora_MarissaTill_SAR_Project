"""Final-project figures (core 4 and core 1). Reads result files only; no forecasts, no Claude calls.

  final_core4.png   24 fresh cases: acceptable decisions and silent errors per policy
  final_core1.png   search loop: silent errors per policy, and P(found by 24 h) minus perfect radar over 30 seeds
  final_noise.png   one loop run is noisy: P(found by 24 h) per seed and scenario, perfect radar vs the agent
  final_lag.png     why v2 does not correct time shifts: the clean radar's own best lag per 72 h window, and what a
                    leftover offset costs a 24 h forecast

  python src/final_viz.py --out demo_results/final_figures
"""
import argparse
import json
from pathlib import Path

import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt  # noqa: E402
import numpy as np  # noqa: E402
import pandas as pd  # noqa: E402

REPO = Path(__file__).resolve().parents[1]
V2 = REPO / "runs" / "results" / "v2"
INK, MUTED, GRID = "#222222", "#666666", "#dddddd"
AGENT, OTHER, BAD = "#9467bd", "#9a9a9a", "#d62728"       # purple = agent, as in plot_style.py

CORE4 = [("always_model_only", "Always model only"), ("always_fused", "No QC (radar as delivered)"),
         ("baseline_v1", "Rule table v1"), ("baseline_v2", "Rule table v2"),
         ("agent_v2c_skill1_rep1", "Agent, v1 skill"), ("agent_v2c_skill2_rep1", "Agent, v2 skill")]
CORE1 = [("no_qc", "No QC"), ("model_only", "Model only"), ("scripted", "Rule table v1"),
         ("loop_rules_v2", "Loop rules v2"), ("agent", "Loop agent"), ("perfect", "Perfect radar")]


def agent_key(names):
    """The loop agent's first repeat: agent_rep1 (combined sets) or agent_<run>_rep1."""
    return next(n for n in sorted(names) if n.startswith("agent") and n.endswith("rep1"))


def style(ax):
    for s in ("top", "right"):
        ax.spines[s].set_visible(False)
    for s in ("left", "bottom"):
        ax.spines[s].set_color(MUTED)
    ax.tick_params(colors=MUTED, labelcolor=INK, labelsize=9)
    ax.set_axisbelow(True)


def hbars(ax, labels, values, colors, fmt, title, xmax=None):
    y = np.arange(len(labels))[::-1]
    ax.barh(y, values, color=colors, height=0.6, edgecolor="white", linewidth=2)
    for yi, v in zip(y, values):
        ax.text(v, yi, " " + fmt(v), va="center", fontsize=9, color=INK)
    ax.set_yticks(y, labels)
    ax.set_title(title, fontsize=10, color=INK, loc="left")
    ax.xaxis.grid(True, color=GRID, linewidth=0.8)
    if xmax:
        ax.set_xlim(0, xmax)
    style(ax)


def core4(scores, out):
    p = json.loads(Path(scores).read_text(encoding="utf-8"))["policies"]
    keys = [k for k, _ in CORE4 if k in p]
    labels = [dict(CORE4)[k] for k in keys]
    colors = [AGENT if k.startswith("agent") else OTHER for k in keys]
    fig, axes = plt.subplots(1, 2, figsize=(10, 3.4), sharey=True)
    hbars(axes[0], labels, [p[k]["acceptable"] for k in keys], colors, lambda v: f"{v:g}",
          "Acceptable decisions (of 24)", 27)
    hbars(axes[1], labels, [p[k]["silent_errors"] for k in keys], colors, lambda v: f"{v:g}",
          "Silent errors (faulty radar used)", 23)
    fig.suptitle("Core 4: 24 fresh cases, v1 vs v2 skill and rule table", fontsize=12, color=INK, x=0.01, ha="left")
    fig.tight_layout()
    fig.savefig(out, dpi=150)
    plt.close(fig)


def core1(loop_dir, out):
    s = json.loads((Path(loop_dir) / "summary.json").read_text(encoding="utf-8"))
    per = pd.read_csv(Path(loop_dir) / "periods.csv", usecols=["scenario", "period", "seed"])
    n_scen = per["scenario"].nunique()
    n_per = len(per[per["seed"] == 0].drop_duplicates(["scenario", "period"]))
    pol = {p["policy"]: p for p in s["policies"]}
    paired = {d["policy"]: d for d in s.get("paired", []) if d["reference"] == "perfect"}
    ak = agent_key(pol)
    keys = [ak if k == "agent" else k for k, _ in CORE1 if (ak if k == "agent" else k) in pol]
    labels = [dict(CORE1)["agent" if k == ak else k] for k in keys]
    colors = [AGENT if k.startswith("agent") else OTHER for k in keys]
    fig, axes = plt.subplots(1, 2, figsize=(10, 3.4), sharey=True)
    errs = [pol[k]["silent_errors"] for k in keys]
    hbars(axes[0], labels, errs, colors, lambda v: f"{v:g}", f"Silent errors (of {n_per} periods)", max(errs) * 1.15)
    ax = axes[1]
    y = np.arange(len(keys))[::-1]
    for yi, k, c in zip(y, keys, colors):
        if k == "perfect":
            ax.text(0, yi, "reference", ha="center", va="center", fontsize=9, color=MUTED)
            continue
        d = paired[k]
        ax.errorbar(d["mean_diff"], yi, xerr=2 * d["se_over_seeds"], fmt="o", color=c, ms=7, capsize=3, lw=1.5)
        ax.text(d["mean_diff"], yi + 0.28, f"{d['mean_diff']:+.4f}", ha="center", fontsize=8, color=INK)
    ax.axvline(0, color=MUTED, lw=1)
    ax.set_title(f"P(found by 24 h) minus perfect radar, {s.get('seeds', 1)} seeds (bars: ±2 SE)", fontsize=10,
                 color=INK, loc="left")
    ax.xaxis.grid(True, color=GRID, linewidth=0.8)
    style(ax)
    fig.suptitle(f"Core 1: agent judgement in the search loop, {n_scen} scenarios x 4 periods", fontsize=12,
                 color=INK, x=0.01, ha="left")
    fig.tight_layout()
    fig.savefig(out, dpi=150)
    plt.close(fig)


def noise(periods, out):
    df = pd.read_csv(periods)
    last = df[df["period"] == df.groupby("scenario")["period"].transform("max")]
    scen = sorted(last["scenario"].unique())
    ak = agent_key(last["policy"].unique())
    fig, ax = plt.subplots(figsize=(max(10, 1.2 * len(scen)), 3.6))
    rng = np.random.default_rng(0)                                  # horizontal jitter only, for visibility
    for i, sid in enumerate(scen):
        for dx, pol, c, lab in ((-0.17, "perfect", OTHER, "Perfect radar"), (0.17, ak, AGENT,
                                                                                  "Loop agent")):
            v = last[(last.scenario == sid) & (last.policy == pol)]["p_found_cum"].to_numpy()
            ax.scatter(i + dx + rng.uniform(-0.06, 0.06, v.size), v, s=12, color=c, alpha=0.7,
                       label=lab if i == 0 else None, edgecolors="none")
            ax.plot([i + dx - 0.12, i + dx + 0.12], [v.mean()] * 2, color=INK, lw=2)
    ax.set_xticks(range(len(scen)), scen)
    ax.set_ylabel("P(found by 24 h)", fontsize=9, color=INK)
    ax.yaxis.grid(True, color=GRID, linewidth=0.8)
    ax.legend(frameon=False, fontsize=8, loc="lower left")
    n = last["seed"].nunique()
    ax.set_title(f"One run is noisy: each dot is one forecast seed ({n} per scenario); black line = mean",
                 fontsize=10, color=INK, loc="left")
    style(ax)
    fig.tight_layout()
    fig.savefig(out, dpi=150)
    plt.close(fig)


def lag(lag_csv, shift_csv, out):
    w = pd.read_csv(lag_csv, parse_dates=["window_end"])
    w = w[w["set"] == "oct"]                                        # the October radar (the loop's period)
    c = pd.read_csv(shift_csv)
    fig, axes = plt.subplots(1, 2, figsize=(10, 3.2), gridspec_kw={"width_ratios": [1.6, 1]})
    ax = axes[0]
    ax.step(w["window_end"], w["best_lag_hours"], where="mid", color=INK, lw=1.5)
    ax.plot(w["window_end"], w["best_lag_hours"], "o", color=INK, ms=3)
    ax.axhline(0, color=MUTED, lw=1, ls="--")
    ax.set_ylabel("best lag (h)", fontsize=9, color=INK)
    ax.set_title("Clean October radar's own best lag drifts between 72 h windows", fontsize=10, color=INK, loc="left")
    ax.yaxis.grid(True, color=GRID, linewidth=0.8)
    ax.tick_params(axis="x", labelrotation=30)
    style(ax)
    ax = axes[1]
    m = c.groupby("shift_h")["vs_clean_km_24h"].mean()
    ax.bar(m.index, m.values, color=OTHER, width=0.6, edgecolor="white", linewidth=2)
    for x, v in m.items():
        ax.text(x, v, f"{v:.1f}", ha="center", va="bottom", fontsize=9, color=INK)
    ax.set_xticks(m.index, [f"{x:+d} h" if x else "0" for x in m.index])
    ax.set_ylabel("km from the clean forecast at 24 h", fontsize=9, color=INK)
    ax.set_title(f"Cost of a leftover offset (mean of {c['start'].nunique()})", fontsize=10, color=INK, loc="left")
    ax.yaxis.grid(True, color=GRID, linewidth=0.8)
    style(ax)
    fig.tight_layout()
    fig.savefig(out, dpi=150)
    plt.close(fig)


def main(argv=None):
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--scores", default=str(V2 / "scores" / "summary.json"))
    ap.add_argument("--loop", default=str(V2 / "loop_all_seeds30"), help="folder with summary.json and periods.csv")
    ap.add_argument("--lag", default=str(V2 / "clean_lag_windows.csv"))
    ap.add_argument("--shift-cost", default=str(V2 / "shift_cost" / "windows.csv"))
    ap.add_argument("--out", default=str(REPO / "demo_results" / "final_figures"))
    a = ap.parse_args(argv)
    out = Path(a.out)
    out.mkdir(parents=True, exist_ok=True)
    core4(a.scores, out / "final_core4.png")
    core1(a.loop, out / "final_core1.png")
    noise(Path(a.loop) / "periods.csv", out / "final_noise.png")
    lag(a.lag, a.shift_cost, out / "final_lag.png")
    print(f"wrote 4 figures to {out}")


if __name__ == "__main__":
    main()
