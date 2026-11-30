"""Lab 4 figures: search maps and plans from the loop, spread calibration, wind, and Lab 3 vs Lab 4. LLM-free.

  search_<S>.png / .gif   one loop scenario, rule table vs agent: the probability map each period (from the
                          weighted forecast particles), the cells the plan searches, and where the drifter really was
  search_<S>_hourly.gif   the same search hour by hour, side by side: particles drift, a search every 6 h, odds fade
                          where nothing was found, the real drifter moves
  planners_<S>.png        one period, same map: highest-odds (greedy) plan vs IAMSAR square
  spread.png              do the 50% / 90% areas hold the drifter 50% / 90% of the time? (runs/results/spread)
  wind.png                mean 24 h miss along 24 drifters for each windage, Leeway and no motion
                          (runs/results/drifter_windows)
  lab3_vs_lab4.png        Lab 3 (one 24 h forecast per case) vs Lab 4 (chance the search found the drifter) per policy,
                          and how often the 90% area held the drifter (Lab 3 maps vs Lab 4 spreads)
The search figures re-run one scenario of src/sar_loop.py (two policies, 8 OpenDrift runs); the others read results.
Needs the rule table's replayed loop decisions and the agent's repaired files (python src/run_lab4_demo.py builds
both).

  python src/lab4_viz.py                                  (writes docs/figures/lab4_*)
  python src/lab4_viz.py --out demo_results/lab4_figures  (what the demo does)
"""
import argparse
import importlib.util
import json
import logging
import warnings
from pathlib import Path

import numpy as np
import pandas as pd
import xarray as xr

REPO = Path(__file__).resolve().parents[1]


def _load(name, rel):
    spec = importlib.util.spec_from_file_location(name, REPO / rel)
    mod = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(mod)
    return mod


sl = _load("sar_loop", "src/sar_loop.py")
ps = _load("plot_style", "src/plot_style.py")
se, de = sl.se, sl.de
RES = REPO / "runs" / "results"
PS_KEY = {"no_qc": "always_fused", "model_only": "always_model_only", "scripted": "baseline", "perfect": "clean_radar"}


def pkey(policy):
    return PS_KEY.get(policy, ps.key(policy))


# ---- search maps from the loop ------------------------------------------------------------------
def loop_frames(scenario, policies, base_res, base_work):
    """{policy: [frame per period]} for one scenario, as src/sar_loop.py runs it (K = 1600, greedy, 3 assets)."""
    logging.getLogger("opendrift").setLevel(logging.ERROR)
    warnings.filterwarnings("ignore")
    mp = json.loads((sl.REPO / "runs" / "cases_loop" / "mapping.json").read_text(encoding="utf-8"))
    cases = {i["period"]: c for c, i in mp["cases"].items() if i["scenario"] == scenario}
    decisions = {"scripted": (base_res, base_work)}
    for p in policies:
        if p.startswith("agent_"):
            run = p.removeprefix("agent_")
            decisions[p] = (RES / "agent" / run, REPO / "runs" / "work" / "agent" / run)
    track = de.drifter_track(sl.fe.DEF_DRIFTERS, de.DEF_ID, pd.Timestamp("2021-10-18"), pd.Timestamp("2021-10-28 23:00"))
    clean = xr.open_dataset(sl.CLEAN).load()
    forcing = sl.Forcing(REPO / "runs" / "work" / "loop")
    out = {}
    for p in policies:
        out[p] = []
        sl.run_scenario(scenario, mp["scenarios"][scenario], cases, p, REPO / "runs" / "cases_loop", decisions, forcing,
                        track, clean, frames=out[p])
    return out, track, pd.Timestamp(mp["scenarios"][scenario]["t0"])


def grid_lonlat(g):
    return g.lon0 + g.x_edges / g.kx, g.lat0 + g.y_edges / se.KM_PER_DEG


def draw(ax, f, track, t0, plan=None, title=""):
    """Probability map (share of probability per 1 km cell), searched cells, drifter path and true position."""
    plan = plan or f["plan"]
    g = plan["grid"]
    lo, la = grid_lonlat(g)
    p = np.ma.masked_less_equal(plan["p"], 0)
    m = ax.pcolormesh(lo, la, p, cmap="Blues", vmin=0, vmax=float(p.max()) if p.count() else 1, shading="flat")
    xc, yc = g.lon0 + g.xc / g.kx, g.lat0 + g.yc / se.KM_PER_DEG
    if (plan["z"] > 0).any():
        ax.contour(xc, yc, (plan["z"] > 0).astype(float), levels=[0.5], colors="#ff7f0e", linewidths=1.5)
    path = track.loc[t0:f["t_end"]]
    ax.plot(path["lon"], path["lat"], color="k", lw=1.2)
    ax.plot(path["lon"].iloc[0], path["lat"].iloc[0], "s", color="k", ms=5)
    ax.plot(*f["truth"], "*", color="#d62728", ms=13, mec="white", mew=0.8, zorder=5)
    pod = float(se.pod_at(plan, *f["truth"])[0])
    ax.set_title(f"{title}\nchance this search finds the drifter: {pod:.2f}", fontsize=ps.LABEL_SIZE)
    ax.tick_params(labelsize=7)
    return m


def extent(frames, track, t0):
    lon, lat = [], []
    for fs in frames.values():
        for f in fs:
            g, p = f["plan"]["grid"], f["plan"]["p"]
            iy, ix = np.nonzero(p > 1e-4)
            lon += list(g.lon0 + g.xc[ix] / g.kx)
            lat += list(g.lat0 + g.yc[iy] / se.KM_PER_DEG)
            lon.append(f["truth"][0])
            lat.append(f["truth"][1])
    lon += [track.loc[t0, "lon"]]
    lat += [track.loc[t0, "lat"]]
    return min(lon) - 0.03, max(lon) + 0.03, min(lat) - 0.03, max(lat) + 0.03


def handles():
    from matplotlib.lines import Line2D
    from matplotlib.patches import Patch
    h = [Patch(color="#6baed6", label="Probability map (darker = more likely)"),
         Line2D([], [], color="#ff7f0e", lw=1.5, label="Area the plan searches (3 assets)"),
         Line2D([], [], color="k", lw=1.2, marker="s", ms=4, label="Real drifter: start and path"),
         Line2D([], [], color="#d62728", marker="*", ls="", ms=11, label="Real drifter now")]
    return h


def legend(fig):
    fig.legend(handles=handles(), loc="lower center", ncol=4, fontsize=ps.LEGEND_SIZE, frameon=False)


def fig_search(frames, track, t0, sid, path):
    import matplotlib.pyplot as plt
    pols = list(frames)
    n = len(frames[pols[0]])
    x0, x1, y0, y1 = extent(frames, track, t0)
    fig, axes = plt.subplots(len(pols), n, figsize=(3.3 * n, 3.4 * len(pols) + 0.9), squeeze=False)
    for r, p in enumerate(pols):
        for c, f in enumerate(frames[p]):
            ax = axes[r, c]
            draw(ax, f, track, t0, title=f"{ps.name(pkey(p))}, {f['t_end']:%d %b %H:%M}\nradar: {f['choice']}")
            ax.set_xlim(x0, x1)
            ax.set_ylim(y0, y1)
        axes[r, -1].text(1.03, 0.5, f"found by 24 h:\n{frames[p][-1]['p_found_cum']:.3f}", transform=axes[r, -1].transAxes,
                         fontsize=ps.SUBTITLE_SIZE, va="center", color=ps.color(pkey(p)), fontweight="bold")
    fig.suptitle(f"Search loop, scenario {sid}: a new search every 6 h; where nothing is found, the odds drop",
                 fontsize=ps.TITLE_SIZE)
    legend(fig)
    fig.tight_layout(rect=(0, 0.06, 0.93, 0.95))
    fig.savefig(path, dpi=130)
    plt.close(fig)


def gif_search(frames, track, t0, sid, path):
    import matplotlib.pyplot as plt
    from matplotlib.animation import FuncAnimation, PillowWriter
    pols = list(frames)
    x0, x1, y0, y1 = extent(frames, track, t0)
    fig, axes = plt.subplots(1, len(pols), figsize=(4.6 * len(pols), 5.6), squeeze=False)

    def frame(k):
        for ax, p in zip(axes[0], pols):
            ax.clear()
            f = frames[p][k]
            draw(ax, f, track, t0, title=f"{ps.name(pkey(p))}: radar {f['choice']}\n"
                                         f"found so far {f['p_found_cum']:.3f}")
            ax.set_xlim(x0, x1)
            ax.set_ylim(y0, y1)
        axes[0, 0].legend(handles=handles(), loc="lower left", fontsize=7, framealpha=0.9)
        fig.suptitle(f"Search loop, scenario {sid}, period {k + 1} of {len(frames[pols[0]])} "
                     f"({frames[pols[0]][k]['t_end']:%Y-%m-%d %H:%M} UTC)", fontsize=ps.TITLE_SIZE)
        return []

    fig.subplots_adjust(top=0.8, bottom=0.07, wspace=0.25)
    FuncAnimation(fig, frame, frames=len(frames[pols[0]]), interval=1500).save(path, writer=PillowWriter(fps=0.7))
    plt.close(fig)


def gif_hourly(frames, track, t0, sid, path, names=None, colors=None):
    """Hour by hour over the whole search, one panel per policy: particles drift with the currents the policy
    approved (faded where earlier searches found nothing), a search every 6 h, the real drifter moving.
    names / colors: optional {policy: panel title / colour} (default: plot_style's)."""
    import matplotlib.pyplot as plt
    from matplotlib.animation import FuncAnimation, PillowWriter
    pols = list(frames)
    nm = {p: (names or {}).get(p) or ps.name(pkey(p)) for p in pols}
    co = {p: (colors or {}).get(p) or ps.color(pkey(p)) for p in pols}
    ph = frames[pols[0]][0]["hourly"][0].shape[1] - 1
    hours = len(frames[pols[0]]) * ph
    allx = np.concatenate([f["hourly"][0].ravel() for fs in frames.values() for f in fs] + [track.loc[t0:]["lon"].values[:hours + 1]])
    ally = np.concatenate([f["hourly"][1].ravel() for fs in frames.values() for f in fs] + [track.loc[t0:]["lat"].values[:hours + 1]])
    x0, x1 = np.nanpercentile(allx, [0.5, 99.5]) + np.array([-0.03, 0.03])
    y0, y1 = np.nanpercentile(ally, [0.5, 99.5]) + np.array([-0.03, 0.03])
    # (hour, show_search): every hour once; each search hour 3 more frames so the search can be read
    steps = [(0, False)] * 3 + [(h, False) for h in range(1, hours + 1)]
    steps = [s for h, srch in steps for s in ([(h, srch)] + ([(h, True)] * 3 if h % ph == 0 and h > 0 else []))]
    fig = plt.figure(figsize=(5.2 * len(pols), 6.6))
    wid = 0.86 / len(pols)
    axes = np.array([[fig.add_axes([0.06 + i * (wid + 0.02), 0.2, wid - 0.02, 0.62]) for i in range(len(pols))]])
    foot = fig.text(0.5, 0.03, "", ha="center", va="bottom", fontsize=ps.LABEL_SIZE, wrap=True)

    def frame(i):
        h, search = steps[i]
        k = max(1, int(np.ceil(h / ph)))                          # period that contains hour h (hour 0 -> period 1)
        j = h - (k - 1) * ph
        for ax, p in zip(axes[0], pols):
            ax.clear()
            fs = frames[p]
            f = fs[k - 1]
            w = f["weights"] if search else f["w_start"]
            a = np.clip(w / w.max(), 0, 1) * 0.8 + 0.08
            ax.scatter(f["hourly"][0][:, j], f["hourly"][1][:, j], s=6, c=[co[p]] * len(a), alpha=a,
                       linewidths=0, zorder=2)
            for past in fs[:k - 1] + ([f] if search else []):           # searches already flown
                g, z = past["plan"]["grid"], past["plan"]["z"]
                cur = search and past is f
                ax.contour(g.lon0 + g.xc / g.kx, g.lat0 + g.yc / se.KM_PER_DEG, (z > 0).astype(float), levels=[0.5],
                           colors="#ff7f0e" if cur else "0.55", linewidths=2 if cur else 0.8,
                           linestyles="solid" if cur else "dashed", zorder=3)
            path_ = track.loc[t0:t0 + pd.Timedelta(hours=h)]
            ax.plot(path_["lon"], path_["lat"], color="k", lw=1.2, zorder=4)
            ax.plot(track.loc[t0, "lon"], track.loc[t0, "lat"], "s", color="k", ms=6, zorder=5)
            ax.plot(path_["lon"].iloc[-1], path_["lat"].iloc[-1], "*", color="#d62728", ms=14, mec="white", zorder=6)
            done = [x for x in fs if x["period"] < k or (search and x is f)]
            found = done[-1]["p_found_cum"] if done else 0.0
            line = (f"SEARCH NOW: this search would find it with chance {f['pod_truth']:.2f}" if search
                    else f"radar for hours {(k - 1) * ph}-{k * ph}: {f['choice']}")
            ax.set_title(f"{nm[p]}\n{line}\nchance found so far: {found:.3f}", fontsize=ps.LABEL_SIZE,
                         color=co[p] if search else "k")
            ax.set_xlim(x0, x1)
            ax.set_ylim(y0, y1)
            ax.tick_params(labelsize=7)
        axes[0, 0].legend(handles=[
            plt.Line2D([], [], marker="o", ls="", color="0.4", label="Forecast particles (faded = odds lowered)"),
            plt.Line2D([], [], color="#ff7f0e", lw=2, label="Area searched now (3 assets)"),
            plt.Line2D([], [], color="0.55", lw=0.8, ls="--", label="Searched earlier, not found"),
            plt.Line2D([], [], color="k", marker="s", ms=5, label="Last known position, real path"),
            plt.Line2D([], [], color="#d62728", marker="*", ls="", ms=10, label="Real drifter (unknown to searchers)")],
            loc="lower left", fontsize=6.5, framealpha=0.9)
        t = t0 + pd.Timedelta(hours=h)
        fig.suptitle(f"A 24 h search, scenario {sid}: hour {h} ({t:%d %b %H:%M} UTC)", fontsize=ps.TITLE_SIZE)
        if h == 0:
            foot.set_text("Hour 0: the object is reported at its last known position. A new 72 h radar delivery "
                          "arrives every 6 h; each side decides\nwhether to trust, repair or drop it, and the forecast "
                          "particles drift with the currents it approved.")
        elif search:
            foot.set_text(f"Hour {h}: a search with 3 assets covers the most likely area (orange). If it finds nothing, "
                          "the odds inside it are lowered\n(particles fade) and the next forecast starts from what "
                          "is left. Simplification: the search is planned for this moment only.")
        else:
            foot.set_text(f"Hours {(k - 1) * ph}-{k * ph}: the particles drift with this period's currents; the "
                          "real drifter (star) is what the search is trying to find.")
        return []

    FuncAnimation(fig, frame, frames=len(steps), interval=350).save(path, writer=PillowWriter(fps=3))
    plt.close(fig)


def fig_planners(f, track, t0, policy, path):
    import matplotlib.pyplot as plt
    iamsar = se.plan(f["lons"], f["lats"], f["weights"], effort=f["plan"]["effort_km2"], planner="iamsar")
    fig, axes = plt.subplots(1, 2, figsize=(9, 5.2))
    for ax, (pl, name) in zip(axes, [(f["plan"], "Highest-odds plan (greedy)"),
                                     (iamsar, f"IAMSAR square ({iamsar['side_km']:g} km side)")]):
        draw(ax, f, track, t0, plan=pl, title=f"{name}\npredicted chance of success {pl['pos_predicted']:.2f}")
    fig.suptitle(f"Same forecast ({ps.name(pkey(policy))}, {f['t_end']:%d %b %H:%M}), same search effort, two plans",
                 fontsize=ps.TITLE_SIZE)
    legend(fig)
    fig.tight_layout(rect=(0, 0.07, 1, 0.94))
    fig.savefig(path, dpi=130)
    plt.close(fig)


# ---- figures from saved results ---------------------------------------------------------------------
def fig_spread(path):
    import matplotlib.pyplot as plt
    t = pd.read_csv(RES / "spread" / "table.csv")
    style = {"random_walk_lab4": ("Lab 4 random walk (K = 1600)", "#ff7f0e"),
             "random_walk": ("Random walk fitted on other drifters", "0.5"),
             "linear": ("Linear spread fitted on other drifters", "#9467bd")}
    fig, axes = plt.subplots(1, 2, figsize=(10, 4.2), sharey=True)
    for ax, lv in zip(axes, (50, 90)):
        for m, (lab, col) in style.items():
            d = t[(t.set == "test") & (t.model == m)]
            ax.plot(d.hours, d[f"in{lv}"], "o-", color=col, label=f"{lab}, 2022 drifters" if lv == 90 else None)
            o = t[(t.set == "oct21") & (t.model == m)]
            ax.plot(o.hours, o[f"in{lv}"], "o--", color=col, mfc="white", alpha=0.7)
        ax.axhline(lv / 100, color="k", lw=1, ls=":")
        ax.set_title(f"How often the {lv}% area held the drifter (target {lv}%)", fontsize=ps.SUBTITLE_SIZE)
        ax.set_xlabel("Hours after the last known position", fontsize=ps.LABEL_SIZE)
        ax.set_xticks([6, 12, 24])
    axes[0].set_ylabel("Share of forecasts", fontsize=ps.LABEL_SIZE)
    axes[1].plot([], [], "o--", color="0.4", mfc="white", label="dashed, hollow: the October drifter we search for")
    axes[1].legend(fontsize=7, loc="lower left")
    fig.suptitle("Are the probability maps honest? Solid: new 2022 drifters; dashed: October drifter",
                 fontsize=ps.TITLE_SIZE)
    fig.tight_layout()
    fig.savefig(path, dpi=130)
    plt.close(fig)


def fig_wind(path):
    import matplotlib.pyplot as plt
    s = pd.read_csv(RES / "drifter_windows" / "summary.csv")
    s = s[(s.period == "all") & s.drogue.isna()].set_index("setup")
    order = [("no_motion", "No motion"), ("windage_0.000", "Current only"), ("windage_0.005", "+0.5% wind"),
             ("windage_0.010", "+1% wind"), ("windage_0.020", "+2% wind"), ("windage_0.030", "+3% wind"),
             ("leeway_piw", "Leeway\n(person)")]
    order = [(k, n) for k, n in order if k in s.index]
    vals = [s.loc[k, "mean_sep_km_24h"] for k, _ in order]
    fig, ax = plt.subplots(figsize=(8, 4))
    bars = ax.bar([n for _, n in order], vals, color=["0.6", "#2ca02c"] + ["#1f77b4"] * (len(order) - 3) + ["#8c564b"])
    ax.bar_label(bars, fmt="%.1f", fontsize=8)
    ax.set_ylabel("Mean 24 h miss (km)", fontsize=ps.LABEL_SIZE)
    ax.set_title(f"Adding wind makes forecasts worse for these drifters "
                 f"({int(s.loc['windage_0.000', 'windows'])} forecasts, {int(s.loc['windage_0.000', 'drifters'])} drifters)",
                 fontsize=ps.SUBTITLE_SIZE)
    ax.tick_params(labelsize=8)
    fig.tight_layout()
    fig.savefig(path, dpi=130)
    plt.close(fig)


def fig_lab3_vs_lab4(path):
    import matplotlib.pyplot as plt
    l3 = json.loads((RES / "reality_all" / "summary.json").read_text(encoding="utf-8"))["policies"]
    l4 = {p["policy"]: p for p in json.loads((RES / "loop_rep12" / "summary.json").read_text(encoding="utf-8"))["policies"]}
    pols = [("always_fused", "no_qc"), ("always_model_only", "model_only"), ("baseline", "scripted"),
            ("agent", "agent_loop_rep1"), ("clean_radar", "perfect")]
    l3agent = next(k for k in l3 if k.startswith("agent"))
    names = ["No QC", "Model only", "Rule table", "Claude agent", "Perfect radar"]
    cols = [ps.color(k) for k, _ in pols]
    sp = pd.read_csv(RES / "spread" / "table.csv")
    oct90 = lambda m: float(sp[(sp.set == "oct21") & (sp.model == m) & (sp.hours == 24)].in90.iloc[0])
    new90 = lambda m: float(sp[(sp.set == "test") & (sp.model == m) & (sp.hours == 24)].in90.iloc[0])

    fig, axes = plt.subplots(1, 3, figsize=(15, 4.8), gridspec_kw={"width_ratios": [1, 1, 0.9]})
    v3 = [l3[l3agent if k == "agent" else k]["mean_miss_km_24h"] for k, _ in pols]
    b = axes[0].bar(names, v3, color=cols)
    axes[0].bar_label(b, fmt="%.1f", fontsize=8)
    axes[0].set_ylabel("Mean 24 h miss vs real drifter (km, lower is better)", fontsize=ps.LABEL_SIZE)
    axes[0].set_title("Lab 3: one forecast per case\n(22 single and harder fault cases)", fontsize=ps.SUBTITLE_SIZE)
    v4 = [l4[p]["mean_p_found_24h"] for _, p in pols]
    b = axes[1].bar(names, v4, color=cols)
    axes[1].bar_label(b, fmt="%.3f", fontsize=8)
    axes[1].set_ylim(min(v4) - 0.1, 1)
    axes[1].set_ylabel("Chance the search found the drifter by 24 h (higher is better)", fontsize=ps.LABEL_SIZE)
    axes[1].set_title("Lab 4: a search every 6 h\n(6 scenarios x 4 periods, faults start mid-stream)",
                      fontsize=ps.SUBTITLE_SIZE)
    hon = [("Lab 3 maps\n(K = 10)", l3["clean_radar"]["mean_in90_24h"], "0.6"),
           ("Lab 4, K = 1600\nOctober drifter", oct90("random_walk_lab4"), "#ff7f0e"),
           ("Lab 4 linear\n2022 drifters", new90("linear"), "#9467bd"),
           ("Lab 4 linear\nOctober drifter", oct90("linear"), "#c5b0d5")]
    b = axes[2].bar([h[0] for h in hon], [h[1] for h in hon], color=[h[2] for h in hon])
    axes[2].bar_label(b, fmt="%.2f", fontsize=8)
    axes[2].axhline(0.9, color="k", ls=":", lw=1)
    axes[2].set_ylim(0, 1.08)
    axes[2].set_ylabel("Share of 24 h forecasts whose 90% area held the drifter", fontsize=ps.LABEL_SIZE)
    axes[2].set_title("Probability maps: target 0.90\n(Lab 3 far too narrow, Lab 4 K = 1600 too wide)",
                      fontsize=ps.SUBTITLE_SIZE)
    for ax in axes:
        ax.tick_params(labelsize=7)
    fig.suptitle("Lab 3 vs Lab 4: same policies, from forecast error to search success", fontsize=ps.TITLE_SIZE)
    fig.tight_layout()
    fig.savefig(path, dpi=130)
    plt.close(fig)


def main(argv=None):
    import matplotlib
    matplotlib.use("Agg")
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--out", default=str(REPO / "docs" / "figures"))
    ap.add_argument("--scenario", default="S6", help="loop scenario for the search maps (S6: the agent's best case)")
    ap.add_argument("--policies", nargs="+", default=["scripted", "agent_loop_rep1"])
    ap.add_argument("--baseline", default=str(RES / "_replay_baseline_loop"))
    ap.add_argument("--baseline-work", default=str(REPO / "runs" / "work" / "_replay_baseline_loop"))
    a = ap.parse_args(argv)
    out = Path(a.out)
    out.mkdir(parents=True, exist_ok=True)
    written = []
    for fn, name in [(fig_lab3_vs_lab4, "lab4_lab3_vs_lab4.png"), (fig_spread, "lab4_spread.png"),
                     (fig_wind, "lab4_wind.png")]:
        fn(out / name)
        written.append(name)
    frames, track, t0 = loop_frames(a.scenario, a.policies, a.baseline, a.baseline_work)
    sid = a.scenario
    fig_search(frames, track, t0, sid, out / f"lab4_search_{sid}.png")
    gif_search(frames, track, t0, sid, out / f"lab4_search_{sid}.gif")
    gif_hourly(frames, track, t0, sid, out / f"lab4_search_{sid}_hourly.gif")
    last = a.policies[-1]
    fig_planners(frames[last][1], track, t0, last, out / f"lab4_planners_{sid}.png")
    written += [f"lab4_search_{sid}.png", f"lab4_search_{sid}.gif", f"lab4_search_{sid}_hourly.gif", f"lab4_planners_{sid}.png"]
    for p in a.policies:
        got = frames[p][-1]["p_found_cum"]
        print(f"  {p}: found by 24 h {got:.4f} (loop figure run)")
    print("wrote " + ", ".join(str(out / w) for w in written))


if __name__ == "__main__":
    main()
