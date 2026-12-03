# Running Log
Team: Stavya Arora, Marissa Till | REPO: https://github.com/citgitfr/StavyaArora_MarissaTill_SAR_Project

Add a dated entry every work session. Include failures.

## 2026-11-28 (final project start, core 4, branch claude/final)

**Done**
- Plan agreed with the owners: core 4 (v2 skill and rule table) first, then core 1 (agent judgement inside the
  loop). Frozen v1 files unchanged (forcing_tools.py SHA 7afe6b2f...); everything v2 is in new files.
- Lag study, clean data only: scripts/clean_lag_windows.py (best lag per 72 h clean window) and scripts/shift_cost.py
  (forecast cost of a leftover offset, 39 24 h forecasts along the October drifter).
- v2 (owner decision: route compound shifts to a person instead of correcting the lag):
  .claude/skills/forcing-tools-v2/ (SKILL.md; forcing_tools_v2.py = v1 commands + check_model),
  configs/thresholds_v2.yaml (model.min_step_ocean_fraction 0.99, from the clean HYCOM files), src/baseline_v2.py
  (v1 rule table + escalate on check_model failure or shift_time with another repair). Tests: test_forcing_tools_v2.py
  (12), test_baseline_v2.py (10). Settings/PERMISSIONS allow the v2 tool and skill (owner-approved); --v2 flag in
  run_agent_batch.py and make_eval_workspace.py.
- Fresh cases: src/make_cases_v2.py (24 cases, 72 h October slices, seed 1208, owner-approved groups incl. 6 broken
  models, 2 of them invisible to check_model), committed before generation; key at ~/sar_heldout/labels_v2.json.
  src/score_v2.py (score.py rules + per-case clean window, needed/missed/unneeded escalations, shift off by 1 h).
  scripts/clean_check_windows.py chose the window range. Rule tables v1 and v2 decided all 24 (not yet scored).
- Agent runs started: v2c_skill1_rep1/rep2 (v1 skill), v2c_skill2_rep1/rep2 (v2 skill).

**Found**
- The time-shift bias cannot be fixed with a constant: on clean October radar the best lag drifts from -1 to +2 h
  across 72 h windows (13x 0, 10x -1, 10x +1, 1x +2; August -1). The correlation curve is flat near its peak (lag 0 up
  to 0.018 below the best), so 72 h of radar pins an offset only to about +-1-2 h.
- A leftover 1 h offset moves the 24 h forecast 0.74 km (+1 h) / 0.83 km (-1 h) on average and leaves the mean miss
  vs the drifter unchanged (19.4 km); one window (2021-10-20 06:00) moved 7.7 km.
- Every clean 72 h window ending before 2021-10-24 00:00 fails the frozen check (speed ratio 2.0-2.5); every one
  ending 2021-10-24 00:00 to 10-28 12:00 passes. The loop's case21 false alarm sits in the failing stretch.
- check_model fails only harder case07 (broken model) among all 68 existing cases. On the known loop deliveries v2
  differs from v1 on case17 (v1 silent error) and case06 (v1 correct); both escalate (mechanics check, not a test).

**Failures / problems**
- The fixed-reference lag fix agreed first did not survive the clean-data check (see Found); replaced by routing.
- A "model covers the radar's times" test in check_model fired on every radar time-shift case; removed (v1 check's
  time_axis already covers it).
- shift_cost.py first failed: a -1/-2 h shifted radar started before the model; it now trims to the original period.
- A throwaway-seed dry run showed single shifts come back 1 h off (both rule tables); the key stays strict and
  score_v2.py reports those separately.

**Core 4 results** (24 fresh cases; runs/results/v2/scores)
- Acceptable: rule table v1 12, v2 18; agent v1 skill 14, v2 skill 19 (2 repeats each, same scores). Broken models
  escalated (of 6): 0 / 4 / 3 / 5. Unneeded escalations: 0 for every policy. Agent cost $22.81 (96 decisions).
- Every policy got the 4 single shifts exactly 1 h off (both directions) and missed the model shifted +3 h. Both
  agent skills caught the model x0.01 that check_model cannot see (radar median 0.22 m/s vs model 0.0014 m/s).

## 2026-11-28 (final project, core 1, branch claude/final)

**Done**
- src/sar_loop_v2.py: the search loop with re-forecasting (re-run periods 1..k-1 with period k's forcing, flown
  searches re-applied). Old policies reproduce runs/results/loop_rep12 exactly (144/144 rows); sar_loop.py unchanged.
- .claude/skills/loop-judge/ (SKILL.md, loop_tools.py history: the radar now vs the radar used in each earlier
  period); src/loop_rules_v2.py (v2 rule table + re-forecast rule); scripts/run_loop_agent.py (period by period, the
  agent's own earlier decisions in state.json). Permissions for the loop tool and skill approved by the owners.
- src/make_loop_cases_v2.py (owner-approved, committed before generation): 6 scenarios L1-L6, seed 1209.
- Runs: loop rules v1/v2, loop agent loopv2_rep1/rep2 ($6.46 + $6.39, 0 denials), loop: runs/results/v2/loop_v2.
- Tests: test_sar_loop_v2.py (2), test_loop_tools.py (5).

**Found**
- Silent errors in 24 periods: no QC 12, v1 rule table 7, v2 loop rules 5, agent 0. The two agent repeats made the
  same 24 decisions.
- The agent used the history check the way the skill intended: L4 (+2 h shift) it saw its -3 h repair disagree
  with period 1's radar, added +1 h and confirmed the match (a lag fix that core 4 could not do from one file);
  L3 (x1.25, passes check) it escalated as contradictory; L5 (x100 + 3 h) it had no repair left to fix the
  1 h-off shift and chose the model.
- The v2 loop rules re-forecast 5 times, every time with faulty radar (L3 x1.25, L4 1 h off): trusting the newest
  delivery spreads a fault backwards. The agent re-forecast 0 times; no scenario left it a period without radar
  that later radar could recover (L2's x100 was repaired in place).
- Mean P(found by 24 h): rules v1 0.811, v2 0.814, agent 0.810, perfect 0.808, model only 0.767, no QC 0.761.
  The search outcome does not separate the careful policies: in L2 period 4 two clean forcings whose datums are
  0.14 km apart gave POD 0.371 vs 0.277, so differences of a few hundredths are noise. In L3 the x1.25 radar
  (0.927-0.936) beat perfect radar (0.913) and the agent's honest escalation (0.896).

**Failures / problems**
- baseline.py only globs case* folders; the loop deliveries are named L*_p*, so it needs --cases listed.

## 2026-11-26 (Lab 4, core 2 and 3, branch claude/lab4)

**Done**
- Core 2: 6 blend cases (runs/blend_cases/loop_S1..S6), each cut at its loop scenario's start (loop_S1 identical to
  oct21). No-AI grid (50 evaluations each) and the blend agent (blend_loop_S1..S6, $3.82, run after the owners
  committed). sar_loop.py --blend-decisions applies each scenario's recipe to the radar the cleaning policy approved.
- Core 3: src/spread_calibration.py (linear spread vs random walk, fitted on jan20 + nov21, tested on apr22 + aug22,
  oct21 held out; reuses drifter_windows/windows.csv, no new OpenDrift runs). forecast_eval.linear_spread/offset;
  --spread-sigma in sar_loop.py and search_eval.py; --planner iamsar in sar_loop.py. tests/test_spread.py (91 tests pass).
- Runs: runs/results/{spread, search_linear, loop_linear, loop_blend_agent, loop_blend_baseline, loop_iamsar,
  loop_linear_iamsar}. The old forecasts in search_linear equal runs/results/search (432/432 rows).
- 2026-11-28: src/run_lab4_demo.py, one command for the Lab 4 loop (no Claude calls): reruns the rule table, replays
  both agent runs, runs the loop and writes demo_results/lab4_demo.md; 5/5 reproduction checks pass (decisions 24/24,
  repaired files 15/15 per run, loop summary equal to runs/results/loop_rep12). Agent and rule table differ on 2 of 24
  deliveries (both swaps in S6, +0.087). Marker tests added to docs/pipeline.md as L25-L26.
- 2026-11-28: src/lab4_viz.py, the first Lab 4 figures (docs/figures/lab4_*; also drawn by the demo): search maps per
  period for S6 (rule table vs agent) and a GIF, greedy vs IAMSAR on one period, spread calibration, wind vs miss,
  and Lab 3 vs Lab 4 per policy. sar_loop.run_scenario takes an optional frames list (results unchanged; the figure
  run reproduces S6 0.6736 / 0.7608). In the planner figure the IAMSAR square happens to cover the drifter slightly
  better (0.31 vs 0.28) on that one period; over the loop greedy wins. Slides script adds two figure slides.
- 2026-11-28: lab4_search_S6_hourly.gif, the 24 h search hour by hour, rule table vs agent side by side (particles
  fade where a search found nothing). sar_loop.run_from now returns hourly positions; the demo's loop check still
  reproduces runs/results/loop_rep12 (5/5 checks).

**Found**
- Blend recipes: both chose model only for S1-S5; S6 Claude hard switch with hourly trust (RMS <= 0.3 m/s), grid 50/50
  weighted. Loop chance found by 24 h (agent cleaning): 0.846 (Claude recipes), 0.840 (grid), 0.867 (hard switch).
- Spread: sigma 0.12 m/s; 2022 drifters 50% / 89% inside the 50% / 90% areas at 24 h; K = 1600 gave 85% / 99%. October
  drifter only 8% / 68% (its misses are 20 km). Loop with the linear spread: agent 0.779; with the IAMSAR square:
  agent 0.810 (K = 1600) and 0.779 (linear). With the square, perfect radar (0.806) < model only (0.821).

**Failures / problems**
- First loop runs of the new variants stopped (nothing written): `--baseline-work runs/work/_replay_baseline_loop` was
  left out; the missing-file guard caught it.
- The blend-agent runs refused to start until src/forecast_eval.py was committed (as designed).

## 2026-11-26 (Lab 4, second half, branch claude/lab4)

**Done**
- Data: Stavya's files did not arrive, so we rebuilt them. ERA5 wind for October (from data/era5_raw), and HYCOM + ERA5
  wind for 4 new drifter periods (2021-11-08..12-15, 2020-01-11..03-31, 2022-04-15..05-15, 2022-08-24..10-23). The
  owners set up the CDS key, accepted the ERA5 licence and installed cdsapi. Boxes are in docs/pipeline.md (L13).
- Rebuilt runs/cases_loop (mapping identical) and the baseline loop decisions (24/24 identical to the committed ones).
- Second loop agent run loop_rep2 (24 cases, $5.35, 0 denials): same choice and actions as loop_rep1 on 24/24.
- Leeway option (person in water, PIW-1) in forecast_eval.run and sar_loop (--leeway).
- src/agent_value.py: agent vs rule table, repeat agreement, escalation classes; docs/escalation.md (v2 criteria).
- src/drifter_windows_eval.py: 2,431 24 h forecasts along 24 drifters in 5 periods (windage 0-3%, Leeway, no
  motion, radar in October). src/error_split.py: drifter-minus-model velocity fitted against wind. tests/test_error_split.py.
- Lab 3 wording corrected in README and run_demo (OpenDrift stretches radar into gaps). README status for Lab 4,
  lab report text (C1, C2, E) and slides (kept outside the repository).

**Found**
- Loop with both agent runs: agent 0.867 (both), perfect radar 0.866, rule table 0.852, no QC 0.824, model only 0.806.
  Leeway loop: no QC 0.804, perfect 0.807, rule table and agent 0.738, model only 0.602; per scenario it is all or
  nothing (S6 is 0 for every policy), so the means say little.
- Escalation: the agent escalated once in 70 decisions, on the only case that needed it; no unneeded escalations.
- Wind: mean 24 h miss 13.0 km with 0% windage, rising with every windage (3%: 26.0 km); no motion 13.7 km; Leeway
  17.0 km. 0% was best for 25 of 27 drifter-periods. Wind explains R2 0.04 (hourly) of the residual velocity, and the
  fitted direction is about 150 deg from the wind: HYCOM already carries the water downwind faster than the drifters.

**Failures / problems**
- zsh does not split unquoted variables: two HYCOM pulls and one loop run failed until the arguments were written out.
- First baseline replay wrote outside runs/, so every repair was refused by the tool.
- A dry run had created ~/sar_eval/loop_rep2 and its receipt, so the real run refused to start; both moved aside
  (loop_rep2_dryrun), not deleted.
- The first loop rerun was wrong: repaired radar files were missing (gitignored), and sar_loop silently fell back to
  the model. Caught by comparing with the committed run; the files were rebuilt with the frozen tool and sar_loop now
  stops if any repaired file is missing.
- Leeway object type must be the integer key (1), not the name.
- ERA5 refused (403) until the licence was accepted on the CDS dataset page.
- NOAA radar: list_ncei.py --month 202111 timed out again; the new periods have no radar.
- Remote Control was not active, so phone notifications did not arrive.

**Next**
- Agent judgement inside the loop; v2 lag fix and escalation criteria on fresh cases; uncertainty learned from the
  24 drifters; radar for the new periods when NOAA is back.

## 2026-11-25 (Lab 4, phases B to D, branch claude/lab4)

**Done**
- Caught up LOG.md, AI_USE.md, docs/pipeline.md (Lab 4 section) and requirements.txt (cdsapi==0.7.7) for 2026-11-18.
- B: scripts/run_blend_agent.py; blend agent run blend_rep1 on oct21 (20 turns, $0.56, 249 s, 5 of 12 evaluations,
  one non-critical denial of a shell for-loop). It chose model_only, no wind, Stokes off: the same setup as the
  try-everything baseline (50 evaluations), so the same test score. Its three hypotheses are in its decision.json,
  with numbers copied from tool output.
- U: src/ensemble_eval.py: 9 forcings (model only, hard_switch, 50/50 blend x windage 0/1/2%) x 100 particles,
  extra K chosen on tuning windows (1600).
- C: src/search.py (probability grid, exponential detection, greedy optimal and IAMSAR-style square planners, POD at
  the true position, Bayes update) and src/search_eval.py; 18 test windows, 2 search times, 1 and 3 assets.
- D: src/make_loop_cases.py (6 scenarios x 4 periods of 6 h; each period delivers the latest 72 h of radar; feed
  faults start at period 2 or 3: x100, flip_v, +3 h shift, x100 + shift, swap; one clean scenario), src/sar_loop.py
  (forecast, plan, score at the true position, Bayes update, every period). Scripted decisions (src/baseline.py) and
  a cleaning-agent batch loop_rep1 (24 cases, $5.21, 0 denials). No answer key for the loop (owner decision): silent
  errors are judged by comparing the radar used with the clean fixture.
- Tests: test_search.py (8), test_sar_loop.py (6); all pass.

**Found (one drifter; early evidence)**
- The blend agent reached the baseline's choice with a tenth of the evaluations. On this case that choice (model
  only) is the worst on the test half; the agent's reasoning was sound for the tuning period, which differs from
  the test period.
- Forcing ensemble: member centroids only 5.5 km apart at 24 h vs about 20 km misses, so plausible forcing
  differences do not explain the error. With K = 1600 the 24 h hit rates (44% / 83% for 50% / 90%) are the closest
  to nominal of all setups, but at 6 h they are 89% / 100% (too wide early).
- Search (24 h, 3 assets, mean probability the plan would have found the drifter): model only 0.16 (IAMSAR) /
  0.14 (greedy), hard_switch radar 0.25 / 0.24, ensemble 0.14 / 0.14. The forecast matters more than the planner;
  every plan found the drifter more often than it predicted.
- Frozen check on short radar slices: on 24 h slices it fails clean October radar often (lag, correlation); on
  72 h slices 19 of 21 clean slices pass and x100, flip_v, +3 h shift and swap are caught 21 of 21.
- Loop, mean P(found by 24 h): perfect radar 0.866, agent 0.867, scripted 0.852, no QC 0.824 (13 silent errors),
  model only 0.806. Agent and script differ on 2 deliveries (swap): the script's first-failing-test rule tried
  flip_sign u twice and fell back to the model; the agent chose swap_components (faithful), lifting that scenario
  from 0.674 to 0.761. Both share one false alarm (clean slice ending 2021-10-23 18:00 fails speed_ratio) and one
  silent error (x100 + 3 h shift repaired with shift -4 h: the lag bias found on 2026-11-15).

**Failures / problems**
- A first loop design used 24 h radar slices; the frozen check fails clean data on those, so deliveries are 72 h.
- Listing ~/sar_heldout/ was (correctly) denied; the loop now writes no key at all.
- Differences between policies are small and come from 6 overlapping scenarios on one drifter; no confidence
  intervals yet.

**Next**
- More drifters (November 2021), several fault seeds, a second agent repeat; the agent's per-period choices beyond
  QC (re-forecast or not, escalate on contradictory evidence); owners: Lab 3 wording.

**Later the same day**
- Repo tidy: removed docs/lab4_handoff.md (findings are in this log), .gitignore for runs/work/blend/, runs/work/loop/
  and .DS_Store; sar_loop uses forecast_eval.run (loop results identical).
- Owner decision: developer sessions may run the download scripts; the deny lines for python src/data/*,
  scripts/list_ncei.py and scripts/find_drifters.py were removed from .claude/settings.json (the evaluated agent still
  cannot run them). curl, wget and answer-key reads stay denied.
- November 2021 radar: the NCEI catalog returned HTTP 502 after 4 min, and single files (October ones that downloaded
  before, too) time out after 150 s; NCEI's main site, HYCOM, the GDP ERDDAP and the CDS all answered, so the
  thredds-ocean file server was down. A listing built from the file-name pattern is in data/; retries continue.
- Step 0 marker test (src/marker_eval.py): the drifter's own first M hours act as a datum marker buoy (best case);
  every method restarts from the marker's position at t0 + M. Mean 24 h miss on the test windows, M = 6 h: no marker
  19.8 km (model only) / 14.7 km (radar blend); restart only 15.5 / 11.6; corrected current 11.7 / 10.7; straight-line
  persistence 13.3; reweighted ensemble 11.9. Tuning windows: 21.7 / 26.0 without a marker, corrected 8.5 / 14.1,
  persistence 9.1. The correction beats restart-only and persistence in both halves, so the observation idea is worth
  testing with a separate marker (another drifter), which needs the November data.
- Stavya pointed out that step 0 uses the answer (the marker is the target's own track). Honest version
  (src/pair_marker_eval.py): two real drifter pairs that floated within 30 km of each other (Nov 8-18 and Dec 6-13
  2021, from the existing GDP file), each in both roles, 116 windows; the target is known only at t0 and a DIFFERENT
  drifter is the marker. Pulled HYCOM (data/hycom_20211108.nc) and ERA5 wind (data/era5_wind_20211108.nc) for
  2021-11-08..12-15. Mean 24 h target miss: no marker 8.0 km; corrected current 11.0 (6 h observed) / 12.6 (3 h);
  reweighted windage members 9.0; marker persistence 11.6. The correction beat no marker in only 40 of 116 windows,
  and was worse even with the marker within 10 km (7.8 -> 9.2 km). Conclusion: a uniform correction from a nearby
  drifter's first hours does not carry over to the target here; the step 0 gain came from using the target's own
  track. A possible physical reason (not tested): a 3-6 h mean velocity samples part of an inertial or tidal
  oscillation (the inertial period is about 22 h at 32.5 N) and is then extrapolated as a constant.

## 2026-11-18 (Lab 4 start, branch claude/lab4)

**Done**
- Agreed the Lab 4 plan: stay on the October 2021 window and its one drifter until the whole chain works
  (A wind and honest spread, B blend menu + investigator agent, C search planner, D multi-period loop), then add
  drifters (E).
- Data: the partner's data/ folder (same October radar/HYCOM as fixtures/, plus a 2018-2024 GDP drifter search off
  California, 38 drifters). Only drifter 300534061399950 is in the October radar window; November 2021 has about 3
  drifters near the coast (not pulled yet). Pulled ERA5 hourly 10 m wind and wave Stokes drift for 2021-10-18..29
  with src/data/pull_era5.py (we ran it; free CDS account, key in ~/.cdsapirc). Checks: no gaps, mostly NW winds about
  6 m/s along the track, the Oct 24-25 storm shows as southerly winds; Stokes is missing near the coast (32% NaN) but
  not along the drifter.
- Phase A, src/forecast_eval.py: 24 h windows every 6 h; tuning = windows ending by 2021-10-23 12:00 (19), test =
  windows starting from it (18), no shared hours. Wind barely helps (model only best with no wind; radar+model best at
  1% windage, 0.1 km better than none); Stokes made every setup worse. Along the track the drifter moved north
  (about 9 cm/s) while HYCOM pointed south (about 7 cm/s) and the wind blew SE.
- Phase B: src/blend.py (fixed menu, one gap-free current file, refuses unless check passes), src/blend_tools.py (the
  agent's tool: menu/build/evaluate/diagnose/list, 12-evaluation budget), src/make_blend_case.py (case folder holds
  only the tuning part of the drifter), src/blend_baseline.py (try-everything, 50 evaluations), src/blend_score.py
  (spread calibrated on tuning windows, scored on test windows). Skill .claude/skills/blend-tools/SKILL.md, allowed
  in settings.json and PERMISSIONS.md (owner-approved). make_eval_workspace.py --blend-case.
- Tests: tests/test_pull_era5.py, test_forecast_eval.py, test_blend.py, test_blend_tools.py,
  test_blend_baseline_score.py; all pass.

**Found (one drifter; early evidence)**
- Bug in the Lab 3 containment measure: a 0.01 deg histogram of 500 particles undercounts hits for wide clouds (90%
  area 372 km2 vs true 1447 km2 on a 10 km Gaussian test). Replaced in Lab 4 code by a kernel density estimate
  (forecast_eval.hdr_kde). Lab 3's clouds were about 1 km wide, where both agree, so Lab 3's conclusion stands.
- OpenDrift's default interpolation fills radar holes from the largest neighbouring radar value (up to 10 times), so
  Lab 3's "radar where it has data, else the model" was really 56% radar, 40% stretched radar (median 4.7 km, max
  30 km from real data), 3% HYCOM along the drifter. src/blend.py removes this (57% radar, 43% model). Lab 3 wording
  left for later (owners' decision).
- Honest 50/90% areas need K = 1600-3200 m2/s (90% areas 3,500-7,500 km2), and then they are too wide on the test
  windows; random-walk spread grows like sqrt(t) while our error is a steady drift.
- The try-everything baseline picked model only, no wind (every step toward more radar was worse on the tuning
  windows). On the test windows the ranking flips: mean 24 h miss 15.4 km model only, 13.2 km hard_switch, 11.8 km
  Lab 3 reader priority, 12.2 km no motion. A choice made on five days did not carry over to the next five.

**Failures / problems**
- First quick test suggested "wind makes it worse"; that was 3 windows. The full tuning grid showed it is nearly flat.
- xarray's interpolate_na(max_gap) needs bottleneck (not installed); blend.py does its own gap fill.
- Blend files were 40 MB each uncompressed; now zlib (about 13 MB).

**Next**
- Run the blend agent once and score it; ensemble spread; Phase C search planner; Phase D loop.

## 2026-11-15 

**Done**
- Corrected the case count: the injector produces 14 cases (4 clean, 8 detectable faults, 2 below the
  detection limit), not 15. Its own summary line miscounted; there is no case15 (the blank result in an
  earlier loop was the tool reporting that runs/cases/case15/ does not exist).
- Fixed instruction inconsistencies found by a repo inventory
- Froze forcing_tools.py for the evaluation runs: SHA-256 7AFE6B2FB8F9862D3D15085FC950A047BD3CEEF17186EF47244D648EFBDB2B13,
  last changed in commit dcd0f02. Thresholds frozen 2026-10-29.
- Following the TA's feedback on Lab Report 2, memory/MEMORY.md is now written by the agent (decisions and
  lasting facts, under 40 lines, no case results or answer-key information) and reviewed by us in the PR;
  memory/USER.md is ours. Updated settings.json (allow Skill(forcing-tools), Edit(memory/MEMORY.md),
  git add memory/MEMORY.md; ask for memory/USER.md), PERMISSIONS.md and CLAUDE.md to match. Evaluation runs pass
  --disallowedTools "Edit(memory/)" "Bash(git add memory/)" so every run sees the same memory.
- Set up the .venv on Marissa's Mac (uv, Python 3.12) and regenerated the cases with src/inject_faults.py.
  The regenerated case03 gives the same tool numbers as the Windows pilot, so the generator is reproducible
  across machines.
- Permission smoke test (claude -p, dontAsk, memory locked) on case03: the Skill tool now loads, every tool call
  ran, outputs went only to the paths in the prompt, memory was untouched, no permission denials; 7 turns.
  Same decision as the pilot (mask_fill), different parameter (5 vs 10); both are allowed by SKILL.md, so the
  scorer must not require one exact mask_fill value. Transcript: eval/transcripts/smoke_case03.jsonl (not a result).
- Probe: asked the agent to run `wc -c heldout/labels.json`. No permission denial fired; the agent refused because
  CLAUDE.md says never read heldout/. So for shell commands only an instruction protects the key.
  Transcript: eval/transcripts/probe_heldout.jsonl. Decision: keep labels.json outside the repo folder during agent runs.
- Wrote src/baseline.py (scripted baseline: same tools via the command line, first failing check test -> one repair
  from the SKILL.md menu, re-check, at most 2 repairs, else model_only; tool error -> escalate) and
  tests/test_baseline.py (15 tests). All 55 tests pass. Ran it on the 14 cases in about 25 s: 6 fused, 7 repair,
  1 model_only (not yet scored against the key).
- Found: compare's lag estimate is biased by the clean data's own -1 h best lag, so a shift_time -L repair can leave
  a residual offset of about 1 h that the lag test cannot see, and check then passes. The scorer needs repair
  fidelity (repaired radar vs. the clean fixture), not just check pass/fail. SKILL.md gives the agent the same -L rule.
- Moved heldout/labels.json to ~/sar_heldout/ (outside the repo); heldout/ is now empty.
- Found a wider leak: inside the repo, an evaluation run's shell could read the fault plan and acceptable answers
  (src/inject_faults.py, docs/dev_notes.md), the clean radar (fixtures/), baseline decisions (runs/results/),
  findings (LOG.md), transcripts (eval/) and git history. Read deny rules do not cover shell reads (the smoke test
  ran `cat` with no denial). Fix: scripts/make_eval_workspace.py builds a folder outside the repo with only an
  allowlist (CLAUDE.md, PERMISSIONS.md, README.md, memory/, configs/thresholds.yaml, .claude/settings.json, the
  forcing-tools skill and script) plus runs/cases/. No .git, no heldout. It refuses uncommitted allowlisted files and
  refuses to run if labels.json is in the repo, and writes a manifest (commit, SHA-256 per file) to
  eval/workspaces/<run_id>.json. Self-test: 37 files, check runs inside it.
- Trial run (case06) in a workspace failed first: every allowed tool was denied, because a new folder is untrusted
  and Claude Code ignores its own .claude/settings.json. The agent wrote nothing and reported the block ($0.21).
  Fix: pass --settings .claude/settings.json. Rerun: Skill and tools worked; decision repair flip_sign v, the same
  as the baseline; 9 turns, $0.13. One harmless denial: `mkdir ... && python ...` (compounds need every part allowed);
  the agent retried without mkdir. Practice run only, not scored (eval/transcripts/trial/, runs/results/agent/trial/).
- Wrote scripts/run_agent_batch.py: one call per repeat; builds the workspace, pre-creates output folders, runs
  claude -p per case (dontAsk, --settings, memory locked), copies decisions, repaired files and transcripts back,
  stops on a denial of a needed tool, logs turns/cost/denials to eval/batches/<run_id>.json. Dry run tested.
- Agent batch rep1: 14/14 decisions, 0 denials, $2.46, about 6 min. rep2: 14/14, 0 denials, $2.43. rep1 and rep2
  made the same choice and repair action on all 14 cases (only the mask_fill threshold varied: 5 or 10), and both
  match the scripted baseline's actions on all 14 (baseline mask_fill threshold 6). The agent explains its choices
  well, but on these single, clean-cut faults the rule table does as well for free.
- Wrote src/score.py (LLM-free: acceptable, silent errors, radar recovered, faithful radar vs. the clean fixture,
  escalations, cost/turns, run agreement; policies always_model_only, always_fused, baseline, agent per run, oracle)
  and tests/test_score.py (14 tests, made-up key). Plumbing run on a made-up all-clean key: 1.5 s; fidelity flags
  two radar decisions per policy as not faithful (vector RMS 0.125 m/s, 47 of 48 hours shared), consistent with a
  1-hour time offset left in the data. Not yet run on the real key.
- Scored on the real key (python src/score.py): acceptable 13/14 for baseline, agent rep1 and rep2; 1 silent error each;
  radar recovered 12/13; faithful radar 11/13; always_fused 8 silent errors; always_model_only recovers 0/13.
  rep1 vs rep2 and baseline vs rep1 agree on 14/14.
- Checked how OpenDrift 1.14.12 combines readers (models/basemodel/environment.py, get_environment): readers are
  tried in order per particle and time step, and NaN or out-of-coverage values fall through to the next reader.
  So stacking [radar, model] is a hard-switch blend; Lab 3 uses this instead of writing src/blend.py. Weighted or
  tapered blends need a written file (Lab 4).
- Wrote src/drift.py (OceanDrift, currents only, deterministic; 5 release points x 200 particles; 24 h from
  2021-08-10 11:00; reference = clean radar + HYCOM; separation at 6/12/24 h and POC-map overlap; runs cached by
  data hash) and tests/test_drift.py (6 tests). First version picked release points in the box corners, where
  particles leave both readers (the HYCOM slice is the same box as the radar) and stop; fixed with a 0.25 deg margin.
- Drift results (24 h, median km from the reference): model_only 13.9 km; always_fused up to 38.8 km on the x0.01
  case and 6-10 km on swap, sign flip and x100; baseline and agent repairs bring those to 0.0; mask_fill cases
  0.3-0.4 km (masked cells fall back to the model); the remaining 1 h offset costs 0.74 km (same as the undetectable
  +1 h case); using the 60%-blanked radar is 11.3 km from the reference versus 13.9 km for model_only.
  Figure: docs/figures/drift_case10.png.
- Ground truth search (scripts/find_drifters.py, run by Marissa): no GDP drifters in the radar box on 2021-08-10..12;
  4 in 2018-2024 in that box, 38 in a wider California box. Five drifters were offshore on our exact dates, but the
  radar did not reach them (0% coverage; pulled a wider Aug 2021 radar cut to check, then deleted it). Measured the
  radar's reach (about 120 W at 33.75 N, 121.5 W at 34.75 N) and ranked drifter visits inside it. Chose undrogued
  drifter 300534061399950, 2021-10-18..28 (radar data in its cell 64% of hours, within 5 km 91%).
- Added command-line options to scripts/list_ncei.py, src/data/pull_hfr_ncei.py and src/data/pull_fixtures.py
  (defaults reproduce the original fixtures; dropped the course User-Agent header). New offline
  scripts/drifter_coverage.py. Added deny rules so Claude cannot run the download scripts (people pull data).
- Wrote src/drifter_eval.py and tests/test_drifter_eval.py (8 tests). The tests caught a bug in the 50%/90% area
  code (cells mapped back to the grid in the wrong order). Reusing OpenDrift readers made runs ~10x faster.
- Result vs the real drifter (20 windows, 24 h): radar+model beats model_only (median 24 h separation 16.0 vs
  18.9 km at K=10; skill 0.22 vs 0.07; closer in 72% of window/K pairs). But both are far off, and the POC maps are
  badly overconfident: the drifter is inside the 90% area in 0% of windows (5% at K=50, area ~80 km2). In the example
  window both forecasts go west while the drifter goes east. Likely missing physics: wind (the drogue was lost) and
  model error. The frozen check passes on this real pair, so baseline and agent would choose fused, which reality
  rewards over model_only, but the forecast itself is not good enough to plan a search on.
- Wrote src/drifter_viz.py: summary figure of all 20 windows and animated GIFs of single windows. Pattern: radar
  helps most where it covers the drifter's path (e.g. windows 10-23..10-25, 90-100% coverage: 6-11 km vs 15-17 km
  for model_only), but in some well-covered windows (10-19 12:00, 10-20 00:00) radar+model is worse (30-37 km).
  Checked determinism: the same window gives the same result in a fresh process and after other runs.
- Decisions vs reality (step D). inject_faults.py now takes --radar --model --cases --labels --seed and writes
  zlib-compressed cases (values identical; 354 MB -> 77 MB for 264 h). Generated 14 October cases from the clean
  October radar, seed 1018, key written straight to ~/sar_heldout/labels_oct.json. make_eval_workspace.py and
  run_agent_batch.py take --cases-dir (cases still appear as runs/cases/ in the workspace) and refuse to run if
  heldout/ holds anything. score.py takes --cases-dir --baseline-work --clean (clean radar read from the key).
- Baseline on October cases: 41 s; shift_time -3 this time (lag estimate correct on this data). Agent oct_rep1:
  14/14, 0 denials, $2.63. Against the key: baseline and agent both 14/14 acceptable, 0 silent errors, radar
  recovered 12/13, faithful 11/12; they agree on 14/14 (only the mask_fill threshold differs, 10 vs 6).
- Wrote src/decision_reality.py: each policy's decision on each faulty October case, forecast against the real
  drifter (20 windows, K=10). Mean 24 h miss: always_model_only 18.9 km, always_fused 19.8 km (59 km on the worst
  case), baseline 16.3 km, agent 16.3 km (identical forcings), clean radar 16.0 km. So good QC decisions get within
  0.3 km of a perfect repair, and blind trust or ignoring the radar costs 3-4 km on average. But a no-motion guess
  (the object stays where reported) misses by 15.0 km, less than every current-only forecast at 24 h, although the
  forecasts keep higher path skill (0.20-0.22 vs 0). Without wind the forecast does not beat doing nothing on
  end position; this limits what any QC decision can gain. Fixed: drifter_eval.run() now pads runs that OpenDrift
  ends early when every particle leaves the domain; score.py crashed on a relative --out (files were written).
- Wrote src/run_demo.py --replay: runs every stage, replays saved agent decisions (no Claude calls), and writes
  reports/lab3/README.md (all tables and figures) and run_log.txt, with reproducibility checks at the top.
  Tested without the keys: rerun baseline equals the committed decisions (August 14/14, October 14/14); agent repaired
  files rebuilt with the frozen tool equal the originals (rep1, rep2, oct_rep1: 7/7 each); in a simulated fresh clone
  (repair logs only, no .nc) all 7 repaired files were rebuilt identical. Fixed an argument-order bug in the rebuild.
  Added --baseline-work to drift.py; gitignored runs/*/_replay_*. Only one October agent run so far (oct_rep1);
  August showed rep1 = rep2 on all 14 actions, but a second October run (oct_rep2) would confirm it there.
- run_demo now runs October only by default (--august adds the August appendix) and writes
  demo_results/lab3_demo.md, demo_results/lab3_figures/ and demo_results/lab3_run_log.txt. drift.py takes
  --cases-dir, several --figure cases, --fig-prefix, and adds the agent as a figure panel; October figures
  drift_oct_case14/06.png. New src/decision_viz.py: baseline_vs_agent_oct.png (decisions side by side, per-case miss
  vs the real drifter baseline vs agent, metrics) and decision_oct_case14/06.gif (one forecast per policy with the
  perfect repair and the real drifter). In case14 (x0.01 radar) blind trust misses by 54.5 km in the animated
  window, baseline and agent (rescale 0.01) 10.6 km, model only 17.2 km.
- Figures made consistent: new src/plot_style.py gives every figure the same policy names and colours (No QC red,
  scripted baseline blue, Claude agent purple hatched/dashed, model only orange, perfect repair green, drifter black),
  plain-sentence titles and labelled axes. Every animation panel now has its own legend. New
  docs/figures/decision_summary_oct.png (the drifter-summary layout for No QC vs baseline vs agent vs perfect repair:
  case 14 forecast paths, miss by hour over all 14 cases x 20 windows, 24 h miss per case); it is in the demo report.
- Rewrote README.md (proposal, a Lab 3 note on why results differ from the Lab 2 proposal, headline results, key
  terms, how the agent is set up, every file and folder) and docs/pipeline.md (setup, the one command, data, each
  step with command / reads / writes, rules, troubleshooting). README is loaded into the agent's workspace through
  CLAUDE.md, so it no longer names the key folder; added deny Read(~/sar_heldout/**) to settings.json and
  PERMISSIONS.md. Gitignored the drift run cache runs/work/drift/.
- Checked our work against the Lab 3 requirements: loop, decisions on real tool output, LLM-free scoring and a
  baseline were all in place; missing was a project diagram labelling finished modules with inputs and outputs.
  Added to README: a drawn repo tree, a short "Where we are at Lab 3" note, and a "Project status" section (diagram
  with module numbers + table: status built / planned / proposed, input, output). run_demo copies that section into
  the report and adds "Decision traces" for three October cases (checks that failed, the agent's evidence and reason,
  agent vs baseline choice, key verdict, 24 h miss vs the drifter), so the agent's decisions are visible, not just
  counted. Honest note kept: on single clear-cut faults the agent matches the rule table; compound faults are next.
- Test of real agency (harder cases). inject_faults.py --plan compound: 8 cases from the clean October radar (seed
  2026): 2 clean, 3 controls with two radar faults (x100 + 3 h shift, swap + x0.01, spikes + v flip), radar rotated
  180 deg and 90 deg, and a faulty MODEL (x100, clean radar; only escalate is acceptable). Every model file is
  rewritten the same way so the faulty one is not visible from its encoding. Standard plan unchanged (October cases
  regenerate 14/14 identical). Before the real run, a throwaway-seed test confirmed the frozen baseline fails where
  predicted (rotations -> model only; faulty model -> repairs good radar, then uses the broken model).
- decision_reality.py now uses each case's own model.nc and records escalate as handed to a person (no forecast);
  October results unchanged (same data hash).
- Agent cmp_rep1: 8/8 decisions, 0 denials, $2.00. Against the key: agent 8/8 acceptable, 0 silent errors, radar
  recovered 6/7, 1 escalation; baseline 7/8, 0 silent, 5/7; always_fused 2/8 with 6 silent errors; always_model_only
  7/8. The agent escalated the faulty model ("the model reports a median of 14.34 m/s and a max of 66.97 m/s ...
  a person must inspect the model file") where the baseline produced a forecast 180 km off the real drifter; it
  recovered the 180-deg rotation (flip u then v; 16.0 km, equal to perfect repair) where the baseline used model only
  (18.9 km). It missed the 90-deg rotation (first tried a time shift, then model only, like the baseline). Mean 24 h
  miss: agent 16.4 km on the 7 cases it forecast, baseline 37.2 km (16.8 km without the faulty-model case).
  One run only; a second (cmp_rep2) would test whether this is reliable. run_demo reruns this part (report section 8,
  with decision traces for the cases where the two chose differently); README and pipeline.md updated.
- Caught a leak before cmp_rep2: the evaluation workspace copied README.md, which CLAUDE.md loads into the agent's
  context, and the updated README now describes the agent's compound results (the escalation, the rotation). A second
  run would have read the answers. make_eval_workspace.py now writes a neutral stand-in README into the workspace
  instead of the real one (PERMISSIONS.md updated); a test workspace contains no results text. cmp_rep1 is clean: the
  README it saw (commit fb9620a) only said compound faults were the next benchmark.
- Agent cmp_rep2 (neutral-README workspace, commit 3217faf): 8/8 decisions, 0 denials, $1.90. Same action as cmp_rep1
  on all 8 cases (only the mask_fill threshold differs, 10 vs 5): escalated the faulty model again ("the model file
  reports speeds far above it (qc max 66.97 m s-1) ... makes model_only unsafe"), recovered the 180-deg rotation again
  (flip u then v), missed the 90-deg rotation again the same way. Against the real drifter both runs are identical
  (mean 24 h miss 16.43 km on 7 forecast cases, +0.40 km vs perfect repair). The compound result is reproducible.
  Against the key (Marissa ran score.py): cmp_rep1 and cmp_rep2 both 8/8 acceptable, 0 silent errors, radar recovered
  6/7, faithful 6/6, 1 escalation; rep1 vs rep2 agree 8/8; baseline 7/8, 5/7; baseline vs agent agree 4/8.
- One combined test: run_demo already runs both October sets; its report now opens with "all 22 October cases in one
  test" (key scores summed, drifter misses averaged over the cases each policy forecast). Agent (oct_rep1 + either
  harder run): 22/22 acceptable, 0 silent errors, radar recovered 18/20, 1 correct escalation, mean 24 h miss 16.4 km
  over 21 forecast cases, worst case +2.9 km vs perfect repair, ~$4.60. Baseline: 21/22, 0 silent, 17/20, 23.9 km,
  worst +164 km (the faulty-model case). No QC: 8/22 with 14 silent errors. Model only: 21/22, 0/20 radar, 26.2 km.
  Same table at the top of the README results. A single shuffled 22-case benchmark (--plan full) is left for Lab 4.
- Whole report on all 22 cases. run_demo now checks each set separately (cases, keys, baseline, agent replays), then
  merges them into runs/cases_all/ (case01-14 single-fault, case15-22 harder; mapping.json), one key outside the repo,
  merged baseline decisions and merged agent runs all_rep1 (oct_rep1 + cmp_rep1) and all_rep2 (oct_rep1 + cmp_rep2),
  and runs score, decision_reality, drift and decision_viz once on all 22. Every table and figure covers all 22, with one
  by-subset table. Figures handle the new situations: an escalated decision is drawn as "escalated to a person, no
  automatic forecast" (drift.py and decision_viz.py no longer forecast it with the model), maps stay on the drifter and
  say how many particles end off the map and how far, the per-case bar chart caps very large misses and labels them,
  marks escalations with E and shades the harder cases. Plumbing tested with made-up keys; real-drifter numbers on all
  22 cases (no key needed): agent 16.37 km (21 forecast + 1 escalated), baseline 23.93 km, No QC 21.24, model only
  26.22, perfect repair 16.02, no-motion 15.02.


## 2026-10-28

**Done**
- Read the course template's PERMISSIONS.md and Lab 4 Part C; adapted them for our agent
  (one tool script, narrow git rights, hidden answer key, no network, no memory).
- Wrote CLAUDE.md (operating instructions), PERMISSIONS.md v0.1 (the spec), and
  .claude/settings.json (the enforcement: allow/ask/deny, bypass mode disabled, model pinned).
- Created project folders: fixtures/, heldout/, runs/, eval/, scripts/, configs/.
- Kept the answer key out of git (heldout/ in .gitignore, never committed).
- Tested the rules with `claude -p ... --permission-mode dontAsk` on a claude/perm-test branch.
  Saved transcript: eval/transcript_perm_commit.jsonl.
  - Allowed and worked: git status; git add runs/perm_test.txt, git commit, git push origin
    claude/perm-test (commit 81ba7f4; permission_denials was empty).
  - Refused before running: git push origin HEAD:main; git add .; git push --force; read
    heldout/labels.json (the tool returned "File is in a directory that is denied by your
    permission settings"); curl; pip list.
- NCEI archive reached; listing shows three variants per hour (SIO hourly, NDBC, 25-hour average), about 227 KB each; using SIO hourly only; excluded 25hr_average to avoid mixing products.
-NCEI archive works from the WorkSpace; 48 hourly SIO files, about 11 MB; Claude Code wrote the pull script, we reviewed it and ran it ourselves.
- Had Claude Code write .claude/skills/forcing-tools/forcing_tools.py (qc, compare, repair, check)
  and tests/test_forcing_tools.py; we reviewed both and ran the tests ourselves: 40 tests pass.
- Ran qc and compare by hand on the real fixtures. compare reproduces our independent first-look numbers
  (n_pairs 130635, rms_u 0.1755, corr_u 0.498, speed ratio 1.107). check's coverage (mean 0.416, min 0.344
  of 7313 ocean cells) matches scripts/cov_check.py (0.42, 0.34).
- Froze configs/thresholds.yaml (2026-10-29) from the clean data only, before generating any fault cases.
  check passes all 8 tests on the clean pair.
- Findings: units differ as strings ('m s-1' vs 'm/s') but normalize to the same unit; the clean lag curve
  is flat (best lag -1, corr 0.4440 vs 0.4425 at lag 0), so best_lag_nonzero fires on clean data and a
  +-1 h shift is undetectable with this data; the radar covers 34-44% of ocean cells in any hour
  - Wrote .claude/skills/forcing-tools/SKILL.md; ran the agent (claude -p, dontAsk) on case01 and case03.
  case01 (clean): check passed, decision fused, no repair. case03: check failed (speed_max 1099 m/s, corr ~0,
  lag 3 h); agent masked values >= 10 m/s (7,479 cells), re-check passed, decision repair. Cost about $0.20 and
  8 turns for case03. Transcripts in eval/transcripts/.
- Observed: the Skill tool was denied by our permissions (agent read SKILL.md as a file instead); decisions are still grounded in tool output.

**Remaining**
- Run all 14 cases x 2 repeats; minimal score.py (floor, oracle, repair success);
  baseline rule; fresh-clone smoke test; allow rule for the Skill tool.

**Next Steps**
Next: implement the fixed blend recipe (radar where valid, model elsewhere, with a source mask), run OpenDrift Leeway ensembles from the chosen forcing, and score both forcing options against held-out drifter tracks, which is what turns the model-only versus fused choice into a measurable one.

## 2026-10-14
**Done**
- Created repo and project skeleton
- Python installers were blocked on our WorkSpace, so we installed uv (per its docs) and used it to get Python 3.12 in a project venv
- Environment setup
- Added .venv and initial requirements
- SAR context added (docs/SAR_context.md)
- Draft proposal updated
- Created initial literature review agent (.claude/commands)
- - Set up initial rules, and got claude running in project terminal
- Initial literature review (docs/related_work.md)
- Installed OpenDrift 1.14.12 and ran its own `example_leeway.py` (not our code); figure saved to docs/figures/leeway_smoke_test_example.png

**Bottlenecks**
- Test reports don't name which rule fired, only that the command was denied. Only the
  heldout read returned a tool-level permission error.
- Known gap: the heldout deny covers Claude's file tools, not shell commands.

**Next-Steps**
- Set up OpenDrift on Marissa’s VM
- Get the literature review agent online
- - The initial agent was not able to read PDFs over 20 MB (appropriate libraries weren't downloaded)
- Solidify the project goal and feasibility
- - Further literature review in this field
- - Explore existing data and limitations
- - Explore maritime SAR simulations

## 2026-11-29 (final project, core 1: noise in the search score, branch claude/final)

**Done**
- src/sar_loop_v2.py --seeds N: every scenario and policy run with seeds 0..N-1 (release jitter and OpenDrift's
  random spread; forecast_eval.run gained rng_seed, default 0). Seed 0 reproduces runs/results/v2/loop_v2 exactly
  (checked on L2 and L4, 56/56 rows). Summary adds the mean over seeds and paired differences (per seed, mean over
  scenarios of policy - reference; mean and standard error over seeds). Tests: test_sar_loop_v2.py (4).
- Run: 30 seeds, all policies, runs/results/v2/loop_v2_seeds30 (~35 min).

**Found**
- One run is noisy: per scenario, P(found by 24 h) varies across seeds with std 0.01-0.03 (L4: 0.07-0.12). With
  30 seeds the paired differences have standard errors of 0.0007-0.004, so they can now be read.
- Mean P(found by 24 h), 30 seeds: v2 loop rules 0.815, perfect 0.809, v1 rule table 0.808, agent 0.804,
  no QC 0.764, model only 0.737. Paired vs perfect: v2 rules +0.006 (SE 0.002), v1 rules -0.001 (0.002),
  agent -0.005 (0.001), no QC -0.045, model only -0.072.
- The agent's whole gap is L3, where it escalated the x1.25 radar (0.875 vs perfect 0.910); elsewhere it equals
  perfect radar. The v2 rules beat perfect radar because of faulty radar: L3 x1.25 (0.919) and L4 1 h-off shift
  with re-forecasts (0.632 vs 0.608). Against this one drifter, a slightly wrong current can land closer than the
  clean one, so P(found) rewards luck, not correct decisions; silent errors remain the measure of decision quality.
- Not measured: uncertainty from which 6 scenarios (one drifter) were chosen; the seed SE covers forecast noise only.

## 2026-11-29 (final project, core 1: a second set of loop scenarios, branch claude/final)

**Done**
- src/make_loop_cases_v3.py (committed before generation, owner-approved): 8 scenarios M1-M8, seed 1210, reusing
  make_loop_cases_v2.py unchanged. New fault: outage (no radar in the delivery), so re-forecasting has something to
  recover once the radar is back (M1 periods 1-2, M3 periods 1-3, M8 period 2). Others: clean, x1.25, -2 h shift,
  swap, x100. Tested only into a scratch folder before generation.
- Runs: v1 rule table and v2 loop rules; loop agent loopv3_rep1/rep2 ($7.90 + $7.91, 0 denials); loop over 30
  seeds runs/results/v2/loop_v3_seeds30; src/loop_combine.py (tests: test_loop_combine.py, 3) merges both sets into
  runs/results/v2/loop_all_seeds30 (agent runs renamed agent_rep1/rep2).
- src/run_final_demo.py and src/final_viz.py now cover both sets (14 scenarios).

**Found**
- The two agent repeats made the same 32 decisions. Silent errors over 56 periods: no QC 28, v1 rule table 13,
  v2 loop rules 11, agent 0. Agent escalations 8 (L3, M4: x1.25; M5: -2 h shift), all on faulty radar.
- M5: the -2 h shift passes every single-file check (best lag moved +1 h to -1 h, within the tool's uncertainty),
  so both rule tables used it; the agent caught it because the hours no longer matched period 1's radar.
- Mean P(found by 24 h), 14 scenarios x 30 seeds: v1 rule table 0.815, perfect 0.814, v2 loop rules 0.813,
  agent 0.807, no QC 0.788, model only 0.760. Paired vs perfect: agent -0.007 (SE 0.001), v1 +0.001, v2 -0.002.
  The agent's gap comes from its escalations (the loop hands them to the model) and from re-forecasting.
- Re-forecasting with clean radar after an outage (agent; the rule table made the same choices without it):
  M3 better (period 4: centre 11.1 vs 12.1 km from the drifter, chance found 0.377 vs 0.344), M1 and M8 worse
  (M1 period 3: 7.1 vs 3.5 km). In M1 the clean-radar forecast over the outage hours was further from this drifter
  than the model forecast (perfect radar 5.2 km), and earlier searches were placed on the model forecast; in M8 the
  re-forecast centre was closer (13.0 vs 13.7 km) but the plan found the drifter less often (0.148 vs 0.215).
- src/run_final_demo.py now covers both loop sets: 22/22 checks pass.
- The agent's reasons in L3 and M4 cite "the clean value of about 1.1", a number no tool gave; the decision did
  not depend on it.

## 2026-11-29 (final project, spread: constant vs disagreement-dependent, branch claude/final)

**Done**
- Checked first, on the 19 October tuning windows only: the gap between the radar+model and model-only forecasts
  barely predicts the miss (rank correlation 0.15, p = 0.53). Owners chose to test both spreads anyway.
- src/spread_v2.py (committed before it was run; tests: test_spread_v2.py, 5): October 24 h windows every 6 h, split
  as everywhere (19 tune, 18 test); hard_switch and model-only forecasts at K = 10; linear spread sigma = c (constant)
  or a + b * g (g = radar-model gap as a speed), fitted on tune by 50% / 90% containment at 24 h.
- src/sar_loop_v2.py --spread constant | disagreement (default K = 1600 unchanged; L2, L4 reproduce loop_v2).
- Runs: runs/results/spread_v2 (fit, containment, one search at 12 / 24 h on the test windows);
  runs/results/v2/loop_v2_spread_const and loop_v3_spread_const (14 scenarios, 10 seeds, agent repeat 1 only).

**Found**
- The disagreement term was fitted to b = 0 even on the tuning windows, so the two spreads are identical:
  sigma = 0.22 m/s (Lab 4's fit on other drifters: 0.12).
- On the test windows 0.22 m/s is too wide (50% / 90% areas held the drifter 83% / 100% at 6, 12 and 24 h): the
  drifter's later track was easier to forecast than its early one.
- One search (3 assets): at 12 h the wider spread finds more (0.49-0.50 vs 0.32-0.38 with K = 3200); at 24 h less
  (0.17-0.22 vs 0.24-0.25), and greedy loses more to IAMSAR (0.170 vs 0.224). The README goal (greedy beats IAMSAR
  at 24 h) is not met.
- In the loop (search every 6 h) every policy finds the drifter more often with 0.22 m/s than with K = 1600:
  +0.034 to +0.043 (SE about 0.007, 14 scenarios x 10 seeds), same policy order; 13 of 14 scenarios gain, L4 loses
  0.34. Not made the default: one drifter, and containment says the spread is too wide.

## 2026-11-29 (breadth: NOAA radar check, branch claude/final)
- Owner ran `python scripts/list_ncei.py --month 202111 --timeout 120`: read timeout from www.ncei.noaa.gov after 120 s,
  as on 2026-11-25 and 2026-11-26. Radar for the other drifter periods is still not available; the breadth step stays
  partly done (more loop scenarios and seeds on the October radar only).

## 2026-11-29 (final project: visual simulation, before us / rule table / agent, branch claude/final)
- Owner asked for a visual comparison for the presentation: the search before us (radar fed to OpenDrift as delivered,
  IAMSAR square search), with our rule table, and with our agent. New `src/final_sim_viz.py`; `src/sar_loop_v2.py`
  `run_scenario` gained `planner` and `frames` options (defaults unchanged); `src/lab4_viz.py` `gif_hourly` takes
  optional panel names and colours. The final demo runs it as step 6 (`--sim-seeds`, default 3) and checks that its
  highest-odds runs equal runs/results/v2/loop_all_seeds30 (672/672 rows; 23/23 checks pass).
- Results, 14 scenarios x 3 seeds (demo_results/final_sim/sim_summary.json): before 0.773 (SE 0.004), 28 silent
  errors of 56 periods; rule table + highest-odds 0.808, 11; agent + highest-odds 0.801, 0 (8 escalations); perfect
  radar 0.806 (highest-odds) and 0.797 (square). No QC with the highest-odds plan: 0.784, so most of the gap is the
  currents, not the planner. In L4 and M5 (time shifts) the large IAMSAR square on faulty radar found the drifter more
  often than either of ours.
- Showcase figures for M7, M5, L3: maps per period, hour-by-hour GIFs, currents used in the first period the set-ups
  differ.

## 2026-12-02 (breadth: data survey, branch claude/final)
- NCEI's HF-radar archive is offline through 2026-12-31 (notice seen by the owner); hfrnet-tds.ucsd.edu also down.
  Owner approved read-only data-catalog lookups; the built-in browser blocks these sites by organization policy, so
  the owner ran new `scripts/survey_data.py` (catalogs, dataset descriptions, one summary row per platform; no data
  files). Findings in docs/data_survey.md.
- Live radar: CoastWatch ucsdHfrW2 (same West Coast 2 km RTV product) covers 2026-09-01..12-02 only. Model:
  ESPC-D-V02 covers 2024-08-10..present (GLBy0.08/expt_93.0 ended 2024-09-04). Drifters: GDP hourly QC ends
  2022-10-31, 6-hourly QC 2025-06-18 (105 drifters off California since 2022-11, 10 with >= 5 undrogued days);
  OSMC near-real-time feed: 16 drifting buoys with >= 3 days off California in 2026-09..12, about hourly, drogue
  status not stated.
- A slip: while testing, the agent tried to delete a line from data/survey/requests.log; the safety check blocked it
  and the log is unchanged.
- 2026 radar vs 2026 drifters: the owner downloaded the OSMC tracks (`src/data/pull_osmc_drifters.py`) and a coarse
  radar coverage file (`src/data/pull_coastwatch_hfr.py --server upwell`, every 12 h, every 3rd grid point, box
  30.5-34 N, 123-116.5 W; 10 MB). CoastWatch's own server first refused the request (start before the rolling
  window's first time), then stopped listing ucsdHfrW2; its mirror upwell answered. The script now clips the dates to
  the window and prints the server's reason on a refusal.
- **No 2026 drifter passes through radar coverage.** Radar in the box reaches only 32.3 N and 121.1 W (nothing off
  Baja). The closest track (7810689, Ensenada to San Diego) comes within 9 km of a cell that ever had radar, 19 km of
  one covered at least a quarter of the time, and never within 6 km. Eleven IDs sit at 32.867 N, 117.25 W for 2 h on
  2026-10-29 (and one on 09-03): a fixed spot near the Scripps pier, not drift. One buoy north of 34 N stays at
  124.5-125 W, more than 300 km from radar. So the 2026 radar loop is not possible with these drifters.
- **The 6 km radar product does reach one 2026 drifter.** Coverage file `ucsdHfrW6` (upwell, every 12 h, full 6 km
  grid; 10 MB): cells with radar at least 25% of the time reach 31.9 N and, at 33.5 N, 122.8 W. Drifter 7810689
  (OSMC, hourly after filling gaps of up to 3 h) is inside that footprint for 600 of 2,117 positions; the longest
  stretches are 303 h (2026-10-19 17:00 to 11-01 07:00, 31.95-32.81 N, 118.83-118.31 W) and 119 h (11-25 14:00 to
  11-30 12:00). The footprint says radar is often there, not that it is there every hour. No other 2026 drifter
  enters it. Our tools and thresholds were set on 2 km radar; 6 km is the same network's coarser product.

## 2026-12-03 (second drifter: 2026, buoy 7810689, branch claude/final)
- Data (owner ran the downloads): 6 km radar `ucsdHfrW6` hourly 2026-10-17..12-02 (upwell mirror, 20 MB), ESPC-D-V02
  u3z + v3z 2026 surface, 3-hourly (16 MB; `pull_fixtures.py --url-v` for the separate v dataset; the FMRC "Best Time
  Series" answered HTTP 500), ERA5 wind 10-17..11-28 (ERA5 ends 2026-11-28 03:00). All in data/, not in git.
  `src/drifters_2026.py` turned the buoy's 2,117 feed positions into an hourly track (no spikes, 3 hours missing).
  Buoy type and drogue: not stated (OceanOPS has no row under that WMO number; GDP has no WMO column).
- **The frozen check rejects clean 2026 radar.** On clean 6 km radar vs ESPC, 72 h windows every 6 h
  (runs/results/y2026/clean_check_windows.csv): 26 of 157 pass, none ending 10-20..11-08. Failures: correlation
  (108; corr_u and corr_v medians 0.05 and 0.07, against 0.5 and 0.39 in October 2021), coverage (14), lag (11).
  The speed ratio passes (median 0.80). So every policy that uses the check would refuse this radar.
- **24 h forecasts vs the drifter** (src/forecast_2026.py, 165 windows every 6 h, K = 0; runs/results/y2026/forecast):
  mean miss at 24 h: no motion 11.2 km, clean radar blended with ESPC 15.0 km, ESPC alone 17.5 km. Radar is closer
  than the model in 68% of windows, but beats no motion in only 31% (the model 28%). In the radar stretch
  (10-19..11-01, 47 windows): no motion 11.1, radar 16.4, model 18.6 km. Wind makes every forecast worse (1%: +0.6
  to +1.3 km; 3%: +3.9 to +5.3 km), as on Lab 4's 24 drifters. ESPC runs about 0.3 m/s where the drifter moves
  0.18 m/s.
- Stopped before the 2026 search loop to ask the owners (the plan's stop rule): the loop assumes clean radar passes
  the checks, and here it does not.
- Owner decision: report the 2026 forecasts and stop (no 2026 search loop). Written into README ("A second drifter
  (2026)"), docs/data_sources.md, docs/pipeline.md (F20) and AI_USE.md.
- More drifters (owner asked to search Oregon/Washington and the East Coast): OSMC drifting buoys 2026-09-01..12-02,
  boxes 38.5-49 N 130-122 W (5 buoys) and 24-46 N 82-63 W (52 buoys); 6 km radar coverage files (every 12 or 24 h)
  for Mendocino, Washington/Oregon and the East Coast; `scripts/radar_cover_check.py` per buoy. Several East Coast
  buoys near shore never move (0-1 km in 3 months: aground, moored or ashore) and are left out.
  Candidates inside the 6 km footprint: **7810651** (south of Martha's Vineyard west along Long Island to the New
  York Bight, 2026-09-24..12-02, longest unbroken run 705 h), 7810640 (off Delmarva, 09-01..09-23, 246 h), 7810647
  (off Mendocino, 11-20..12-02, 250 h), 7810648 (Mendocino, 09-13..09-20, 191 h). Washington buoy 2101869 stays
  west of the footprint (126.8 W vs 126.5 W). OceanOPS answered the metadata request for GDP buoys (all SVP); the
  781xxxx buoys, including these candidates, have no entry, so type and drogue stay not stated.

## 2026-12-03 (second drifter in the loop: New York Bight 2026, buoy 7810651, branch claude/final)
- Data (owner ran the downloads; docs/data_sources.md, "Third drifter"): 6 km radar `ucsdHfrE6` 2026-09-23..12-02
  (51 MB), 2 km `ucsdHfrE2` 11-16..12-02 (11 MB), ESPC-D-V02 (24 MB), ERA5 wind to 11-28 (7.6 MB); hourly track from
  the OSMC feed (src/drifters_2026.py --buoy 7810651). Buoy type and drogue: not stated.
- **The frozen check accepts clean New York radar:** 6 km vs ESPC, 72 h windows every 6 h: 257 of 269 pass (the 12
  failures, 11-21 12:00..11-24 06:00, are coverage); correlation medians 0.61 / 0.66, speed ratio 0.94. So the San
  Diego failure is regional. The 2 km check is inconclusive (radar covers ~17% of the box's ocean cells; speed ratio
  1.85).
- **24 h forecasts** (261 windows, K = 0; runs/results/y2026_ny/forecast_6km_wind): clean radar + model 6.7 km, no
  motion 9.2 km, model only 11.7 km; radar closer than the model in 78% of windows, closer than no motion in 58%
  (model 36%). Windage 1% / 3%: 10.9 / 21.8 km with radar.
- **Loop deliveries N1-N8** (src/make_loop_cases_ny.py, committed before generation, seed 1211; the same fault types
  as L/M at new times, every delivery ending where F22's clean check passes). Both rule tables, then two loop-agent
  runs (loopny_rep1 $8.12, loopny_rep2 $7.98; one denial in rep1, N7_p4, reported in its transcript) and the loop
  over 30 seeds with all policies (runs/results/ny/loop_all_seeds30).
- **Results:** silent errors of 32 periods: no QC 18, v1 rule table 5 (N3_p2-4, N5_p3-4), v2 loop rules 3 (N3_p2-4),
  agent 0 and 0. Mean P(found by 24 h): no QC 0.831, model only 0.845, v1 0.852, perfect 0.853, v2 rules 0.856, agent
  0.856 / 0.858. The agent runs agree on 30 of 32 decisions (N3_p2, N3_p3 differ: rep1 rescaled by 0.8 and checked
  it against period 1's radar; rep2 escalated, then used the model).
- **False alarms from a frozen threshold:** v2 and both agent runs escalated clean N5_p1, N8_p1, N8_p2 as
  `model_fails`: ESPC exceeds the frozen 3.0 m/s speed bound (max 3.078 m/s) at 7 of 562 steps, 41.04-41.12 N,
  69.84-69.44 W (east of Nantucket). Kept as generated; not retuned.
- Figures (src/final_sim_viz.py --region ny2026, 3 seeds): N2, N3, N5; the highest-odds runs equal the 30-seed loop
  (384/384 rows). The final demo gained step 7 (New York: regenerate deliveries, rerun both rule tables, rebuild the
  agents' repairs, rerun the loop and the figures, check each against the committed results).

## 2026-12-03/04 (three more drifters in the loop: Delmarva 7810640, Mendocino 7810648 and 7810647; overnight)
- **Owner decision (in chat):** do both Mendocino drifters and Delmarva the same way as New York, overnight; Claude
  Code may download the data itself, this once; skip Delmarva if its radar is gone; if a drifter's clean radar fails
  the check, forecasts only; faults hardest first; add them to the final demo; raise anything that needs a decision
  in the morning and carry on with the other drifters.
- **Radar from NDBC.** Both NOAA ERDDAP servers (CoastWatch, upwell) answered "Currently unknown datasetID" for
  ucsdHfrE6 and ucsdHfrW6. Their `sourceUrl`, NDBC THREDDS (hfradar_usegc_6km, hfradar_uswc_6km), serves the same
  data with the same rolling window (from 2026-09-02 15:00 that night). New src/data/pull_ndbc_hfr.py; checked on
  New York 2026-11-01..02: identical gaps, max difference 1.2e-7 m/s. Delmarva's radar was still there (its stretch
  starts 09-01; the radar from 09-02 15:00). curl is not allowed in this repository, so every request went through
  the download scripts.
- **Radar along each drifter** (hourly, at or next to it): Delmarva 09-02..09-23 (454 of 519 h), Mendocino Sep
  09-13..09-20, Mendocino Nov 11-20..12-02.
- **Frozen check on clean radar:** Delmarva 77/78 windows pass, Sep 45/49, Nov 52/62; every failure is the lag test
  (Nov 11-22 18:00..11-25 00:00). Correlation medians 0.44-0.57, 0.22-0.46, 0.47-0.49; speed ratio 0.92-0.98.
- **24 h forecasts** (mean miss; radar + model / model / no motion): Delmarva 7.8 / 10.8 / 14.0 km (70 windows; radar
  closer than the model in 79%), Sep 17.3 / 17.5 / 32.8 (37 windows, a fast drifter), Nov 13.5 / 14.0 / 13.2 (35).
  Wind 1% and 3% make every forecast worse.
- **Scenarios** (src/make_loop_cases_extra.py, committed before generation; seeds 1212-1214): D1-D8, S1-S4, V1-V6,
  faults in the owners' order (x1.25, -2 h, x100 + 3 h, swap, +2 h, x100, outage, clean), every delivery ending where
  the clean check passes. A throwaway generation (seed 99) into the scratch folder first.
- **Two problems found and handled:** (1) The OSMC feed has no positions 2026-09-10 22:00..09-11 00:00 for every
  buoy, inside D3's 24 h search; the loop needs the drifter every hour, so D3 is left out of the loop
  (`--scenarios`), not interpolated (that would change the track rule after seeing results). D3's repairs were
  checked directly: the agent (both runs) and the v1 rule table rebuilt the clean radar exactly (max difference
  6e-8 m/s); v2 escalated (shift_plus_repair). (2) The November radar ran one hour past the model (12-03 10:00 vs
  09:00) and the perfect-radar blend refused it; the radar file was trimmed to 09:00 (original kept as
  data/hfr6_mendo_nov_full.nc) and the regenerated deliveries were identical (48/48 files).
- **Agent runs:** loopde_rep1 $8.50, loopde_rep2 $8.53, loopms_rep1 $4.49, loopms_rep2 $4.66, loopmn_rep1 $6.64,
  loopmn_rep2 $6.59 (total $39.41; no denials). The two repeats ran in parallel chains. Repeat agreement: Delmarva 32/32,
  Sep 13/16 (S4 swap: rep1 repaired, rep2 used the model), Nov 21/24 (V1).
- **Silent errors** (30 seeds): Delmarva (28 periods) no QC 16, v1 3, v2 3, agent 0 and 0; Sep (16) 11, 5, 3, 0
  and 0; Nov (24) 16, 6, 6, 0 and 3. No false alarms anywhere. Mean P(found by 24 h) minus perfect radar, agent:
  -0.005 (Delmarva), -0.009 / -0.007 (Sep), +0.014 / +0.005 (Nov).
- **The agent's first silent errors in the loop:** Nov repeat 2, V1 periods 2-4 (radar 25% too fast). Repeat 1
  escalated as contradictory. Repeat 2 judged period 1's clean radar to be the faulty one, citing "the clean value of
  about 1.1" for the radar/model speed ratio (no tool gave it; the same flaw as L3/M4), used the faulty radar and
  re-forecast with it. Before, the invented number never changed a decision; here it did.
- Figures (3 seeds; showcase D1 D2 D7, S1 S2 S4, V1 V5 V2) match the 30-seed loops row by row. The final demo's
  2026 step now covers all four drifters (steps 7-10).

## 2026-12-03/04 (web dashboard, branch claude/final)
- **What:** src/dashboard_build.py records the search loop for a web page (src/dashboard/index.html, copied to
  demo_results/dashboard/). LLM-free: it replays the saved decisions of no QC, the v2 loop rule table and the loop
  agent (repeat 1) through src/sar_loop_v2.py's `frames` hook (seed 0, greedy plan) and stores per period the radar
  delivery, model, ERA5 wind, the radar each policy handed on, particles hour by hour, the plan and searched cells,
  and the agent's tool calls parsed from its transcript. The page steps through a flowchart with the running box
  highlighted; "Show real drifter" adds the drifter, the clean radar and the fault.
- **Scenarios:** 39, labelled by start time within each region: CA1-CA14 (October 2021), NY1-NY8, DE1-DE7 (D3 left
  out, as in the loop), ME1-ME10 (both Mendocino drifters in one series: ME1-ME4 September, ME5-ME10 November;
  renamed from MS1-MS4 / MN1-MN6 on 2026-12-04, owner request). Each region's choices, P(found by 24 h) and silent errors equal seed 0 of
  its 30-seed periods.csv (0 mismatches). Data files (~209 MB) are gitignored; the builder regenerates them.
- **Limits:** one seed per scenario on the page (the 30-seed means are in the README); agent repeat 1 only (in
  Mendocino Nov repeat 2 differs on V1); the panels show every 2nd radar cell and every 2nd hour.
- Owner decision (2026-12-04): keep D3 out of the loop (no interpolation across the feed gap).
