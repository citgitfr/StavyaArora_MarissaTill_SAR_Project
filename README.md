# Fixing the forcing: an AI agent for search-and-rescue drift data

AM/ME/CE 295 (Agentic AI in Scientific Discovery), Caltech, Fall 2026 · Stavya Arora & Marissa Till ·
<https://github.com/citgitfr/StavyaArora_MarissaTill_SAR_Project>

**Status: final project in progress (2026-12-03, branch `claude/final`).** Core 4 (v2 of the skill and rule table,
with escalation criteria) and core 1 (agent judgement inside the search loop) are built, run on freshly generated
cases and scored, and the loop was repeated on four 2026 drifters (New York, Delmarva, Mendocino); see "Current project state: final project" below. Lab 4 (2026-11-26) put the cleaning agent inside
a multi-period search loop and checked forecasts against 24 real drifters with ERA5 wind and Leeway. Lab 3 results: [demo_results/lab3_demo.md](demo_results/lab3_demo.md) ·
Lab 4 results: [demo_results/lab4_demo.md](demo_results/lab4_demo.md) · Final project results: [demo_results/final_demo.md](demo_results/final_demo.md) · Commands: [docs/pipeline.md](docs/pipeline.md) ·
Work log: [LOG.md](LOG.md)

## Quick start
```bash
uv venv --python 3.12 .venv && source .venv/bin/activate      # Windows: .venv\Scripts\activate
uv pip install -r requirements.txt
python -m unittest discover tests                             # all unit tests, ~1 min
python src/run_demo.py --replay                               # ~13 min, then open demo_results/lab3_demo.md
python src/run_lab4_demo.py                                   # ~10 min, then open demo_results/lab4_demo.md
python src/run_final_demo.py                                  # ~8 min, then open demo_results/final_demo.md
python src/dashboard_build.py                                 # ~5-10 min, then open demo_results/dashboard/index.html (web replay, 39 scenarios)
```
The Lab 4 demo runs the search loop (6 scenarios x 4 periods, radar faults starting mid-stream) and compares the
cleaning agent with the rule table delivery by delivery, including the agent's best case and where it still fails.
No downloads, no API key, no Claude calls: the data is in `fixtures/` and the agent's decisions are replayed from
saved runs. The `.venv` is not in git (it is machine-specific); the two lines above build it.

## Proposal

**Problem.** Search-and-rescue (SAR) teams forecast where a person or boat in the water will drift, using ocean
currents from a model (HYCOM) and, near the coast, measured currents from HF radar. Radar data often arrive with
faults: wrong units, time offsets, flipped or swapped components, fill values, gaps. A fault that slips through moves
the forecast, and the search goes to the wrong place. Reviews of SAR forecasting also find that better forecasts are
rarely tested on whether they lead to better searches.

**Approach.** A Claude agent inspects each radar file next to the model with fixed, deterministic tools, diagnoses
any fault, applies at most two repairs from a fixed menu, and chooses one of: use the radar (`fused`), `repair` it,
use the model only (`model_only`), or `escalate` to a person. Every number comes from the tools; the agent's job is
the judgment. The chosen currents drive an OpenDrift simulation and a probability-of-containment (POC) map.

**Evaluation.** All scoring is LLM-free. (1) Against an answer key: faults are planted on purpose, so we know the
right choices. (2) Against reality: forecasts are compared with the track of a real ocean drifter. The agent is
compared with a scripted rule table that uses the same tools (the baseline) and with simple policies (always trust the
radar, always ignore it). Success means: no silent errors, more usable radar recovered than the baseline, at a stated
cost; and forecasts that get closer to real drifters.

**Plan.** Lab 3: the loop on real data with a reality check (done). Lab 4: wind and the Leeway model (for real SAR
objects), forecast ensembles, harder and mid-stream faults, more drifters, and a blend menu the agent can test
hypotheses with. Final: the multi-period SAR loop (search, update probabilities, re-forecast, re-plan) with a search
planner, comparing an IAMSAR-style plan with a highest-probability plan.

### Current project state: final project (in progress)
All v1 files stay frozen (`forcing_tools.py`, `thresholds.yaml`, `baseline.py`, the forcing-tools skill,
`sar_loop.py`); everything below is new policies and new files, tested on cases generated after the code was
committed. Commands: [docs/pipeline.md](docs/pipeline.md), section "Final project" (F1-F27). Details: [LOG.md](LOG.md),
2026-11-28 and 2026-11-29.

**Core 4: v2 skill and rule table.**
- **The time-shift (lag) bias cannot be corrected with a fixed offset.** On clean radar the best lag drifts from
  -1 h to +2 h across 72 h windows, and a leftover 1 h offset moves a 24 h forecast by only about 0.8 km. So v2 does
  not correct lags; it routes risky shift repairs to a person instead.
- **v2 adds a model check and four escalation criteria:** the model fails a new `check_model` test (`model_fails`),
  a time shift combined with another repair (`shift_plus_repair`), contradictory evidence, and tool errors.
- **Results on 24 fresh cases** (seed 1208; runs/results/v2/scores):

  | Policy | Acceptable | Silent errors (shift 1 h off) | Broken models escalated | Shift + another fault handled |
  |---|---|---|---|---|
  | Always model only (reference) | 18/24 | 0 | 0/6 | 4/4 |
  | Rule table v1 | 12/24 | 10 (6) | 0/6 | 2/4 |
  | Rule table v2 | 18/24 | 6 (4) | 4/6 | 4/4 |
  | Agent, v1 skill | 14/24 | 10 (6-7) | 3/6 | 1/4 |
  | **Agent, v2 skill** | **19/24** | **5 (4)** | **5/6** | **4/4** |

  No policy escalated a case that did not need it. The two repeats of each agent skill had the same acceptable and
  silent-error counts. Every policy that repaired the 4 single shifts got them exactly 1 h off, and none caught a model
  shifted by 3 h.
  Ignoring the radar also scores 18/24 here (it is acceptable on every case without a broken model), so what v2 adds
  is usable radar: the v2 rule table used radar correctly on 9 of the 18 cases where it was usable and the v2-skill
  agent on 9 and 10 (two repeats; always model only: 0). Cost $22.81.

**Core 1: agent judgement inside the loop.**
- **The loop agent remembers what it used before.** Each period it gets the new 72 h radar delivery plus its own
  earlier decisions, and a new tool (`loop_tools.py history`) compares the radar it would use now with the radar it
  used in each earlier period over the same hours. It may also re-forecast earlier periods with better radar.
- **Results on 14 fresh scenarios x 4 periods** in two sets, each generated after its generator was committed:
  L1-L6 (seed 1209) and M1-M8 (seed 1210, which adds radar outages so re-forecasting has something to recover).
  P(found) is averaged over 30 forecast seeds (runs/results/v2/loop_all_seeds30):

  | Policy | Silent errors (of 56 periods) | Escalations | Re-forecasts (with faulty radar) | Mean P(found by 24 h) | vs perfect radar (SE) |
  |---|---|---|---|---|---|
  | No QC | 28 | 0 | 0 | 0.788 | -0.026 (0.001) |
  | Model only | 0 | 0 | 0 | 0.760 | -0.054 (0.003) |
  | v1 rule table | 13 | 0 | 0 | 0.815 | +0.001 (0.001) |
  | v2 loop rules | 11 | 2 | 17 (11) | 0.813 | -0.002 (0.001) |
  | **Loop agent** (2 repeats, identical) | **0** | 8 | 5 (0) | 0.807 | -0.007 (0.001) |
  | Perfect radar | 0 | 0 | 0 | 0.814 | — |

- **History let the agent catch what one file could not.** It corrected its own 1 h-off shift repair (L4) by
  comparing with earlier clean radar; it caught a -2 h shift that passes every single-file check (M5) and radar 25%
  too fast that also passes (L3, M4), because the same hours had looked different before, and sent those to a
  person. The rule tables used all of them; the v2 loop rules even re-forecast with them. Cost $12.85 + $15.81.
- **Finding the drifter does not reward correct decisions here.** One loop run is noisy (one scenario's P(found)
  varies by 0.02-0.12 across seeds), so we average 30 seeds. The agent then scores 0.007 below perfect radar: its
  escalations hand those periods to the model (in reality a person would decide), and faulty radar sometimes lands
  closer to this one drifter than clean radar. Silent errors remain the measure of decision quality.
- **Re-forecasting after an outage did not help on this drifter.** With the same choices as the rule table plus a
  re-forecast, the agent did better in M3 and worse in M1 and M8. In M1 the clean-radar forecast over the outage
  hours was further from the drifter than the model forecast, and earlier searches had been placed on the model
  forecast; in M8 the re-forecast centre was closer, but the plan found the drifter less often.
- **A flaw:** in L3 and M4 the agent's written reason cites "the clean value of about 1.1", a number no tool gave
  (against its rule); its decision did not depend on it.
- **One command:** `python src/run_final_demo.py` regenerates all cases, reruns the rule tables, rebuilds the
  agents' repaired files from their logs (no Claude calls), rescores, reruns both loop sets for 3 seeds and checks
  every step against the committed results (23/23 checks pass), then writes
  [demo_results/final_demo.md](demo_results/final_demo.md) with the figures.
- **Before us, with a script, with the agent, side by side** (`src/final_sim_viz.py`, run by the demo;
  [demo_results/final_sim/](demo_results/final_sim/)): probability maps per period, hour-by-hour GIFs and the currents
  each set-up used, for M7 (radar 100x too fast), M5 (-2 h shift) and L3 (25% too fast), plus currents x search plan
  over all 14 scenarios (3 seeds). "Before" = radar fed to OpenDrift as delivered and an IAMSAR square search:
  28 silent errors of 56 periods, P(found by 24 h) 0.773; rule table + highest-odds plan: 11, 0.808; loop agent +
  highest-odds plan: 0, 0.801 (perfect radar: 0.806 with the highest-odds plan, 0.797 with the square). Most of the
  gap is the currents (no QC with the highest-odds plan: 0.784). In the two shift scenarios (L4, M5) the large
  IAMSAR square on faulty radar found the drifter more often than either of ours.
- **More drifters:** the loop also ran on four 2026 drifters (New York, Delmarva, two off Mendocino; see below); the
  agent made no silent errors in 7 of 8 runs (3 in one). The seed standard error covers forecast noise only. The blend recipe inside the loop was dropped: in Lab 4, recipes tuned on the
  drifter's past made the loop worse (0.846 and 0.840 vs 0.867), so the plain blend stays the default.

**A second drifter (2026), forecasts only** (runs/results/y2026; data sources in docs/data_survey.md)
- **Why 2026:** NOAA NCEI's radar archive is offline through 2026-12-31, and the only other radar copy (NOAA
  CoastWatch) keeps the last 3 months. Of 16 near-real-time drifters off California in 2026-09..12, only buoy
  7810689 passes through radar coverage, and only the coarser 6 km product reaches it (303 h, 2026-10-19..11-01, radar
  at or next to the drifter 89% of those hours). The model is ESPC-D-V02 (HYCOM's successor) and the wind ERA5.
  Buoy type and drogue status: not stated.
- **The frozen check rejects clean 2026 radar:** 26 of 157 clean 72 h windows pass, none in the radar stretch, mostly
  because radar and model barely correlate (median 0.05-0.07, against 0.4-0.5 in October 2021). Every policy that
  uses the check would set this radar aside. Our thresholds, set on 2 km radar and GLBy HYCOM, do not carry over.
- **24 h forecasts vs the drifter** (165 windows every 6 h): mean miss no motion 11.2 km, clean radar + model
  15.0 km, model only 17.5 km. Radar is closer than the model in 68% of windows, as in October 2021, but neither beats
  "the object did not move" (radar 31% of windows, model 28%). Wind makes every forecast worse (3%: +4 to +5 km), as on
  Lab 4's 24 drifters. The search loop was not run on 2026 (owner decision 2026-12-03): with clean radar failing the
  check, it would not test fault handling.

**A second drifter in the loop: New York Bight, 2026** (runs/results/y2026_ny, runs/results/ny; data in docs/data_sources.md)
- **Why New York:** searching the 2026 near-real-time drifters off Oregon/Washington and the East Coast, buoy 7810651
  (south of Martha's Vineyard, then west along Long Island, 2026-09-23..12-02) is the only one with radar at or next
  to it for weeks (6 km product `ucsdHfrE6`, 97% of its hours). Model ESPC-D-V02, wind ERA5. Buoy type and drogue
  status: not stated.
- **Here the frozen check accepts clean radar** (257 of 269 windows pass; the 12 failures are coverage): radar and
  model correlate at 0.61-0.66 (San Diego 0.05-0.07), so the San Diego rejection is about that region, not the 6 km
  product or the new model.
- **24 h forecasts vs the drifter** (261 windows): mean miss clean radar + model 6.7 km, no motion 9.2 km, model only
  11.7 km. Radar is closer than the model in 78% of windows and beats "did not move" in 58% (model 36%). Wind again
  makes it worse (1%: 10.9 km, 3%: 21.8 km).
- **The search loop, 8 new scenarios x 4 periods** (N1-N8, seed 1211, the same faults as L/M at new times; generated
  after `src/make_loop_cases_ny.py` was committed; 30 forecast seeds, runs/results/ny/loop_all_seeds30):

  | Policy | Silent errors (of 32) | Escalations | False alarms | Re-forecasts (with faulty radar) | Mean P(found by 24 h) | vs perfect radar (SE) |
  |---|---|---|---|---|---|---|
  | No QC | 18 | 0 | 0 | 0 | 0.831 | -0.022 (0.002) |
  | Model only | 0 | 0 | 0 | 0 | 0.845 | -0.007 (0.002) |
  | v1 rule table | 5 | 0 | 0 | 0 | 0.852 | -0.000 (0.001) |
  | v2 loop rules | 3 | 8 | 3 | 5 (3) | 0.856 | +0.004 (0.001) |
  | **Loop agent** (repeat 1 / 2) | **0 / 0** | 9 / 10 | 3 / 3 | 2 (0) / 2 (0) | 0.856 / 0.858 | +0.003 / +0.005 (0.001) |
  | Perfect radar | 0 | 0 | 0 | 0 | 0.853 | — |

- **The decision result repeats on new data:** the agent made no silent errors in either run; the v1 rule table used
  radar 25% too fast (N3) and a -2 h shift (N5), the v2 rules the 25%-too-fast radar. Here clean radar helps the
  search (model only is 0.007 below perfect radar; no QC 0.022 below). The agent and the v2 rules end slightly above
  perfect radar because their escalated periods fall back to the model, which found this drifter more often in N1,
  N3, N5 and N8, so silent errors stay the measure of decision quality.
- **A false alarm from our own threshold:** v2 and both agent runs escalated three clean deliveries (N5_p1, N8_p1,
  N8_p2) because the real ESPC model exceeds the frozen 3.0 m/s speed bound at 7 of 562 time steps east of Nantucket,
  so `check_model` fails. The bound was set on October 2021 Pacific data; we report it and did not retune it.
- **The two agent runs differed on one scenario** (N3, radar 25% too fast): repeat 1 rescaled by 0.8 and confirmed it
  against period 1's radar, then escalated period 4; repeat 2 escalated or ignored the radar. 30 of 32 decisions were
  identical. Cost $8.12 + $7.98.
- **Figures:** before / rule table / agent maps and hour-by-hour GIFs for N2 (x100), N3 (x1.25) and N5 (-2 h shift)
  in [demo_results/final_sim_ny/](demo_results/final_sim_ny/); the final demo reruns and checks New York (step 7).

**Three more 2026 drifters in the loop: Delmarva and Mendocino** (runs/results/extra; data in docs/data_sources.md)
- **Same steps as New York**, run overnight 2026-12-03 with the owners' one-time approval to download. Both NOAA
  ERDDAP servers had unloaded the radar datasets, so the radar came from NOAA NDBC's THREDDS server, their source
  (`src/data/pull_ndbc_hfr.py`; identical values on two New York days). Drifters: 7810640 off Delmarva
  (2026-09-02..23), 7810648 off Mendocino (09-13..20), 7810647 off Mendocino (11-20..12-02). Buoy type and drogue
  status: not stated.
- **The frozen check accepts their clean radar** (77 of 78, 45 of 49 and 52 of 62 windows; every failure is the lag
  test), unlike San Diego.
- **24 h forecasts** (mean miss): Delmarva radar + model 7.8 km, model 10.8, no motion 14.0; Mendocino September
  17.3 / 17.5 / 32.8 (a fast drifter); Mendocino November 13.5 / 14.0 / 13.2. Wind makes every forecast worse.
- **Scenarios, hardest fault first** (`src/make_loop_cases_extra.py`, committed before generation): D1-D8, S1-S4,
  V1-V6. D3 is left out of the loop because the drifter feed has no positions for 3 hours of its search (09-10 22:00
  ..09-11 00:00, every buoy); its decisions were checked directly (agent and v1 rule table repaired it exactly).
- **Silent errors** (30 forecast seeds; runs/results/extra/<drifter>/loop_all_seeds30):

  | Policy | Delmarva (28 periods) | Mendocino Sep (16) | Mendocino Nov (24) |
  |---|---|---|---|
  | No QC | 16 | 11 | 16 |
  | v1 rule table | 3 | 5 | 6 |
  | v2 loop rules | 3 | 3 | 6 |
  | **Loop agent** (repeat 1 / 2) | **0 / 0** | **0 / 0** | **0 / 3** |

  Mean P(found by 24 h) vs perfect radar: agent -0.005 (Delmarva), -0.009 / -0.007 (Sep), +0.014 / +0.005 (Nov);
  differences between policies are again small. Agent cost $39.41 for six runs.
- **The agent's first silent errors in the loop.** In Mendocino November V1 (radar 25% too fast) the two repeats
  saw the same tool numbers: repeat 1 escalated; repeat 2 judged the earlier, clean radar to be the faulty one,
  citing "the clean value of about 1.1" for the radar/model speed ratio, a number no tool gave (the flaw seen
  before in L3 and M4), used the faulty radar and re-forecast with it. Over the four 2026 drifters (100 periods per
  policy) the agent made 0 silent errors in 7 of 8 runs; v1 made 19, v2 15.

**Spread: does it help to make the forecast wider where radar and model disagree?** (runs/results/spread_v2)
- **No, on this drifter.** Fitted on the 19 October tuning windows (pre-registered, before any test window was
  looked at), the disagreement term came out as zero, so the "situation-dependent" spread equals a constant one,
  0.22 m/s per particle (Lab 4's fit on other drifters: 0.12 m/s).
- **That constant spread is too wide on the later test windows** (its 50% / 90% areas held the drifter 83% / 100% of
  the time) and makes a single 24 h search worse (3 assets: 0.17-0.22 vs 0.24-0.25 with Lab 4's spread); the
  highest-odds plan still loses to the IAMSAR square at 24 h (0.170 vs 0.224). At 12 h it helps (0.49 vs 0.38).
- **In the search loop it helps every policy** (+0.03 to +0.04 chance of finding the drifter, SE about 0.007,
  14 scenarios x 10 seeds; 13 of 14 scenarios gain, L4 loses 0.34) without changing which policy is best. Not made
  the default: one drifter, and its containment says it is too wide.

### Current project state: Lab 4
- **In the search loop the agent keeps the search as good as perfect radar.** 6 scenarios × 4 periods, radar faults
  starting mid-stream; mean chance the real drifter was found by 24 h: agent 0.867 (two runs, identical), perfect
  radar 0.866, rule table 0.852, no QC 0.824 (13 silent errors), model only 0.806. The agent repaired two swapped
  deliveries the rule table threw away.
- **Repeat runs agree.** Same choice and repairs on 14/14, 8/8 and 24/24 cases; the agent escalated once in 70
  decisions, on the one case that needed it ([docs/escalation.md](docs/escalation.md)).
- **Wind does not help these drifters; the current is the main error.** On 2,431 24 h forecasts along 24 drifters
  (2020-2022), every windage above 0 made the miss larger (0%: 13.0 km, 1%: 16.4 km, 3%: 26.0 km; no motion
  13.7 km), and wind explains at most about 17% of the gap between drifter and model velocity. Most drifters are
  drogued, so this does not test a person in the water.
- **A blend recipe tuned on the past does not carry over.** Claude (blend-tools skill) and a no-AI grid each chose a
  recipe per loop scenario from the drifter's earlier track; both dropped the radar in 5 of 6 scenarios, and the loop
  fell from 0.867 (radar everywhere) to 0.846 (Claude) and 0.840 (grid).
- **Calibrated spread on new drifters, not yet on the searched one.** A linear spread (0.12 m/s per particle) fitted on
  2020 and 2021 drifters put the 2022 drifters inside its 50% / 90% areas 50% / 89% of the time at 24 h (the old
  spread: 85% / 99%). The October drifter misses by more (20 km), so in the loop it made searches worse (0.779). The
  highest-odds plan beat the IAMSAR square in the loop (0.867 vs 0.810) and is the only planner where better radar
  meant more finds.
- **Figures:** `docs/figures/lab4_*` (search maps, an hour-by-hour GIF of the search, agent vs rule table, greedy vs IAMSAR, spread calibration, wind,
  Lab 3 vs Lab 4), drawn by `python src/lab4_viz.py` and by the Lab 4 demo.

  ![Lab 3 vs Lab 4](docs/figures/lab4_lab3_vs_lab4.png)
- **Not done:** see "Next steps (final project)" below.

### Next steps (final project)
| Step | What | Status |
|---|---|---|
| Core 1 | Agent judgement inside the loop: per period, trust the radar now or not, re-forecast or only update, choose or re-check the blend recipe with the newest data, escalate on contradictory evidence | built and run on 14 scenarios (2026-11-28/29); re-forecasting tested after radar outages (did not help on this drifter); blend recipe dropped (see above) |
| Core 4 | v2 of the skill and rule table: fix the time-shift (lag) bias and add the escalation criteria in [docs/escalation.md](docs/escalation.md), tested on fresh cases, including ones that need escalation | built and run (2026-11-28); the lag is routed to a person instead of corrected (see above) |
| Spread | A spread that depends on the situation (e.g. larger where radar and model disagree), checked on the searched drifter, so the highest-odds plan beats the IAMSAR square at 24 h too | tested (2026-11-29): the disagreement term fitted to zero; a constant 0.22 m/s helps the loop, not the single 24 h search (see above) |
| Breadth | Radar for more periods once NOAA's server is back (more fault cases, several fault seeds, confidence intervals); objects that feel wind (undrogued drifters) | partly: 8 more loop scenarios on the October radar and 30 forecast seeds with standard errors (2026-11-29); one 2026 San Diego drifter with 6 km radar, forecasts only, and four 2026 drifters (New York, Delmarva, Mendocino September and November) with forecasts and the search loop on 26 new scenarios, 25 scored (2026-12-03, see above); radar for other periods waits on NCEI; undrogued (wind) objects not started |

Done in Lab 4: the blend recipe inside the loop (core 2) and a calibrated spread (core 3), both reported above.

### Current project state: Lab 3
- **The loop works end to end on real data:** faulty radar → decision → OpenDrift → POC map → scores against the key
  and a real drifter. Search planners and the 2×2 experiment are not built yet.
- **On clear-cut faults the agent ties a rule table; on harder ones it does better.** On 14 single-fault cases it
  matches the scripted baseline on every case (14/14, no silent errors). On 8 harder cases (two faults at once,
  rotated fields, a faulty model) it scores 8/8 against the baseline's 7/8: it escalated a broken model file that the
  baseline turned into a 180 km forecast error, and it recovered a rotated radar field the baseline threw away. Two
  independent agent runs made the same choice on all 8 cases; each costs about $2.
- **The forecast itself is the bigger limit.** Radar helps, but with no wind even the best forecast misses a real
  drifter by about 16 km in 24 h, slightly more than guessing the object did not move. Wind comes before planners.

### Project status
```
 [1] data pull ──► [2] fault injector ──► [3] decision ─────────────► [5] blend ──► [6] OpenDrift ──► [7] score
  (NOAA, HYCOM)     (cases + key)          agent [3a] | baseline [3b]   (blend.py)   (24 h, POC map)   vs key [7a]
                                            using tools [4]                                             vs drifter [7b]
 built: 1-17 (first versions; Lab 4 added 8-13, the final project 14-17)
 next (final): a scenario where re-forecasting helps, a v2 replay and demo command, situation-dependent spread
```
| # | Module | Status | Input | Output |
|---|---|---|---|---|
| 1 | Data pull (`src/data/`, `scripts/find_drifters.py`) | built | NOAA HF-radar archive, HYCOM server, drifter server | `fixtures/*.nc`, drifter CSV |
| 2 | Fault injector (`src/inject_faults.py`) | built | clean radar + model | 14 single-fault cases (or 8 harder ones with `--plan compound`) + answer key |
| 3a | Agent (Claude + `SKILL.md`, `scripts/run_agent_batch.py`) | built | one case | decision JSON (choice, repair, evidence, reason), repaired radar, transcript |
| 3b | Scripted baseline (`src/baseline.py`) | built | one case | decision JSON, repaired radar |
| 4 | Forcing tools (`forcing_tools.py`: qc, compare, repair, check) | built, frozen | radar + model files | JSON numbers and pass/fail tests |
| 5 | Blend (Lab 3: OpenDrift reader priority; Lab 4: `src/blend.py`) | built | decision + files | Lab 3: radar, stretched by OpenDrift into nearby gaps, model only beyond that (see Key terms); Lab 4: one file, radar where it has data, model elsewhere |
| 6 | Drift (`src/drift.py`, OpenDrift OceanDrift) | built | forcing, release points | particle tracks, POC map |
| 7a | Score vs key (`src/score.py`) | built | decisions + key | acceptable, silent errors, radar recovered, faithful |
| 7b | Score vs real drifter (`src/drifter_eval.py`, `src/decision_reality.py`) | built | tracks + drifter | miss (km), skill, 50%/90% containment |
| – | One command (`src/run_demo.py`) | built | all of the above | `demo_results/lab3_demo.md` |
| 8 | Wind + Leeway model (`src/forecast_eval.py`, `src/drifter_windows_eval.py`, `src/error_split.py`) | built (Lab 4) | ERA5 wind | windage 0-3% and Leeway forecasts vs 24 drifters; current vs wind error split |
| 9 | Forecast ensembles (`src/ensemble_eval.py`) and spread calibration (`src/spread_calibration.py`) | built (Lab 4) | perturbed forcing; misses along 24 drifters | POC maps; linear spread calibrated on 2022 drifters, too narrow for the October drifter |
| 10 | Harder faults | built: compound (two faults, rotations, faulty model); mid-stream (Lab 4, `src/make_loop_cases.py`) | clean radar + model | harder cases where a rule table can fail |
| 11 | Blend menu + investigator agent (`src/blend.py`, blend-tools skill) | built (Lab 4) | drift errors vs drifters | chosen blend (edge taper, hourly trust, ...), per loop scenario with `sar_loop.py --blend-decisions` |
| 12 | Search planner (`src/search.py`, `src/search_eval.py`) | built (Lab 4) | POC map, search assets | search plan, probability of success |
| 13 | Multi-period SAR loop (`src/sar_loop.py`, `src/agent_value.py`) | built (Lab 4) | plan, unsuccessful search, new data | updated map and plan per period |
| 14 | v2 tool, skill and rule table (`.claude/skills/forcing-tools-v2/`, `src/baseline_v2.py`, `configs/thresholds_v2.yaml`) | built (final) | one case | decision JSON with an escalation `criterion`; `check_model` on the model alone |
| 15 | Fresh v2 cases and scoring (`src/make_cases_v2.py`, `src/score_v2.py`) | built (final) | clean radar + model | 24 cases + key outside the repo; scores with needed/missed escalations, per group |
| 16 | Loop judge (`.claude/skills/loop-judge/`, `src/loop_rules_v2.py`, `scripts/run_loop_agent.py`, `src/make_loop_cases_v2.py`) | built (final) | one delivery + the policy's earlier decisions (`state.json`) | decision JSON with `reforecast`; history of radar now vs radar used before |
| 17 | Loop with re-forecasting and seeds (`src/sar_loop_v2.py`) | built (final) | per-period decisions | periods.csv, summary with mean over seeds and paired differences |

### Lab 3 headline results (real October 2021 window; full tables in demo_results/lab3_demo.md)
**All 22 October cases in one test** (14 single-fault + 8 harder; scored against the answer keys and a real drifter):

| Policy | Acceptable | Silent errors | Radar recovered | Escalations | Mean 24 h miss vs drifter | Worst case vs perfect repair | Cost |
|---|---|---|---|---|---|---|---|
| No QC (radar as delivered) | 8/22 | 14 | 8/20 | 0 | 21.2 km | +52 km | $0 |
| Model only (radar ignored) | 21/22 | 0 | 0/20 | 0 | 26.2 km | +164 km | $0 |
| Scripted baseline | 21/22 | 0 | 17/20 | 0 | 23.9 km | +164 km | $0 |
| **Claude agent** (2 runs on the harder cases, identical) | **22/22** | **0** | **18/20** | 1 (correct) | **16.4 km** (21 forecast; 1 escalated) | **+3 km** | ~$4.60 |
| Perfect repair (reference) | — | — | — | — | 16.0 km | 0 | — |

The two subsets:

**Single-fault cases** (14; 4 clean, 10 with one planted fault):

| Policy | Decisions vs the key | Mean 24 h miss vs real drifter |
|---|---|---|
| No QC (use the radar as delivered) | 6/14 acceptable, 8 silent errors | 19.8 km (59 km on the worst case) |
| Model only (ignore the radar) | 14/14 acceptable, uses no radar | 18.9 km |
| Scripted baseline | 14/14, 0 silent errors | 16.3 km |
| Claude agent | 14/14, 0 silent errors, same choices as the baseline | 16.3 km |
| Perfect repair (reference) | — | 16.0 km |
| No-motion guess (reference) | — | 15.0 km |

**Harder cases** (8; two faults at once, rotated fields, or a faulty model with clean radar):

| Policy | Decisions vs the key | Radar recovered | Mean 24 h miss vs real drifter |
|---|---|---|---|
| No QC | 2/8 acceptable, 6 silent errors | 2/7 | 23.7 km |
| Model only | 7/8 (fails on the faulty model) | 0/7 | 39.0 km (180 km on the faulty model) |
| Scripted baseline | 7/8, 0 silent errors | 5/7 | 37.2 km (180 km on the faulty model) |
| Claude agent (2 runs, identical) | **8/8**, 0 silent errors, 1 escalation | **6/7** | **16.4 km** on the 7 cases it forecast; escalated the faulty model |
| Perfect repair (reference) | — | — | 16.0 km |

Clean data only: radar + model beats model only against the drifter in 72% of forecasts (skill 0.22 vs 0.07), but
the forecast's 90% area contained the drifter in at most 5% of forecasts (the maps are overconfident).

## Key terms
| Term | Meaning |
|---|---|
| HF radar | Shore-based radar that measures surface currents (top ~1 m), patchy in space and time |
| HYCOM | A global ocean model; currents everywhere, but a model |
| Forcing | The current field that drives a drift simulation |
| OpenDrift | Open-source particle drift simulator; we use its OceanDrift model (currents only) |
| Reader priority | Lab 3's way of combining radar and model: OpenDrift reads the radar first and the model only where the radar gives nothing. We described this as "radar where it has data, else the model", but OpenDrift's interpolation fills radar holes from neighbouring radar values, so along the drifter it was 56% radar, 40% radar stretched into holes (up to 30 km from real data) and 3% model (found 2026-11-18). Lab 4's `src/blend.py` builds one file with radar where it has data and the model elsewhere |
| POC map | Probability-of-containment map: where the object is likely to be, from many simulated particles |
| Case | One radar file plus the model file; 14 per benchmark (4 clean, 10 with a planted fault) |
| Answer key | The hidden list of which fault is in which case and which choices are acceptable; kept outside the repository so the agent can never read it |
| Policy | A way of deciding: the agent, the baseline, or a simple rule |
| Scripted baseline | A fixed rule table using the same tools as the agent; no AI |
| No QC | Always use the radar as delivered, faults included |
| Model only | Always ignore the radar |
| Perfect repair | The clean radar before faults were planted: the best any repair could do |
| Silent error | Using radar that should not have been used (a fault let through) |
| Radar recovered | Using usable radar correctly, out of the cases where that was possible |
| Faithful | The radar handed on equals the clean original (catches a repair that passes checks but is wrong) |
| Drifter | A GPS-tracked float from the Global Drifter Program; our ground truth. "Drogue lost" means it follows the top meter, like HF radar |
| Skill | Liu & Weisberg (2011) trajectory score: 1 = perfect, 0 = no better than not moving |
| No-motion guess | A reference forecast that says the object stays where it was reported |
| Replay | Re-using the agent's saved decisions instead of calling Claude again |

## How the agent is set up
The repository is the agent. `CLAUDE.md` holds its instructions, `.claude/skills/forcing-tools/` its playbook and its
one tool script, `memory/` what earlier agents learned, and `PERMISSIONS.md` + `.claude/settings.json` what it may do
(run only its tool script, write only under `runs/`, no network, never read the answer key). Evaluation runs happen in
an isolated copy of the repo outside the project folder that contains only those files and the cases, so the agent
cannot see fault plans, results, clean data or keys.

## Repository layout
```
StavyaArora_MarissaTill_SAR_Project/
├── README.md                     
├── CLAUDE.md                     agent instructions, loaded every session
├── PERMISSIONS.md                what the agent may and may not do, and how each rule is enforced
├── LOG.md                        dated work log, including failures
├── AI_USE.md                     disclosure of AI assistance
├── requirements.txt              pinned Python dependencies (OpenDrift 1.14.12, xarray, ...)
├── .gitignore                    ignores data/, heldout/, .venv, *.nc (except fixtures), caches
│
├── .claude/                      ── the agent's permissions and skill
│   ├── settings.json             enforced permissions (allow / ask / deny), pinned model
│   ├── skills/forcing-tools/
│   │   ├── SKILL.md              the agent's playbook: commands, repair menu, decision rules
│   │   └── forcing_tools.py      the cleaning tool: qc, compare, repair, check (frozen)
│   ├── skills/blend-tools/SKILL.md   the blend agent's playbook (tool: src/blend_tools.py)
│   ├── skills/forcing-tools-v2/  final project: v2 playbook + tool (v1 commands plus check_model)
│   ├── skills/loop-judge/        final project: loop agent playbook + loop_tools.py (history)
│   └── commands/litreview.md     /litreview command from the Lab 1 literature review
├── memory/
│   ├── MEMORY.md                 facts and decisions the agent writes for future agents
│   └── USER.md                   who the agent works for
├── configs/
│   ├── thresholds.yaml           frozen pass/fail limits for `check` (set from clean data, 2026-10-29)
│   └── thresholds_v2.yaml        final project: the model's ocean-coverage limit for `check_model`
│
├── fixtures/                     ── committed input data (the demo needs nothing else)
│   ├── hfr_2km_slice.nc          HF radar, Southern California, 2021-08-10..11 (August benchmark)
│   ├── hycom_uv_slice.nc         HYCOM currents, same box and dates
│   ├── hfr_20211018.nc           HF radar off Point Arguello, 2021-10-18..28 (October, real-drifter window)
│   ├── hycom_20211018.nc         HYCOM currents, larger box, same dates
│   └── drifter_300534061399950_202110.csv   the real drifter's hourly track (ground truth)
│
├── src/                          ── the pipeline
│   ├── inject_faults.py          plants seeded faults in a clean radar file → cases + answer key
│   ├── baseline.py               scripted baseline: rule table, same tools, no AI
│   ├── score.py                  decisions vs the answer key
│   ├── drift.py                  OpenDrift runs per decision vs a clean-radar run; POC maps
│   ├── drifter_eval.py           clean forecasts vs the real drifter (miss, skill, containment)
│   ├── drifter_viz.py            figures and animations for drifter_eval
│   ├── decision_reality.py       every policy's decision vs the real drifter
│   ├── decision_viz.py           No QC vs baseline vs agent figures and animations
│   ├── plot_style.py             shared names and colours for every figure
│   ├── run_demo.py               one command: reruns and checks everything, writes demo_results/
│   ├── run_lab4_demo.py          one command for Lab 4: search loop, agent vs rule table, demo_results/lab4_demo.md
│   ├── run_final_demo.py  final_viz.py   one command for the final project (core 4 + core 1) and its figures
│   ├── lab4_viz.py               Lab 4 figures: search maps + GIFs, planners, spread, wind, Lab 3 vs Lab 4
│   ├── forecast_eval.py          Lab 4 forecasts: wind, Stokes, Leeway, spread; tuned on early windows, tested on late
│   ├── blend.py  blend_tools.py  blend menu (radar + model in one file) and the blend agent's tool
│   ├── make_blend_case.py  blend_baseline.py  blend_score.py   blend cases, try-everything baseline, scoring
│   ├── ensemble_eval.py          forcing ensembles
│   ├── search.py  search_eval.py probability grid, greedy and IAMSAR planners; one-search study
│   ├── make_loop_cases.py  sar_loop.py   mid-stream fault deliveries; the multi-period search loop
│   ├── agent_value.py            agent vs rule table, repeat agreement, escalation classes
│   ├── drifter_windows_eval.py  error_split.py  spread_calibration.py   24 drifters: wind, current vs wind error, spread
│   ├── marker_eval.py  pair_marker_eval.py   marker-buoy tests
│   ├── baseline_v2.py  make_cases_v2.py  score_v2.py   final project, core 4: v2 rule table, fresh cases, scoring
│   ├── make_loop_cases_v2.py  loop_rules_v2.py  sar_loop_v2.py   core 1: fresh loop deliveries, v2 loop rules, loop
│   └── data/
│       ├── pull_hfr_ncei.py      downloads HF radar (people run it)
│       ├── pull_fixtures.py      downloads HYCOM (people run it)
│       ├── pull_era5.py          downloads ERA5 wind and Stokes drift (people run it; CDS key)
│       └── look.py               first look at the August data
├── scripts/                      ── helpers
│   ├── run_agent_batch.py        runs the agent on every case (one call = one repeat; --v2 for the v2 skill)
│   ├── run_loop_agent.py         runs the loop agent period by period (final project, core 1)
│   ├── clean_lag_windows.py  shift_cost.py  clean_check_windows.py   lag and check studies on clean radar (core 4)
│   ├── run_blend_agent.py        runs the blend agent on one blend case
│   ├── make_eval_workspace.py    builds the isolated folder the agent runs in
│   ├── find_drifters.py          finds drifter tracks on NOAA's server (people run it)
│   ├── drifter_coverage.py       checks radar coverage along a drifter track (offline)
│   ├── list_ncei.py              lists one month of the HF-radar archive (people run it)
│   └── cov_check.py              radar coverage check used when setting thresholds
├── tests/                        unit tests (python -m unittest discover tests)
│
├── runs/                         ── everything the pipeline produces
│   ├── cases/  cases_oct/  cases_compound/   generated cases (August, October, harder); regenerated by run_demo
│   ├── cases_loop/  blend_cases/  Lab 4 radar deliveries for the loop; blend cases (drifter track up to the split only)
│   ├── cases_v2/  cases_loop_v2/  final project: fresh v2 cases and loop deliveries (radar files gitignored)
│   ├── cases_all/                one 22-case October set (links + mapping.json), built by run_demo; not in git
│   ├── results/
│   │   ├── baseline/  baseline_oct/  baseline_cmp/   baseline decisions
│   │   ├── agent/                         agent decisions: rep1, rep2, oct_rep1, cmp_rep1 (smoke, trial = practice)
│   │   ├── scores/  scores_oct/  scores_cmp/  scores_all/   scores vs the answer key (scores_all = all 22)
│   │   ├── drift/  drift_oct/  drift_all/ forecast impact vs a clean-radar run
│   │   ├── drifter/                       clean forecasts vs the real drifter
│   │   ├── reality_oct/  reality_cmp/  reality_all/   every decision vs the real drifter
│   │   ├── forecast/  blend/  ensemble/  search/  search_linear/   Lab 4 forecast, blend, ensemble and search studies
│   │   ├── loop*/  baseline_loop/  agent_value/   Lab 4 search loop variants (loop_rep12 = headline) and agent value
│   │   ├── v2/                            final project: v2 scores, loop_v2, loop_v2_seeds30, lag and check studies
│   │   └── drifter_windows/  error_split/  spread/  marker/  pair_marker/   Lab 4 studies on 24 drifters
│   └── work/                     repaired radar files and repair logs per policy and case; drift run cache
├── eval/                         ── records of agent runs
│   ├── batches/                  per-run log: turns, cost, time, denials
│   ├── transcripts/              full agent transcripts per run and case
│   ├── workspaces/               receipt for each isolated workspace (commit, file hashes)
│   └── transcript_perm_commit.jsonl   the Lab 2 permission test
├── docs/
│   ├── pipeline.md               every step: command, input, output
│   ├── new_data.md               what to change for another region or dates
│   ├── data_sources.md           where every dataset came from, with access dates
│   ├── SAR_context.md            how a real SAR case runs (IAMSAR stages)
│   ├── related_work.md  papers/  lit_notes/   literature review
│   ├── escalation.md             when the agent escalated, and proposed always-escalate criteria
│   ├── dev_notes.md              the original build spec for the tools
│   └── figures/                  every figure and animation
├── demo_results/                 written by the demos: lab3_demo.md + lab3_figures/; lab4_demo.md + lab4_figures/ + lab4_loop/;
│                                 final_demo.md + final_figures/ + final_loop/
├── data/                         raw downloads (not in git)
└── heldout/                      must stay empty; answer keys live outside the repository
```
