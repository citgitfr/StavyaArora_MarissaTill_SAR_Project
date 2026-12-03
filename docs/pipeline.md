# Pipeline

How to run everything, step by step. Each step lists its command, what it reads and what it writes. Terms are
defined in the [README](../README.md#key-terms).

```
messy radar → decision → forcing → OpenDrift → POC map → score vs answer key + score vs real drifter
 (cases)     (baseline    (reader     (24 h)                (score.py)          (drifter_eval.py,
             or agent)    priority)                                             decision_reality.py)
```

## 0. Setup (once per machine)
```bash
uv venv --python 3.12 .venv && source .venv/bin/activate      # Windows: .venv\Scripts\activate
uv pip install -r requirements.txt
python -m unittest tests.test_forcing_tools tests.test_baseline tests.test_score tests.test_drift tests.test_drifter_eval
```
Activate the venv in every new terminal: the agent's `python` is whatever is first on PATH.

## The one command
```bash
python src/run_demo.py --replay              # all 22 October cases as one test, ~20 min
python src/run_demo.py --replay --august     # plus an appendix with the August 2021 benchmark
```
No Claude calls, no network, no API key. Three stages:
- **A. Each set separately** (single-fault: 14 cases, seed 1018; harder: 8 cases, seed 2026): regenerate the cases and
  check them against the repo and the key; rerun the baseline and check it against its committed decisions; replay
  every saved agent run (repaired files rebuilt with the frozen tool and checked).
- **B. Merge into one 22-case set:** `runs/cases_all/` (case01-14 single-fault, case15-22 harder; `mapping.json`), one
  key (`~/sar_heldout/labels_all.json`), merged baseline decisions, and merged agent runs `all_rep1` = oct_rep1 +
  cmp_rep1 and `all_rep2` = oct_rep1 + cmp_rep2. Regenerated every run; not in git.
- **C. Score and draw all 22 at once:** `score.py`, `decision_reality.py`, `drift.py`, `decision_viz.py` on the merged
  set (results in `runs/results/*_all/`, figures `*_all*`), plus the clean-data reality check.

Writes `demo_results/lab3_demo.md` (every table and figure, on all 22 cases, plus one by-subset table),
`demo_results/lab3_figures/` and `demo_results/lab3_run_log.txt`, with a PASS/FAIL table of reproducibility checks at
the top. The per-set commands below remain for running a set on its own.

## Data
Everything the demo needs is committed in `fixtures/`. The scripts below only show where it came from; **people run
downloads, the agent never does** (they are denied in `.claude/settings.json`). Sources and dates: [data_sources.md](data_sources.md).
```bash
python scripts/list_ncei.py --month 202110 --save data/ncei_listing_202110.txt
python src/data/pull_hfr_ncei.py --listing data/ncei_listing_202110.txt --start "2021-10-18 00:00" \
    --end "2021-10-28 23:00" --box 33.8 35.8 -122 -119.8 --raw-dir data/hfr_raw_202110 --out data/hfr_20211018.nc
python src/data/pull_fixtures.py --start "2021-10-18 00:00" --end "2021-10-29 00:00" --box 33 36.5 -123 -119 \
    --out data/hycom_20211018.nc                                   # model box larger than the radar box
python scripts/find_drifters.py --start 2018-01-01T00:00:00Z --end 2025-01-01T00:00:00Z --box 32 38.5 -124.5 -117
python scripts/drifter_coverage.py --radar data/hfr_20211018.nc --drifters data/drifters/<csv>   # offline
```
With no options, the pull scripts rebuild the August fixtures. For another region or dates see [new_data.md](new_data.md).

## Steps (October)
Shorthand used below: `R=fixtures/hfr_20211018.nc  M=fixtures/hycom_20211018.nc  D=fixtures/drifter_300534061399950_202110.csv`

| # | Step | Command | Reads | Writes |
|---|---|---|---|---|
| 1 | Plant faults | `python src/inject_faults.py --radar $R --model $M --cases runs/cases_oct --labels ~/sar_heldout/labels_oct.json --seed 1018` | clean radar, model | 14 cases; the answer key **outside the repo** |
| 2 | Baseline decides | `python src/baseline.py --cases-dir runs/cases_oct --results runs/results/baseline_oct --work runs/work/baseline_oct` | cases | one decision JSON per case; repaired files |
| 3 | Agent decides | `python scripts/run_agent_batch.py --run-id oct_rep1 --cases-dir runs/cases_oct` (~$2.60, ~15 min) | cases (in an isolated copy) | `runs/results/agent/oct_rep1/`, transcripts, `eval/batches/oct_rep1.json` |
| 4 | Score vs key | `python src/score.py --labels ~/sar_heldout/labels_oct.json --agent-runs oct_rep1 --baseline runs/results/baseline_oct --baseline-work runs/work/baseline_oct --cases-dir runs/cases_oct --out runs/results/scores_oct` | decisions, key, clean radar | `runs/results/scores_oct/` (`cases.csv` reveals the key) |
| 5 | Drift vs clean run | `python src/drift.py evaluate --cases-dir runs/cases_oct --clean $R --model $M --agent-runs oct_rep1 --baseline runs/results/baseline_oct --baseline-work runs/work/baseline_oct --out runs/results/drift_oct --figure case14 case06 --fig-prefix drift_oct_` | decisions, cases | `runs/results/drift_oct/`, `drift_oct_case*.png` |
| 6 | Clean forecasts vs drifter | `python src/drifter_eval.py --radar $R --model $M --drifters $D` then `python src/drifter_viz.py --radar $R --model $M --drifters $D` | clean radar, model, drifter | `runs/results/drifter/<id>/`, drifter summary PNG and GIFs |
| 7 | Decisions vs drifter | `python src/decision_reality.py --agent-runs oct_rep1 --clean $R --model $M --drifters $D` | decisions, cases, drifter | `runs/results/reality_oct/`, `decisions_vs_reality_oct.png` |
| 8 | Baseline vs agent pictures | `python src/decision_viz.py --agent-run oct_rep1 --clean $R --model $M --drifters $D` | the above | `baseline_vs_agent_oct.png`, `decision_summary_oct.png`, `decision_oct_case*.gif` |

Figures go to `docs/figures/`; `run_demo` copies them into `demo_results/lab3_figures/`. Steps 1, 3 and 4 touch the
answer key or call Claude, so people run them; `run_demo` reruns 1 and 4 itself and replays 3.

### What each step does
1. **Plant faults.** Copies the clean radar 14 times and plants one fault in 10 of the copies (scaling, time shift,
   sign flip, swapped components, blanked hours, a dropout, fill values). Seeded, so it is identical on every machine.
2. **Baseline.** Runs `check`; if it passes, `fused`. If not, the first failing test picks one repair from the menu;
   re-check, at most two repairs; otherwise `model_only`.
3. **Agent.** For each case, `claude -p` runs inside `~/sar_eval/<run-id>/`, a folder holding only the agent's
   instructions, permissions, memory, thresholds, its tool and the cases. It reads `SKILL.md`, runs the tool, decides
   and writes a decision JSON. Results are copied back; the batch stops if a needed tool is denied.
4. **Score vs key.** Counts acceptable choices, silent errors, radar recovered and faithful repairs for every policy.
5. **Drift vs clean run.** For each decision, 1,000 particles from 5 points drift 24 h; distance to the same particles
   in a run on the clean radar shows what the decision did to the forecast.
6. **Clean forecasts vs drifter.** 20 forecasts of 24 h, each released at the real drifter's position: model only vs
   radar + model; miss, skill, and whether the drifter falls inside the 50% / 90% areas.
7. **Decisions vs drifter.** The same 20 forecasts for every policy's decision on every case, plus perfect repair and
   a no-motion guess as references.
8. **Pictures.** Side-by-side decisions, per-case outcomes, and animations of one forecast per policy.

## August 2021 benchmark (the first benchmark; no drifter)
Same steps on the August fixtures, with defaults: `python src/inject_faults.py` (seed 295; move the key from
`heldout/` to `~/sar_heldout/labels.json`), `python src/baseline.py`, `python scripts/run_agent_batch.py --run-id rep1`
(and `rep2`), `python src/score.py`, `python src/drift.py evaluate --figure case10`. Or `run_demo.py --replay --august`.

## Harder cases (compound; where a rule table can fail)
8 cases from the same October radar: 2 clean, 3 with two radar faults at once, 2 rotated radar fields, and 1 with a
faulty **model** (clean radar; the only acceptable choice is `escalate`). `run_demo` reruns this part too (report section 8).
```bash
python src/inject_faults.py --plan compound --radar $R --model $M --cases runs/cases_compound \
    --labels ~/sar_heldout/labels_compound.json --seed 2026
python src/baseline.py --cases-dir runs/cases_compound --results runs/results/baseline_cmp --work runs/work/baseline_cmp
python scripts/run_agent_batch.py --run-id cmp_rep1 --cases-dir runs/cases_compound            # ~$2, ~10 min
python src/score.py --labels ~/sar_heldout/labels_compound.json --agent-runs cmp_rep1 --baseline runs/results/baseline_cmp \
    --baseline-work runs/work/baseline_cmp --cases-dir runs/cases_compound --clean $R --out runs/results/scores_cmp
python src/decision_reality.py --cases-dir runs/cases_compound --baseline runs/results/baseline_cmp \
    --baseline-work runs/work/baseline_cmp --agent-runs cmp_rep1 --clean $R --model $M --drifters $D \
    --out runs/results/reality_cmp --fig-name decisions_vs_reality_cmp.png
```
`decision_reality.py` uses each case's own `model.nc` (it may be faulty) and records `escalate` as handed to a
person, with no automatic forecast.

## Lab 4 (branch claude/lab4; October 2021 window, one drifter)
**One command:** `python src/run_lab4_demo.py` (~10 min, no Claude calls) reruns the rule table on the loop deliveries
(L10), replays the saved agent runs (L11, L14) with the frozen tool, runs the loop (L15) and checks it reproduces
`runs/results/loop_rep12/summary.json`, draws the figures (L27) into `demo_results/lab4_figures/`, then writes `demo_results/lab4_demo.md` (agent vs rule
table per delivery, best case with search maps, failures). The steps below are the full study.

Findings and what is left: the 2026-11-18 and 2026-11-25 entries in `LOG.md`. Not in git (rebuild or copy into
`data/`): `era5_wind_20211018.nc` and `era5_stokes_20211018.nc` (step L1), and the drifter search
`drifters/gdp_hourly_2018-01-01_2025-01-01.csv` (`scripts/find_drifters.py`, command above).

| # | Step | Command | Writes |
|---|---|---|---|
| L1 | ERA5 wind + Stokes (people run it; CDS key in `~/.cdsapirc`) | `python src/data/pull_era5.py --stokes` | `data/era5_wind_20211018.nc`, `data/era5_stokes_20211018.nc` |
| L2 | Phase A: tune wind/Stokes/spread on early windows, score on late ones (~15 min) | `python src/forecast_eval.py` | `runs/results/forecast/` |
| L3 | Blend case (tuning part of the drifter only) | `python src/make_blend_case.py --case-id oct21 --out runs/blend_cases/oct21` | `runs/blend_cases/oct21/` |
| L4 | Try-everything blend baseline (~25 min) | `python src/blend_baseline.py --case runs/blend_cases/oct21 --out runs/results/blend/baseline` | `decision.json`, `ranking.json` |
| L5 | Blend agent (Claude; see below) | `python scripts/run_blend_agent.py --run-id blend_rep1` | `runs/results/blend/agent/blend_rep1/decision.json`, transcript |
| L6 | Score decisions on the test windows (~3 min per setup) | `python src/blend_score.py --decision baseline=runs/results/blend/baseline/decision.json --decision agent=<decision.json> --out runs/results/blend/<new folder>` | `summary.json`, `test.csv`, `spread.csv` |
| L7 | Forcing ensemble, spread calibrated on tuning windows (~25 min) | `python src/ensemble_eval.py` | `runs/results/ensemble/` |
| L8 | Phase C: one search period, 3 forecasts x 2 planners x 1/3 assets x 12/24 h (~15 min; needs L6 and L7 summaries) | `python src/search_eval.py` | `runs/results/search/` |
| L9 | Phase D data stream: 24 radar deliveries (6 scenarios x 4 periods, mid-stream faults) | `python src/make_loop_cases.py` | `runs/cases_loop/` (+ `mapping.json`, no key) |
| L10 | Scripted decisions on the deliveries (~1.5 min) | `python src/baseline.py --cases-dir runs/cases_loop --results runs/results/baseline_loop --work runs/work/baseline_loop` | `runs/results/baseline_loop/` |
| L11 | Agent decisions on the deliveries (~$5, ~25 min) | `python scripts/run_agent_batch.py --run-id loop_rep1 --cases-dir runs/cases_loop` | `runs/results/agent/loop_rep1/` |
| L12 | Phase D loop: all policies, 4 periods each (~1 min) | `python src/sar_loop.py --agent-runs loop_rep1` | `runs/results/loop/` |

### Lab 4, second half (2026-11-26): repeats, escalation, more drifters, wind vs current error, Leeway
Rebuild first on a new machine: `python src/make_loop_cases.py --out <new folder>` (identical to `runs/cases_loop/`;
copy its case folders in), `python src/baseline.py --cases-dir runs/cases_loop --results runs/results/_replay_baseline_loop
--work runs/work/_replay_baseline_loop` (decisions identical to the committed ones), and rebuild agent repaired files
with `run_demo.replay_agent` (the loop refuses to run when a repaired file is missing).

| # | Step | Command | Writes |
|---|---|---|---|
| L13 | HYCOM + ERA5 wind for 4 more drifter periods (people run it) | `python src/data/pull_fixtures.py --start "2021-11-08 00:00" --end "2021-12-16 00:00" --box 31.5 36.2 -125 -118.7 --out data/hycom_20211108.nc` and `python src/data/pull_era5.py --start "2021-11-08 00:00" --end "2021-12-16 00:00" --box 31.0 36.7 -125.5 -118.2 --out data/era5_wind_20211108.nc`; likewise 2020-01-11..04-01 (HYCOM box 31.5 38.1 -124.9 -118.5, ERA5 31.0 38.6 -125.4 -118.0), 2022-04-15..05-16 (31.5 37.8 -125 -120.3; 31.0 38.3 -125.5 -119.8), 2022-08-24..10-24 (31.5 35.1 -125 -119.9; 31.0 35.6 -125.5 -119.4) | `data/hycom_<date>.nc`, `data/era5_wind_<date>.nc` |
| L14 | Second loop agent run (~$5) | `python scripts/run_agent_batch.py --run-id loop_rep2 --cases-dir runs/cases_loop` | `runs/results/agent/loop_rep2/` |
| L15 | Loop with both agent runs, and with a Leeway person in the water | `python src/sar_loop.py --agent-runs loop_rep1 loop_rep2 --baseline-work runs/work/_replay_baseline_loop --out runs/results/loop_rep12` (add `--leeway --out runs/results/loop_leeway`) | `summary.json`, `periods.csv` |
| L16 | Agent vs rule table, repeat agreement, escalation classes | `python src/agent_value.py --loop runs/results/loop_rep12` | `runs/results/agent_value/`; write-up in `docs/escalation.md` |
| L17 | 24 h forecasts along every drifter in 5 periods: windage 0-3%, no motion, Leeway, radar (October) (~1 h) | `python src/drifter_windows_eval.py --leeway --jobs 6` | `runs/results/drifter_windows/` |
| L18 | Current vs wind error: residual velocity fitted against wind | `python src/error_split.py` | `runs/results/error_split/` |

### Lab 4, core 2 and 3 (2026-11-26): blend recipe in the loop, calibrated spread, IAMSAR vs greedy in the loop; marker tests (2026-11-25)
All loop commands below also take `--agent-runs loop_rep1 --baseline-work runs/work/_replay_baseline_loop`.

| # | Step | Command | Writes |
|---|---|---|---|
| L19 | One blend case per loop scenario, tuned on the drifter's track before that scenario starts | `python src/make_blend_case.py --out runs/blend_cases/loop_S1 --case-id loop_S1 --split "2021-10-23 12:00"` (S2..S6: split at each scenario's `t0` in `runs/cases_loop/mapping.json`; other arguments default, as in L3) | `runs/blend_cases/loop_S<n>/` |
| L20 | Blend recipe per scenario: no-AI grid and Claude (~$0.65 per agent run) | `python src/blend_baseline.py --case runs/blend_cases/loop_S1 --out runs/results/blend/baseline_loop_S1 --run-dir runs/work/blend/baseline_loop_S1` and `python scripts/run_blend_agent.py --run-id blend_loop_S1 --blend-case runs/blend_cases/loop_S1` (each scenario written out; zsh does not split variables) | `runs/results/blend/{baseline_loop_S<n>, agent/blend_loop_S<n>}/decision.json` |
| L21 | Loop with each scenario's blend recipe | `python src/sar_loop.py ... --blend-decisions 'runs/results/blend/agent/blend_loop_{scenario}/decision.json' --out runs/results/loop_blend_agent` (baseline: `.../blend/baseline_loop_{scenario}/...`, `--out runs/results/loop_blend_baseline`) | `summary.json`, `periods.csv` |
| L22 | Linear spread fitted on 2020 + Nov 2021 drifters, tested on 2022 (seconds; reads L17) | `python src/spread_calibration.py` | `runs/results/spread/` |
| L23 | Search study with the linear spread added | `python src/search_eval.py --spread-sigma 0.12 --out runs/results/search_linear` | `runs/results/search_linear/` |
| L24 | Loop with the linear spread, and with the IAMSAR planner | `python src/sar_loop.py ... --spread-sigma 0.12 --out runs/results/loop_linear`; `--planner iamsar --out runs/results/loop_iamsar`; both: `--out runs/results/loop_linear_iamsar` | `summary.json`, `periods.csv` |
| L25 | Marker test, best case: the drifter's own first 3 / 6 h correct its forecast (uses the answer; ~15 min) | `python src/marker_eval.py` | `runs/results/marker/` |
| L26 | Marker test, honest: a different nearby drifter is the marker (Nov-Dec 2021 pairs; needs L13's Nov files) | `python src/pair_marker_eval.py` | `runs/results/pair_marker/` |
| L27 | Lab 4 figures: search maps and two GIFs (per period; hour by hour) for one loop scenario, greedy vs IAMSAR, spread, wind, Lab 3 vs Lab 4 (~20 s; needs the replayed loop decisions from `run_lab4_demo.py`) | `python src/lab4_viz.py` (`--scenario S6`, `--out <folder>`) | `docs/figures/lab4_*.png`, `lab4_search_S6.gif`, `lab4_search_S6_hourly.gif` |

One blend by hand: `python src/blend.py --radar $R --model $M --out runs/work/blend/x.nc --spec '{"method": "edge_taper", "taper_km": 10}'`.
Splitting rule: tuning windows end by `--split` (default 2021-10-23 12:00 UTC), test windows start at or after it.

## Final project (branch claude/final): v2 skill and rule table (core 4), agent judgement inside the loop (core 1)
Frozen v1 pieces are unchanged; v2 lives in new files. Findings: LOG.md, 2026-11-28 entries.

| # | Step | Command | Writes |
|---|---|---|---|
| F1 | Clean radar's own best lag per 72 h window (clean data only) | `python scripts/clean_lag_windows.py` | `runs/results/v2/clean_lag_windows.csv` |
| F2 | Forecast cost of a leftover time offset, -2..+2 h (~10 min) | `python scripts/shift_cost.py` | `runs/results/v2/shift_cost/` |
| F3 | Frozen check on clean 72 h windows (chooses where v2 cases may sit) | `python scripts/clean_check_windows.py` | `runs/results/v2/clean_check_windows.csv` |
| F4 | Fresh v2 cases (24, seed 1208; key outside the repo) | `python src/make_cases_v2.py` | `runs/cases_v2/`, `~/sar_heldout/labels_v2.json` |
| F5 | Rule tables v1 and v2 on them | `python src/baseline.py --cases-dir runs/cases_v2 --results runs/results/v2/baseline_v1 --work runs/work/v2/baseline_v1` and `python src/baseline_v2.py --cases-dir runs/cases_v2 --results runs/results/v2/baseline_v2 --work runs/work/v2/baseline_v2` | decisions |
| F6 | Agent with the v1 and the v2 skill (~$5.70 each) | `python scripts/run_agent_batch.py --run-id v2c_skill1_rep1 --cases-dir runs/cases_v2` (v2 skill: add `--v2`, run id `v2c_skill2_rep1`; repeats `_rep2`) | `runs/results/agent/<run>/` |
| F7 | Score all of them | `python src/score_v2.py --policy baseline_v1=runs/results/v2/baseline_v1:runs/work/v2/baseline_v1 --policy baseline_v2=runs/results/v2/baseline_v2:runs/work/v2/baseline_v2 --agent-runs v2c_skill1_rep1 v2c_skill1_rep2 v2c_skill2_rep1 v2c_skill2_rep2` | `runs/results/v2/scores/` |
| F8 | Fresh loop deliveries (6 scenarios x 4 periods, seed 1209) | `python src/make_loop_cases_v2.py` | `runs/cases_loop_v2/` |
| F9 | Loop rule tables: v1 (names listed: baseline.py globs `case*`) and the v2 loop policy | `python src/baseline.py --cases-dir runs/cases_loop_v2 --results runs/results/v2/baseline_loop_v2 --work runs/work/v2/baseline_loop_v2 --cases L1_p1 L1_p2 ... L6_p4` and `python src/loop_rules_v2.py --cases-dir runs/cases_loop_v2 --results runs/results/v2/loop_rules_v2 --work runs/work/v2/loop_rules_v2` | decisions |
| F10 | Loop agent, period by period (~$6.40 per run) | `python scripts/run_loop_agent.py --run-id loopv2_rep1` (and `loopv2_rep2`) | `runs/results/agent/loopv2_rep<n>/` |
| F11 | The loop with re-forecasting, all policies (~5 min) | `python src/sar_loop_v2.py --cases-dir runs/cases_loop_v2 --baseline runs/results/v2/baseline_loop_v2 --baseline-work runs/work/v2/baseline_loop_v2 --decisions loop_rules_v2=runs/results/v2/loop_rules_v2:runs/work/v2/loop_rules_v2 --decisions agent_loopv2_rep1=runs/results/agent/loopv2_rep1:runs/work/agent/loopv2_rep1 --decisions agent_loopv2_rep2=runs/results/agent/loopv2_rep2:runs/work/agent/loopv2_rep2 --out runs/results/v2/loop_v2` | `runs/results/v2/loop_v2/` |
| F12 | Check: sar_loop_v2 reproduces Lab 4's loop (needs the replayed repairs, as L15) | `python src/sar_loop_v2.py --cases-dir runs/cases_loop --baseline runs/results/baseline_loop --baseline-work runs/work/_replay_baseline_loop --agent-runs loop_rep1 loop_rep2 --out <new folder>` | equal to `runs/results/loop_rep12/periods.csv` |
| F13 | The loop over 30 forecast seeds (~35 min): mean P(found) and paired differences vs perfect and the agent | `python src/sar_loop_v2.py --cases-dir runs/cases_loop_v2 --baseline runs/results/v2/baseline_loop_v2 --baseline-work runs/work/v2/baseline_loop_v2 --decisions loop_rules_v2=runs/results/v2/loop_rules_v2:runs/work/v2/loop_rules_v2 --decisions agent_loopv2_rep1=runs/results/agent/loopv2_rep1:runs/work/agent/loopv2_rep1 --decisions agent_loopv2_rep2=runs/results/agent/loopv2_rep2:runs/work/agent/loopv2_rep2 --seeds 30 --refs perfect agent_loopv2_rep1 --out runs/results/v2/loop_v2_seeds30` | `runs/results/v2/loop_v2_seeds30/` |
| F14 | Second set of loop deliveries (8 scenarios M1-M8, seed 1210, incl. radar outages) and its rule tables | `python src/make_loop_cases_v3.py`, then F9's two commands with `runs/cases_loop_v3`, `baseline_loop_v3`, `loop_rules_v3` (case names M1_p1 ... M8_p4) | `runs/cases_loop_v3/`, `runs/results/v2/{baseline_loop_v3, loop_rules_v3}` |
| F15 | Loop agent on it, and the loop over 30 seeds (~45 min) | `python scripts/run_loop_agent.py --run-id loopv3_rep1 --cases-dir runs/cases_loop_v3` (and `loopv3_rep2`); then F13's command with `runs/cases_loop_v3`, the v3 decision folders and `--out runs/results/v2/loop_v3_seeds30` | `runs/results/agent/loopv3_rep<n>/`, `runs/results/v2/loop_v3_seeds30/` |
| F16 | Both sets in one summary (14 scenarios) | `python src/loop_combine.py --runs runs/results/v2/loop_v2_seeds30 runs/results/v2/loop_v3_seeds30 --rename agent_loopv2_rep1=agent_rep1 agent_loopv2_rep2=agent_rep2 agent_loopv3_rep1=agent_rep1 agent_loopv3_rep2=agent_rep2 --out runs/results/v2/loop_all_seeds30` | `runs/results/v2/loop_all_seeds30/` |
| F17 | Spread: constant vs disagreement-dependent, fitted on October tuning windows, judged on test windows (~15 min); then the loop with it (~25 min per set at 10 seeds) | `python src/spread_v2.py --search`; then F13's command with `--spread constant --seeds 10` (and the v3 set) `--out runs/results/v2/loop_v2_spread_const` | `runs/results/spread_v2/`, `runs/results/v2/loop_v{2,3}_spread_const/` |
| F18 | The whole final project in one command (~25 min; `--seeds 30` ~90 min; both loop sets): regenerate cases, rerun rule tables, rebuild the agents' repaired files from their repair logs, rescore, rerun the loop and check each step against the committed results; figures | `python src/run_final_demo.py` | `demo_results/final_demo.md`, `final_figures/`, `final_sim/`, `final_loop/`, `final_run_log.txt` |
| F19 | Visual simulation: before us (radar as delivered + IAMSAR square), rule table + highest-odds plan, loop agent + highest-odds plan; maps, hour-by-hour GIFs and currents for M7, M5, L3, and forcing x planner over all 14 scenarios (~15 min at 3 seeds; F18 runs it) | `python src/final_sim_viz.py` (`--seeds`, `--showcase`) | `demo_results/final_sim/` |
| F20 | Second drifter (2026): frozen check on clean 6 km radar vs ESPC, then 24 h forecasts (no motion, model only, clean radar blended with the model; windage 0/1/3%) vs buoy 7810689 (~15 min; needs the data/ files listed in docs/data_sources.md, "Second drifter, 2026") | `python scripts/clean_check_windows.py --radar data/hfr6_20261017.nc --model data/espc_20261017.nc --first-end "2026-10-20 00:00" --last-end "2026-11-28 00:00" --every 6 --out runs/results/y2026/clean_check_windows.csv`; `python src/forecast_2026.py` | `runs/results/y2026/` |
| F21 | Web dashboard "Maritime Search and Rescue Analytics": replay any of the 39 loop scenarios step by step, numbered by start time within each region: CA1-CA14 (October 2021; L1-L6, M1-M8), NY1-NY8 (New York 2026; N1-N8), DE1-DE7 (Delmarva 2026; D1, D2, D4-D8; D3 left out like the loop, a drifter-feed gap), ME1-ME10 (Mendocino 2026, one series for both drifters: ME1-ME4 September, S1-S4; ME5-ME10 November, V1-V6). Per period: flowchart with the running step highlighted, the agent's tool calls from its transcript, radar / model / wind as delivered, the radar the agent handed on and the forcing given to OpenDrift, then the drift and search for no QC (radar as delivered), the v2 loop rule table and the loop agent (repeat 1 of each region) side by side, and the search over time. "Show real drifter" adds the drifter, forecast-centre miss (km), the clean radar and the fault. LLM-free (replays saved decisions, seed 0, greedy plan; every scenario checked against the 30-seed periods.csv); ~1 min per region with the blend caches, longer on a new machine; needs the rebuilt repairs (F18, final demo steps 7-10) and the data/ files in docs/data_sources.md | `python src/dashboard_build.py` (`--region oct2021`, `ny2026`, `delmarva2026`, `mendosep2026` (ME1-ME4), `mendonov2026` (ME5-ME10); `--scenarios M5 N3`), then open `demo_results/dashboard/index.html` (or `python -m http.server 8765 --directory demo_results/dashboard`) | `demo_results/dashboard/index.html`, `data/<S>.js` (~5 MB each, gitignored) |
| F22 | New York 2026 (buoy 7810651, 6 km radar `ucsdHfrE6`, ESPC-D-V02; data/ files in docs/data_sources.md, "Third drifter"): frozen check on clean radar, then 24 h forecasts vs the drifter with 0/1/3% wind (~20 min each) | `python scripts/clean_check_windows.py --radar data/hfr6_ny.nc --model data/espc_ny.nc --first-end "2026-09-26 00:00" --last-end "2026-12-02 00:00" --every 6 --out runs/results/y2026_ny/clean_check_6km.csv`; `python src/forecast_2026.py --radar data/hfr6_ny.nc --model data/espc_ny.nc --wind data/era5_wind_ny.nc --drifters data/drifters/drifter_7810651_2026.csv --id 7810651 --start "2026-09-23 00:00" --end "2026-11-28 00:00" --stretch "2026-09-23 00:00" "2026-11-28 00:00" --windage 0 0.01 0.03 --work runs/work/y2026_ny --out runs/results/y2026_ny/forecast_6km_wind` | `runs/results/y2026_ny/` |
| F23 | New York loop deliveries N1-N8 (seed 1211; every delivery ends where the clean window passes F22's check), then both rule tables | `python src/make_loop_cases_ny.py`; `python src/baseline.py --cases-dir runs/cases_loop_ny --results runs/results/ny/baseline_loop_ny --work runs/work/ny/baseline_loop_ny --cases N1_p1 ... N8_p4`; `python src/loop_rules_v2.py --cases-dir runs/cases_loop_ny --results runs/results/ny/loop_rules_ny --work runs/work/ny/loop_rules_ny` | `runs/cases_loop_ny/` (radar files gitignored), `runs/results/ny/` |
| F24 | Loop agent on New York, two repeats (Claude; $8.12 and $7.98) | `python scripts/run_loop_agent.py --run-id loopny_rep1 --cases-dir runs/cases_loop_ny` (then `loopny_rep2`) | `runs/results/agent/loopny_rep*`, `runs/work/agent/loopny_rep*`, `eval/` |
| F25 | New York search loop, 30 seeds, all policies (~1 h); then the before / rule table / agent figures (`--seeds 3`) | `python src/sar_loop_v2.py --cases-dir runs/cases_loop_ny --clean data/hfr6_ny.nc --model data/espc_ny.nc --drifters data/drifters/drifter_7810651_2026.csv --drifter-id 7810651 --track "2026-09-23 00:00" "2026-12-02 00:00" --baseline runs/results/ny/baseline_loop_ny --baseline-work runs/work/ny/baseline_loop_ny --decisions loop_rules_ny=runs/results/ny/loop_rules_ny:runs/work/ny/loop_rules_ny --decisions agent_loopny_rep1=runs/results/agent/loopny_rep1:runs/work/agent/loopny_rep1 --decisions agent_loopny_rep2=runs/results/agent/loopny_rep2:runs/work/agent/loopny_rep2 --work runs/work/ny/loop --seeds 30 --refs perfect agent_loopny_rep1 --out runs/results/ny/loop_all_seeds30`; `python src/final_sim_viz.py --region ny2026 --out demo_results/final_sim_ny --work runs/work/ny/loop --seeds 3` | `runs/results/ny/loop_all_seeds30/`, `demo_results/final_sim_ny/` |
| F26 | Three more 2026 drifters (Delmarva 7810640, Mendocino 7810648 and 7810647; data/ files in docs/data_sources.md, "Three more drifters"): frozen check on clean radar, then 24 h forecasts with 0/1/3% wind (example: Delmarva; `mendo_sep` and `mendo_nov` the same with their dates, see LOG.md 2026-12-03) | `python scripts/clean_check_windows.py --radar data/hfr6_delmarva.nc --model data/espc_delmarva.nc --first-end "2026-09-05 18:00" --last-end "2026-09-25 00:00" --every 6 --out runs/results/extra/clean_check_delmarva.csv`; `python src/forecast_2026.py --radar data/hfr6_delmarva.nc --model data/espc_delmarva.nc --wind data/era5_wind_delmarva.nc --drifters data/drifters/drifter_7810640_2026.csv --id 7810640 --start "2026-09-03 00:00" --end "2026-09-24 00:00" --stretch "2026-09-03 00:00" "2026-09-23 12:00" --windage 0 0.01 0.03 --work runs/work/extra_delmarva --out runs/results/extra/forecast_delmarva` | `runs/results/extra/` |
| F27 | Their loop deliveries (D1-D8, S1-S4, V1-V6), both rule tables, two loop-agent runs each (Claude; $39.41 in all), the 30-seed loop (Delmarva without D3: `--scenarios D1 D2 D4 D5 D6 D7 D8`) and the figures (example: Delmarva) | `python src/make_loop_cases_extra.py --region delmarva`; `python src/baseline.py --cases-dir runs/cases_loop_delmarva --results runs/results/extra/delmarva/baseline_loop --work runs/work/extra/delmarva/baseline_loop --cases D1_p1 ... D8_p4`; `python src/loop_rules_v2.py --cases-dir runs/cases_loop_delmarva --results runs/results/extra/delmarva/loop_rules --work runs/work/extra/delmarva/loop_rules`; `python scripts/run_loop_agent.py --run-id loopde_rep1 --cases-dir runs/cases_loop_delmarva` (and `loopde_rep2`; Mendocino: `loopms_*`, `loopmn_*`); `python src/sar_loop_v2.py --cases-dir runs/cases_loop_delmarva --clean data/hfr6_delmarva.nc --model data/espc_delmarva.nc --drifters data/drifters/drifter_7810640_2026.csv --drifter-id 7810640 --track "2026-09-02 00:00" "2026-09-24 00:00" --baseline runs/results/extra/delmarva/baseline_loop --baseline-work runs/work/extra/delmarva/baseline_loop --decisions loop_rules=runs/results/extra/delmarva/loop_rules:runs/work/extra/delmarva/loop_rules --decisions agent_loopde_rep1=runs/results/agent/loopde_rep1:runs/work/agent/loopde_rep1 --decisions agent_loopde_rep2=runs/results/agent/loopde_rep2:runs/work/agent/loopde_rep2 --work runs/work/extra/delmarva/loop --seeds 30 --refs perfect agent_loopde_rep1 --scenarios D1 D2 D4 D5 D6 D7 D8 --out runs/results/extra/delmarva/loop_all_seeds30`; `python src/final_sim_viz.py --region delmarva2026 --out demo_results/final_sim_delmarva --work runs/work/extra/delmarva/loop --seeds 3` | `runs/cases_loop_<drifter>/`, `runs/results/extra/<drifter>/`, `demo_results/final_sim_<drifter>/` |

The agents' repaired radar files are gitignored, as in Lab 4: F18 rebuilds them from each run's repairs.json with the
frozen tool (run it before F7 and F11 on a new machine).

## Rules that keep the evaluation honest
- **Keys stay outside the repo** (`~/sar_heldout/`). The agent cannot read them; `run_demo` and the workspace builder
  refuse to run if `heldout/` holds anything.
- **Commit before an agent run.** The workspace builder refuses uncommitted changes to the files it copies, so every
  run is tied to a commit; the receipt is in `eval/workspaces/<run-id>.json`.
- **Frozen pieces:** `forcing_tools.py` (SHA in LOG.md), `configs/thresholds.yaml`, and `baseline.py` (committed before
  any agent result was scored).
- **One run id, one run.** Folders are never overwritten; pick a new `--run-id`.
- **Blend runs never see the drifter's test period.** The blend case holds only positions up to the split, the tool
  refuses a case that runs past it, and only `blend_score.py` reads the full track.

## Troubleshooting
| Symptom | Fix |
|---|---|
| Skill or `forcing_tools.py` denied in an agent run | the batch passes `--settings .claude/settings.json`; add it if running `claude -p` by hand |
| "allowlisted files have uncommitted changes" | commit, then rerun |
| "heldout/ ... is not empty" | move the key to `~/sar_heldout/` |
| "already exists; not overwriting" | use a new run id or output folder |
| "`python` is not the repository's .venv" | `source .venv/bin/activate` |
| `mkdir ... && python ...` denied in a transcript | harmless; the agent retries without `mkdir` |
