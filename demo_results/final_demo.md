# Final project demo: v2 skill and rule table (core 4), agent judgement in the search loop (core 1)

Written by `python src/run_final_demo.py` at commit `c676b74`. No Claude calls: the agents' saved decisions are replayed and their repaired files rebuilt with the frozen tool. All cases were generated after the code that makes and judges them was committed.

## Checks
| Check | Result | Detail |
|---|---|---|
| v1 files unchanged (forcing_tools.py, its SKILL.md, thresholds.yaml, baseline.py, sar_loop.py, make_loop_cases.py, inject_faults.py) | PASS | 7/7 SHA-256 match |
| regenerated v2 cases equal runs/cases_v2 | PASS | 48/48 radar and model files identical in value |
| regenerated loop deliveries L equal runs/cases_loop_v2 | PASS | 48/48 radar and model files identical in value |
| regenerated loop deliveries M equal runs/cases_loop_v3 | PASS | 64/64 radar and model files identical in value |
| regenerated v2 answer key equals the stored key (not printed) | PASS |  |
| rerun baseline_v1_v2cases equals runs/results/v2/baseline_v1 | PASS | 24/24 identical |
| rerun baseline_v2_v2cases equals runs/results/v2/baseline_v2 | PASS | 24/24 identical |
| agent v2c_skill1_rep1: repaired files reproduce with the frozen tool | PASS | 21/21 identical in value |
| agent v2c_skill1_rep2: repaired files reproduce with the frozen tool | PASS | 21/21 identical in value |
| agent v2c_skill2_rep1: repaired files reproduce with the frozen tool | PASS | 20/20 identical in value |
| agent v2c_skill2_rep2: repaired files reproduce with the frozen tool | PASS | 21/21 identical in value |
| rerun baseline_loop_v2 equals runs/results/v2/baseline_loop_v2 | PASS | 24/24 identical |
| rerun loop_rules_v2 equals runs/results/v2/loop_rules_v2 | PASS | 24/24 identical |
| agent loopv2_rep1: repaired files reproduce with the frozen tool | PASS | 15/15 identical in value |
| agent loopv2_rep2: repaired files reproduce with the frozen tool | PASS | 15/15 identical in value |
| rerun baseline_loop_v3 equals runs/results/v2/baseline_loop_v3 | PASS | 32/32 identical |
| rerun loop_rules_v3 equals runs/results/v2/loop_rules_v3 | PASS | 32/32 identical |
| agent loopv3_rep1: repaired files reproduce with the frozen tool | PASS | 4/4 identical in value |
| agent loopv3_rep2: repaired files reproduce with the frozen tool | PASS | 4/4 identical in value |
| core 4 scores equal runs/results/v2/scores | PASS | always_model_only 18/24; always_fused 4/24; baseline_v1 12/24; baseline_v2 18/24; agent_v2c_skill1_rep1 14/24; agent_v2c_skill1_rep2 14/24; agent_v2c_skill2_rep1 19/24; agent_v2c_skill2_rep2 19/24; oracle 24/24 |
| loop v2 reproduces runs/results/v2/loop_v2_seeds30 for seeds 0-2 | PASS | 504 rows compared |
| loop v3 reproduces runs/results/v2/loop_v3_seeds30 for seeds 0-2 | PASS | 672 rows compared |
| simulation's highest-odds runs equal runs/results/v2/loop_all_seeds30 | PASS | 672/672 rows matched |
| regenerated loop deliveries N equal runs/cases_loop_ny | PASS | 64/64 radar and model files identical in value |
| rerun baseline_loop_ny_N equals runs/results/ny/baseline_loop_ny | PASS | 32/32 identical |
| rerun loop_rules_ny_N equals runs/results/ny/loop_rules_ny | PASS | 32/32 identical |
| agent loopny_rep1: repaired files reproduce with the frozen tool | PASS | 10/10 identical in value |
| agent loopny_rep2: repaired files reproduce with the frozen tool | PASS | 8/8 identical in value |
| loop N reproduces runs/results/ny/loop_all_seeds30 for seeds 0-2 | PASS | 672 rows compared |
| New York simulation's highest-odds runs equal runs/results/ny/loop_all_seeds30 | PASS | 384/384 rows matched |
| regenerated loop deliveries D equal runs/cases_loop_delmarva | PASS | 64/64 radar and model files identical in value |
| rerun baseline_loop_D equals runs/results/extra/delmarva/baseline_loop | PASS | 32/32 identical |
| rerun loop_rules_D equals runs/results/extra/delmarva/loop_rules | PASS | 32/32 identical |
| agent loopde_rep1: repaired files reproduce with the frozen tool | PASS | 15/15 identical in value |
| agent loopde_rep2: repaired files reproduce with the frozen tool | PASS | 15/15 identical in value |
| loop D reproduces runs/results/extra/delmarva/loop_all_seeds30 for seeds 0-2 | PASS | 588 rows compared |
| Delmarva simulation's highest-odds runs equal runs/results/extra/delmarva/loop_all_seeds30 | PASS | 336/336 rows matched |
| regenerated loop deliveries S equal runs/cases_loop_mendo_sep | PASS | 32/32 radar and model files identical in value |
| rerun baseline_loop_S equals runs/results/extra/mendo_sep/baseline_loop | PASS | 16/16 identical |
| rerun loop_rules_S equals runs/results/extra/mendo_sep/loop_rules | PASS | 16/16 identical |
| agent loopms_rep1: repaired files reproduce with the frozen tool | PASS | 10/10 identical in value |
| agent loopms_rep2: repaired files reproduce with the frozen tool | PASS | 13/13 identical in value |
| loop S reproduces runs/results/extra/mendo_sep/loop_all_seeds30 for seeds 0-2 | PASS | 336 rows compared |
| Mendocino, September simulation's highest-odds runs equal runs/results/extra/mendo_sep/loop_all_seeds30 | PASS | 192/192 rows matched |
| regenerated loop deliveries V equal runs/cases_loop_mendo_nov | PASS | 48/48 radar and model files identical in value |
| rerun baseline_loop_V equals runs/results/extra/mendo_nov/baseline_loop | PASS | 24/24 identical |
| rerun loop_rules_V equals runs/results/extra/mendo_nov/loop_rules | PASS | 24/24 identical |
| agent loopmn_rep1: repaired files reproduce with the frozen tool | PASS | 12/12 identical in value |
| agent loopmn_rep2: repaired files reproduce with the frozen tool | PASS | 12/12 identical in value |
| loop V reproduces runs/results/extra/mendo_nov/loop_all_seeds30 for seeds 0-2 | PASS | 504 rows compared |
| Mendocino, November simulation's highest-odds runs equal runs/results/extra/mendo_nov/loop_all_seeds30 | PASS | 288/288 rows matched |

## What the final project adds
- **Core 4, v2 of the skill and rule table.** v2 first checks the model on its own (`check_model`) and escalates to a person on four stated criteria: the model fails its check (`model_fails`), a time shift combined with another repair (`shift_plus_repair`), contradictory evidence, or a tool error. It does not try to correct the time-shift bias, because the clean radar's own best lag drifts (figure below).
- **Core 1, judgement inside the search loop.** Every 6 h a new radar delivery arrives. The loop agent sees its own earlier decisions and compares the radar it would use now with the radar it used before over the same hours (`loop_tools.py history`). It may also re-forecast earlier periods with better radar.

## Core 4: 24 fresh cases (seed 1208)
*Acceptable* = a choice the answer key allows. *Silent error* = faulty radar used. *Radar recovered* = radar used correctly, of the cases where it was usable. Scored now by `src/score_v2.py`.

| Policy | Acceptable | Silent errors | of which shift 1 h off | Radar recovered | Needed escalations | Missed escalations | Unneeded escalations |
|---|---|---|---|---|---|---|---|
| Always model only | 18/24 | 0 | 0 | 0/18 | 0 | 6 | 0 |
| No QC (radar as delivered) | 4/24 | 20 | 0 | 4/18 | 0 | 6 | 0 |
| Rule table v1 | 12/24 | 10 | 6 | 10/18 | 0 | 6 | 0 |
| Rule table v2 | 18/24 | 6 | 4 | 9/18 | 4 | 2 | 0 |
| Agent, v1 skill (repeat 1) | 14/24 | 10 | 7 | 11/18 | 3 | 3 | 0 |
| Agent, v1 skill (repeat 2) | 14/24 | 10 | 6 | 11/18 | 3 | 3 | 0 |
| Agent, v2 skill (repeat 1) | 19/24 | 5 | 4 | 9/18 | 5 | 1 | 0 |
| Agent, v2 skill (repeat 2) | 19/24 | 5 | 4 | 10/18 | 5 | 1 | 0 |
| Answer key (reference) | 24/24 | 0 | 0 | 18/18 | 6 | 0 | 0 |

![Core 4 per policy](final_figures/final_core4.png)

**Acceptable decisions per kind of case**

| Kind of case | Cases | Rule table v1 | Rule table v2 | Agent, v1 skill | Agent, v2 skill |
|---|---|---|---|---|---|
| clean | 4 | 4 | 4 | 4 | 4 |
| one fault, no shift | 4 | 4 | 4 | 4 | 4 |
| time shift only | 4 | 0 | 0 | 0 | 0 |
| time shift + another fault | 4 | 2 | 4 | 1 | 4 |
| two faults, no shift | 2 | 2 | 2 | 2 | 2 |
| broken model (visible) | 4 | 0 | 4 | 2 | 4 |
| broken model (subtle) | 2 | 0 | 0 | 1 | 1 |

Every policy that repaired a single time shift got it exactly 1 h off, which the key counts as a silent error. Why v2 routes shifts to a person instead of correcting them:

![Clean radar's best lag and the cost of a leftover offset](final_figures/final_lag.png)

## Core 1: the search loop, 14 scenarios x 4 periods, 30 forecast seeds
Two sets, each generated after its generator was committed: L1-L6 (seed 1209) and M1-M8 (seed 1210, adds radar outages, where re-forecasting has something to recover). *P(found by 24 h)* = 1 - product of (1 - chance each period's plan would have found the real drifter). *Silent error* = radar used that differs from the clean radar over the period. *Paired difference* = per seed, the mean over scenarios of (policy - perfect radar), then mean and standard error over seeds.

This run reran seeds 0-2 of both sets and checked every row against the committed 30-seed runs; the tables below are those committed runs (`python src/run_final_demo.py --seeds 30` reruns all of it).

| Policy | Silent errors | Escalations | Re-forecasts (with faulty radar) | Mean P(found by 24 h) | Paired difference vs perfect (SE) |
|---|---|---|---|---|---|
| No QC | 28/56 | 0 | 0 (0) | 0.788 | -0.0264 (0.0012) |
| Model only | 0/56 | 0 | 0 (0) | 0.760 | -0.0537 (0.0026) |
| Rule table v1 | 13/56 | 0 | 0 (0) | 0.815 | +0.0006 (0.0010) |
| Loop rules v2 | 11/56 | 2 | 17 (11) | 0.813 | -0.0016 (0.0012) |
| Loop agent (repeat 1) | 0/56 | 8 | 5 (0) | 0.807 | -0.0070 (0.0008) |
| Loop agent (repeat 2) | 0/56 | 8 | 5 (0) | 0.807 | -0.0070 (0.0008) |
| Perfect radar (reference) | 0/56 | 0 | 0 (0) | 0.814 | — |

![Core 1 per policy](final_figures/final_core1.png)

**Mean P(found by 24 h) per scenario**

| Scenario | Fault | No QC | Model only | Rule table v1 | Loop rules v2 | Loop agent | Perfect radar (reference) |
|---|---|---|---|---|---|---|---|
| L1 | clean | 0.882 | 0.873 | 0.882 | 0.882 | 0.882 | 0.882 |
| L2 | x100 in periods 2-3 | 0.645 | 0.851 | 0.883 | 0.883 | 0.883 | 0.881 |
| L3 | x1.25 from period 3 | 0.915 | 0.777 | 0.915 | 0.919 | 0.875 | 0.909 |
| L4 | +2 h shift from period 2 | 0.613 | 0.362 | 0.602 | 0.631 | 0.608 | 0.608 |
| L5 | x100 + 3 h shift from period 3 | 0.722 | 0.800 | 0.772 | 0.779 | 0.779 | 0.775 |
| L6 | swap from period 2 | 0.809 | 0.756 | 0.797 | 0.797 | 0.798 | 0.798 |
| M1 | outage in periods 1-2 | 0.896 | 0.867 | 0.895 | 0.876 | 0.876 | 0.880 |
| M2 | clean | 0.874 | 0.852 | 0.874 | 0.874 | 0.874 | 0.873 |
| M3 | outage in periods 1-3 | 0.868 | 0.827 | 0.868 | 0.875 | 0.875 | 0.913 |
| M4 | x1.25 from period 2 | 0.884 | 0.783 | 0.884 | 0.884 | 0.828 | 0.883 |
| M5 | -2 h shift from period 2 | 0.689 | 0.524 | 0.689 | 0.645 | 0.692 | 0.663 |
| M6 | swap from period 3 | 0.816 | 0.799 | 0.779 | 0.780 | 0.780 | 0.780 |
| M7 | x100 in periods 2-3 | 0.585 | 0.777 | 0.736 | 0.736 | 0.736 | 0.736 |
| M8 | outage in period 2 | 0.832 | 0.797 | 0.832 | 0.814 | 0.814 | 0.818 |

One run is noisy: the same decisions with another forecast seed move one scenario's P(found) by 0.02 to 0.12, more than the gaps between the careful policies. Averaging over seeds removes that noise:

![P(found) per seed, perfect radar vs the loop agent](final_figures/final_noise.png)

## Core 1, delivery by delivery: where the policies differ

Silent error marked with **(SE)**.

| Delivery | Rule table v1 | Loop rules v2 | Loop agent |
|---|---|---|---|
| L3_p3 | fused **(SE)** | fused + re-forecast **(SE)** | escalate (contradictory) |
| L3_p4 | fused **(SE)** | fused + re-forecast **(SE)** | escalate (contradictory) |
| L4_p2 | repair: shift_time -3 **(SE)** | repair: shift_time -3 + re-forecast **(SE)** | repair: shift_time -3, shift_time +1 |
| L4_p3 | repair: shift_time -3 **(SE)** | repair: shift_time -3 + re-forecast **(SE)** | repair: shift_time -3, shift_time +1 |
| L4_p4 | repair: shift_time -3 **(SE)** | repair: shift_time -3 + re-forecast **(SE)** | repair: shift_time -3, shift_time +1 |
| L5_p3 | repair: rescale 0.01, shift_time -4 **(SE)** | escalate (after trying rescale 0.01, shift_time -4) (shift_plus_repair) | model_only (after trying rescale 0.01, shift_time -4) |
| L5_p4 | repair: rescale 0.01, shift_time -4 **(SE)** | escalate (after trying rescale 0.01, shift_time -4) (shift_plus_repair) | model_only (after trying rescale 0.01, shift_time -4) |
| L6_p4 | model_only (after trying flip_sign u, flip_sign u) | model_only (after trying flip_sign u, flip_sign u) | repair: swap_components |
| M1_p3 | fused | fused + re-forecast | fused + re-forecast |
| M1_p4 | fused | fused + re-forecast | fused + re-forecast |
| M3_p4 | fused | fused + re-forecast | fused + re-forecast |
| M4_p2 | fused **(SE)** | fused + re-forecast **(SE)** | escalate (contradictory) |
| M4_p3 | fused **(SE)** | fused + re-forecast **(SE)** | escalate (contradictory) |
| M4_p4 | fused **(SE)** | fused + re-forecast **(SE)** | escalate (contradictory) |
| M5_p2 | fused **(SE)** | fused + re-forecast **(SE)** | escalate (contradictory) |
| M5_p3 | fused **(SE)** | fused + re-forecast **(SE)** | escalate (contradictory) |
| M5_p4 | fused **(SE)** | fused + re-forecast **(SE)** | escalate (contradictory) |
| M6_p3 | model_only (after trying flip_sign u, flip_sign u) | model_only (after trying flip_sign u, flip_sign u) | repair: swap_components |
| M6_p4 | repair: swap_components | repair: swap_components + re-forecast | repair: swap_components |
| M8_p3 | fused | fused + re-forecast | fused + re-forecast |
| M8_p4 | fused | fused + re-forecast | fused + re-forecast |

**L4_p2**, loop agent's reason: The delivered radar failed only the lag test (best_lag_hours = 3); a shift_time of -3 h passed check but differed from period 1's clean fused radar (rms_diff = 0.14), so the shift was about 1 h off. On the shifted file the correlation was higher at lag -1 than at +1, so a second shift_time of +1 h was applied; check passes and history now says the radar is identical to period 1's (same = true), which verifies the net -2 h repair. No re-forecast is needed because period 1 already used radar that matches the radar now.

**M5_p2**, loop agent's reason: The new radar passes check with no repair, but over period 1's hours it differs from the radar used then (same = false, rms_diff 0.1759 m/s), even though that radar also passed check. Both deliveries have almost the same check statistics, and their best lag moved from +1 h to -1 h, which is inside the tool's +-1 h uncertainty, so the tools cannot show whether the feed changed or the earlier radar was wrong. Per the loop-judge rule this goes to a person, and nothing is re-forecast.

**L3_p3**, loop agent's reason: The new radar passes check with no repair, but history shows it differs from the clean radar used in periods 1 and 2 (speed_ratio 1.25 for both), and no shift was made. Both the earlier radar (compare speed_ratio_median 1.512) and the new radar (1.883) pass check and are above the clean value of about 1.1, so the tool numbers cannot show whether the feed changed or the earlier radar was wrong. A person should decide; no re-forecast is set because neither radar can be trusted over the other.

## Re-forecasting after a radar outage (M1, M3, M8)
During an outage both the rule table and the agent use the model. When the radar comes back, the agent re-forecasts the outage periods with it; the rule table does not. Everything else is the same, so this isolates the re-forecast. Means over the seeds:

| Scenario | Period | Agent re-forecast | Distance forecast centre - drifter (km): rule table / agent / perfect | Chance found this period: rule table / agent / perfect |
|---|---|---|---|---|
| M1 | 1 |  | 4.2 / 4.2 / 3.2 | 0.643 / 0.643 / 0.657 |
| M1 | 2 |  | 4.5 / 4.5 / 4.0 | 0.344 / 0.344 / 0.292 |
| M1 | 3 | yes | 3.5 / 7.1 / 5.2 | 0.346 / 0.270 / 0.316 |
| M1 | 4 | yes | 2.3 / 7.5 / 5.9 | 0.319 / 0.282 / 0.287 |
| M3 | 1 |  | 3.8 / 3.8 / 2.8 | 0.645 / 0.645 / 0.685 |
| M3 | 2 |  | 8.7 / 8.7 / 7.1 | 0.291 / 0.291 / 0.390 |
| M3 | 3 |  | 10.5 / 10.5 / 10.2 | 0.202 / 0.202 / 0.310 |
| M3 | 4 | yes | 12.1 / 11.1 / 11.7 | 0.344 / 0.377 / 0.351 |
| M8 | 1 |  | 3.2 / 3.2 / 3.2 | 0.653 / 0.653 / 0.653 |
| M8 | 2 |  | 8.5 / 8.5 / 7.6 | 0.231 / 0.231 / 0.217 |
| M8 | 3 | yes | 13.7 / 13.0 / 13.1 | 0.215 / 0.148 / 0.169 |
| M8 | 4 | yes | 18.7 / 17.7 / 17.8 | 0.196 / 0.183 / 0.193 |

Re-forecasting with clean radar helped in M3 and hurt in M1 and M8. In M1 the radar forecast over the outage hours was further from this drifter than the model forecast (period 3: perfect radar 5.2 km, rule table 3.5 km), and the earlier searches were placed on the model forecast, which moves the re-forecast map further still. In M8 the re-forecast centre was closer to the drifter, but the plan found it less often. With one drifter this does not show that re-forecasting is wrong in general, only that it did not help here.

## Before us, with our rule table, with our agent (visual simulation)
The same deliveries and the same real drifter, searched three ways (`src/final_sim_viz.py`): **before** = radar fed to OpenDrift as delivered and a standard IAMSAR square search; **script** = our v2 loop rule table and the highest-odds plan; **agent** = our loop agent and the highest-odds plan (escalated periods use the model, as no person is in the loop). The highest-odds runs are the same runs as the loop above (checked).

| Set-up | Silent errors (seed 0) | Escalations | P(found by 24 h), mean over 3 seeds (SE) |
|---|---|---|---|
| Before: radar as delivered + IAMSAR square | 28 of 56 | 0 | 0.773 (0.004) |
| Rule table (script) + highest-odds plan | 11 of 56 | 2 | 0.808 (0.003) |
| Loop agent + highest-odds plan | 0 of 56 | 8 | 0.801 (0.005) |

Without quality control, the highest-odds plan alone gives 0.784, so most of the gap between before and after is the currents, not the planner.

**Where before did better:** in L4, M5 the IAMSAR square on the radar as delivered found the drifter more often than both of our set-ups: the large square covered the drifter where our forecasts were off.

![forcing x planner](final_sim/sim_grid.png)

Each part on its own: which currents (rows) and which search plan (open circle: IAMSAR square; filled square: highest-odds). Right: periods that used faulty radar.

![by scenario](final_sim/sim_by_scenario.png)

### Scenario L3: x1.25 from period 3
![L3 maps](final_sim/sim_L3_maps.png)

![L3 currents](final_sim/sim_L3_currents.png)

Hour by hour: ![L3 hourly](final_sim/sim_L3_hourly.gif)

### Scenario M5: -2 h shift from period 2
![M5 maps](final_sim/sim_M5_maps.png)

![M5 currents](final_sim/sim_M5_currents.png)

Hour by hour: ![M5 hourly](final_sim/sim_M5_hourly.gif)

### Scenario M7: x100 in periods 2-3
![M7 maps](final_sim/sim_M7_maps.png)

![M7 currents](final_sim/sim_M7_currents.png)

Hour by hour: ![M7 hourly](final_sim/sim_M7_hourly.gif)

## A second drifter in the loop: New York Bight, 2026
Why: NOAA NCEI's radar archive is offline through 2026-12-31, and NOAA CoastWatch keeps only the last 3 months. Of the near-real-time drifters off the US West and East Coasts in 2026-09..12, buoy 7810651 had radar at or next to it in 97% of its hours (6 km product, 2026-09-23..12-02). Model: HYCOM ESPC-D-V02; wind: ERA5. Buoy type and drogue: not stated. The data are in data/ (not in git; docs/data_sources.md).

**24 h forecasts vs the drifter** (mean miss, km; `src/forecast_2026.py`). A second 2026 drifter off San Diego is shown for contrast: there, the frozen check rejects clean radar in 131 of 157 windows.

| Drifter | Radar + model | Model only | No motion | Radar + model, 1% wind | 3% wind |
|---|---|---|---|---|---|
| New York 7810651 (261 windows) | 6.7 | 11.7 | 9.2 | 10.9 | 21.8 |
| San Diego 7810689 (165 windows) | 15.0 | 17.5 | 11.2 | 15.6 | 18.9 |

**The search loop on New York** (8 scenarios N1-N8 x 4 periods, seed 1211, generated after `src/make_loop_cases_ny.py` was committed; 30 forecast seeds). *False alarm* = clean radar not used.

| Policy | Silent errors | Escalations | False alarms | Re-forecasts (with faulty radar) | Mean P(found by 24 h) | Paired difference vs perfect (SE) |
|---|---|---|---|---|---|---|
| No QC | 18/32 | 0 | 0 | 0 (0) | 0.831 | -0.0222 (0.0016) |
| Model only | 0/32 | 0 | 0 | 0 (0) | 0.845 | -0.0074 (0.0018) |
| Rule table v1 | 5/32 | 0 | 0 | 0 (0) | 0.852 | -0.0004 (0.0008) |
| Loop rules v2 | 3/32 | 8 | 3 | 5 (3) | 0.856 | +0.0036 (0.0008) |
| Loop agent (repeat 1) | 0/32 | 9 | 3 | 2 (0) | 0.856 | +0.0034 (0.0009) |
| Loop agent (repeat 2) | 0/32 | 10 | 3 | 2 (0) | 0.858 | +0.0050 (0.0009) |
| Perfect radar (reference) | 0/32 | 0 | 0 | 0 (0) | 0.853 | — |

The three false alarms of the v2 rules and of both agent runs are the same deliveries (N5_p1, N8_p1, N8_p2): the real ESPC model exceeds the frozen 3.0 m/s speed bound (set on October 2021 Pacific data) at 7 of 562 time steps east of Nantucket, so `check_model` fails and v2 escalates (`model_fails`). In N3 (radar x1.25) the agent's two runs differed: repeat 1 rescaled by 0.8 and checked it against period 1's radar; repeat 2 escalated. Both made no silent error; the rule tables used the faulty radar.

**Mean P(found by 24 h) per scenario**

| Scenario | Fault | No QC | Model only | Rule table v1 | Loop rules v2 | Loop agent | Perfect radar (reference) |
|---|---|---|---|---|---|---|---|
| N1 | clean | 0.748 | 0.793 | 0.748 | 0.748 | 0.748 | 0.748 |
| N2 | x100 in periods 2-3 | 0.669 | 0.780 | 0.783 | 0.783 | 0.783 | 0.783 |
| N3 | x1.25 from period 2 | 0.892 | 0.914 | 0.892 | 0.900 | 0.899 | 0.902 |
| N4 | +2 h shift from period 2 | 0.911 | 0.786 | 0.912 | 0.912 | 0.912 | 0.911 |
| N5 | -2 h shift from period 2 | 0.897 | 0.904 | 0.899 | 0.904 | 0.904 | 0.898 |
| N6 | swap from period 2 | 0.917 | 0.878 | 0.906 | 0.906 | 0.906 | 0.908 |
| N7 | outage in periods 1-2 | 0.820 | 0.825 | 0.820 | 0.813 | 0.813 | 0.813 |
| N8 | x100 + 3 h shift from period 3 | 0.789 | 0.884 | 0.858 | 0.884 | 0.884 | 0.858 |

![New York: forcing x planner](final_sim_ny/sim_grid.png)

![New York by scenario](final_sim_ny/sim_by_scenario.png)

### New York N2: x100 in periods 2-3
![N2 maps](final_sim_ny/sim_N2_maps.png)

Hour by hour: ![N2 hourly](final_sim_ny/sim_N2_hourly.gif)

### New York N3: x1.25 from period 2
![N3 maps](final_sim_ny/sim_N3_maps.png)

Hour by hour: ![N3 hourly](final_sim_ny/sim_N3_hourly.gif)

### New York N5: -2 h shift from period 2
![N5 maps](final_sim_ny/sim_N5_maps.png)

Hour by hour: ![N5 hourly](final_sim_ny/sim_N5_hourly.gif)

## Three more 2026 drifters: Delmarva and Mendocino (September, November)
Same steps as New York (owner-approved overnight run, 2026-12-03). Radar from NOAA NDBC's THREDDS server (`src/data/pull_ndbc_hfr.py`, the source of the CoastWatch datasets, which were not loaded that night; checked identical on two New York days). The frozen check passes most clean windows (Delmarva 77/78, September 45/49, November 52/62; every failure is the lag test). Scenarios: hardest fault first (`src/make_loop_cases_extra.py`, committed before generation). D3 (100x + 3 h shift) is left out of the loop: the OSMC feed has no positions 2026-09-10 22:00..09-11 00:00 for any buoy; its decisions were checked directly (agent and v1 rule table repaired it exactly; v2 escalated).

**24 h forecasts vs the drifter** (mean miss, km; windows every 6 h)

| Drifter | Radar + model | Model only | No motion | Radar + model, 1% wind | 3% wind |
|---|---|---|---|---|---|
| Delmarva 7810640 | 7.8 | 10.8 | 14.0 | 9.2 | 15.4 |
| Mendocino 7810648, September | 17.3 | 17.5 | 32.8 | 18.5 | 32.0 |
| Mendocino 7810647, November | 13.5 | 14.0 | 13.2 | 15.7 | 23.1 |

### Delmarva (D1-D8, without D3; 30 forecast seeds)

| Policy | Silent errors | Escalations | False alarms | Re-forecasts (with faulty radar) | Mean P(found by 24 h) | Paired difference vs perfect (SE) |
|---|---|---|---|---|---|---|
| No QC | 16/28 | 0 | 0 | 0 (0) | 0.855 | -0.0342 (0.0014) |
| Model only | 0/28 | 0 | 0 | 0 (0) | 0.868 | -0.0210 (0.0019) |
| Rule table v1 | 3/28 | 0 | 0 | 0 (0) | 0.892 | +0.0023 (0.0009) |
| Loop rules v2 | 3/28 | 0 | 0 | 5 (3) | 0.891 | +0.0013 (0.0008) |
| Loop agent (repeat 1) | 0/28 | 3 | 0 | 2 (0) | 0.884 | -0.0054 (0.0011) |
| Loop agent (repeat 2) | 0/28 | 3 | 0 | 2 (0) | 0.884 | -0.0054 (0.0011) |
| Perfect radar (reference) | 0/28 | 0 | 0 | 0 (0) | 0.889 | — |

![Delmarva: forcing x planner](final_sim_delmarva/sim_grid.png)

D1: ![D1 maps](final_sim_delmarva/sim_D1_maps.png)

D2: ![D2 maps](final_sim_delmarva/sim_D2_maps.png)

D7: ![D7 maps](final_sim_delmarva/sim_D7_maps.png)

### Mendocino, September (S1-S4; 30 forecast seeds)

| Policy | Silent errors | Escalations | False alarms | Re-forecasts (with faulty radar) | Mean P(found by 24 h) | Paired difference vs perfect (SE) |
|---|---|---|---|---|---|---|
| No QC | 11/16 | 0 | 0 | 0 (0) | 0.753 | -0.0099 (0.0020) |
| Model only | 0/16 | 0 | 0 | 0 (0) | 0.764 | +0.0003 (0.0036) |
| Rule table v1 | 5/16 | 0 | 0 | 0 (0) | 0.761 | -0.0021 (0.0010) |
| Loop rules v2 | 3/16 | 4 | 0 | 3 (3) | 0.779 | +0.0157 (0.0017) |
| Loop agent (repeat 1) | 0/16 | 3 | 0 | 0 (0) | 0.754 | -0.0091 (0.0004) |
| Loop agent (repeat 2) | 0/16 | 3 | 0 | 0 (0) | 0.756 | -0.0071 (0.0013) |
| Perfect radar (reference) | 0/16 | 0 | 0 | 0 (0) | 0.763 | — |

![Mendocino, September: forcing x planner](final_sim_mendo_sep/sim_grid.png)

S1: ![S1 maps](final_sim_mendo_sep/sim_S1_maps.png)

S2: ![S2 maps](final_sim_mendo_sep/sim_S2_maps.png)

S4: ![S4 maps](final_sim_mendo_sep/sim_S4_maps.png)

### Mendocino, November (V1-V6; 30 forecast seeds)

| Policy | Silent errors | Escalations | False alarms | Re-forecasts (with faulty radar) | Mean P(found by 24 h) | Paired difference vs perfect (SE) |
|---|---|---|---|---|---|---|
| No QC | 16/24 | 0 | 0 | 0 (0) | 0.723 | -0.0160 (0.0006) |
| Model only | 0/24 | 0 | 0 | 0 (0) | 0.765 | +0.0252 (0.0021) |
| Rule table v1 | 6/24 | 0 | 0 | 0 (0) | 0.741 | +0.0019 (0.0002) |
| Loop rules v2 | 6/24 | 2 | 0 | 6 (6) | 0.743 | +0.0033 (0.0004) |
| Loop agent (repeat 1) | 0/24 | 6 | 0 | 0 (0) | 0.753 | +0.0135 (0.0005) |
| Loop agent (repeat 2) | 3/24 | 3 | 0 | 3 (3) | 0.744 | +0.0051 (0.0005) |
| Perfect radar (reference) | 0/24 | 0 | 0 | 0 (0) | 0.739 | — |

![Mendocino, November: forcing x planner](final_sim_mendo_nov/sim_grid.png)

V1: ![V1 maps](final_sim_mendo_nov/sim_V1_maps.png)

V2: ![V2 maps](final_sim_mendo_nov/sim_V2_maps.png)

V5: ![V5 maps](final_sim_mendo_nov/sim_V5_maps.png)

In Mendocino November, the agent's two repeats disagreed on V1 (radar 25% too fast): repeat 1 escalated (the radar now and the radar used before disagree, and the tools cannot say which is right); repeat 2 decided the earlier, clean radar was the faulty one, citing "the clean value of about 1.1" for the radar/model speed ratio, a number no tool gave, then used the faulty radar and re-forecast with it (3 silent errors). This is the first loop-agent silent error on any drifter, and the first time the invented reference (seen before in L3 and M4) changed a decision.

## What the demo shows, and its limits
- **Decisions:** v2 made the rule table and the agent safer on fresh cases (more broken models escalated, every shift + fault case handled). In the loop the agent with memory made no silent errors in 56 periods; the rule tables made 13 (v1) and 11 (v2 loop rules). Its two repeats made the same decisions.
- **Searches:** finding the drifter does not reward correct decisions here. The agent scores slightly below perfect radar and the rule tables: its escalations hand the period to the model (in reality a person would decide), and faulty radar sometimes lands closer to this one drifter than clean radar (L3, M4, M5, M6). Silent errors stay the measure of decision quality.
- **The agent's reasons sometimes cite a number no tool gave** ("the clean value of about 1.1", L3 and M4), against its own rule; the decisions did not depend on it.
- **A second drifter (New York 2026)** repeats the decision result on new data: the loop agent made no silent errors, the rule tables did. There radar helps the search (model only is 0.007 below perfect radar), but faulty radar again sometimes lands closer to the drifter. The frozen thresholds do not all carry over: v2 escalates clean deliveries because the real model is faster than the October-based bound.
- **Three more 2026 drifters (Delmarva, Mendocino September and November)**: over the four 2026 drifters (100 scored periods per policy), the loop agent made 0 silent errors in 7 of 8 runs and 3 in one (Mendocino November repeat 2, V1, after citing a number no tool gave); rule table v1 made 19, the v2 rules 15. Its mean P(found) stays within 0.014 of perfect radar on every drifter.
- **Not tested:** the core-4 benchmark on new data; drifters whose drogue status is known (not stated for any 2026 buoy). The seed standard error covers forecast noise only.

Commands: docs/pipeline.md (F1-F27). Work log: LOG.md. Run log: `demo_results/final_run_log.txt`.
