# Final project demo: v2 skill and rule table (core 4), agent judgement in the search loop (core 1)

Written by `python src/run_final_demo.py` at commit `f141143`. No Claude calls: the agents' saved decisions are replayed and their repaired files rebuilt with the frozen tool. All cases were generated after the code that makes and judges them was committed.

## Checks
| Check | Result | Detail |
|---|---|---|
| v1 files unchanged (forcing_tools.py, its SKILL.md, thresholds.yaml, baseline.py, sar_loop.py, make_loop_cases.py, inject_faults.py) | PASS | 7/7 SHA-256 match |
| regenerated v2 cases equal runs/cases_v2 | PASS | 48/48 radar and model files identical in value |
| regenerated loop deliveries equal runs/cases_loop_v2 | PASS | 48/48 radar and model files identical in value |
| regenerated v2 answer key equals the stored key (not printed) | PASS |  |
| rerun baseline_v1_v2cases equals runs/results/v2/baseline_v1 | PASS | 24/24 identical |
| rerun baseline_v2_v2cases equals runs/results/v2/baseline_v2 | PASS | 24/24 identical |
| rerun baseline_loop_v2 equals runs/results/v2/baseline_loop_v2 | PASS | 24/24 identical |
| rerun loop_rules_v2 equals runs/results/v2/loop_rules_v2 | PASS | 24/24 identical |
| agent v2c_skill1_rep1: repaired files reproduce with the frozen tool | PASS | 21/21 identical in value |
| agent v2c_skill1_rep2: repaired files reproduce with the frozen tool | PASS | 21/21 identical in value |
| agent v2c_skill2_rep1: repaired files reproduce with the frozen tool | PASS | 20/20 identical in value |
| agent v2c_skill2_rep2: repaired files reproduce with the frozen tool | PASS | 21/21 identical in value |
| agent loopv2_rep1: repaired files reproduce with the frozen tool | PASS | 15/15 identical in value |
| agent loopv2_rep2: repaired files reproduce with the frozen tool | PASS | 15/15 identical in value |
| core 4 scores equal runs/results/v2/scores | PASS | always_model_only 18/24; always_fused 4/24; baseline_v1 12/24; baseline_v2 18/24; agent_v2c_skill1_rep1 14/24; agent_v2c_skill1_rep2 14/24; agent_v2c_skill2_rep1 19/24; agent_v2c_skill2_rep2 19/24; oracle 24/24 |
| loop reproduces runs/results/v2/loop_v2_seeds30 for seeds 0-2 | PASS | 504 rows compared |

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

## Core 1: the search loop, 6 scenarios x 4 periods (seed 1209), 30 forecast seeds
*P(found by 24 h)* = 1 - product of (1 - chance each period's plan would have found the real drifter). *Silent error* = radar used that differs from the clean radar over the period. *Paired difference* = per seed, the mean over scenarios of (policy - perfect radar), then mean and standard error over seeds.

This run reran seeds 0-2 and checked every row against the committed 30-seed run; the tables below are that committed run (`python src/run_final_demo.py --seeds 30` reruns all of it).

| Policy | Silent errors (of 24) | Escalations | Re-forecasts (with faulty radar) | Mean P(found by 24 h) | Paired difference vs perfect (SE) |
|---|---|---|---|---|---|
| No QC | 12 | 0 | 0 (0) | 0.764 | -0.0447 (0.0020) |
| Model only | 0 | 0 | 0 (0) | 0.737 | -0.0724 (0.0038) |
| Rule table v1 | 7 | 0 | 0 (0) | 0.808 | -0.0005 (0.0015) |
| Loop rules v2 | 5 | 2 | 5 (5) | 0.815 | +0.0063 (0.0020) |
| Loop agent (repeat 1) | 0 | 2 | 0 (0) | 0.804 | -0.0046 (0.0007) |
| Loop agent (repeat 2) | 0 | 2 | 0 (0) | 0.804 | -0.0046 (0.0007) |
| Perfect radar (reference) | 0 | 0 | 0 (0) | 0.809 | — |

![Core 1 per policy](final_figures/final_core1.png)

**Mean P(found by 24 h) per scenario**

| Scenario | No QC | Model only | Rule table v1 | Loop rules v2 | Loop agent | Perfect radar (reference) |
|---|---|---|---|---|---|---|
| L1 | 0.882 | 0.873 | 0.882 | 0.882 | 0.882 | 0.882 |
| L2 | 0.645 | 0.851 | 0.883 | 0.883 | 0.883 | 0.881 |
| L3 | 0.915 | 0.777 | 0.915 | 0.919 | 0.875 | 0.909 |
| L4 | 0.613 | 0.362 | 0.602 | 0.631 | 0.608 | 0.608 |
| L5 | 0.722 | 0.800 | 0.772 | 0.779 | 0.779 | 0.775 |
| L6 | 0.809 | 0.756 | 0.797 | 0.797 | 0.798 | 0.798 |

One run is noisy: the same decisions with another forecast seed move one scenario's P(found) by 0.02 to 0.12, more than the gaps between the careful policies. Averaging over seeds removes that noise:

![P(found) per seed, perfect radar vs the loop agent](final_figures/final_noise.png)

## Core 1, delivery by delivery: where the policies differ

Silent error marked with **(SE)**. Scenario faults: L1 clean; L2 x100 in periods 2-3; L3 x1.25 from period 3; L4 +2 h shift from period 2; L5 x100 + 3 h shift from period 3; L6 swapped components from period 2.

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

**L4_p2**, loop agent's reason: The delivered radar failed only the lag test (best_lag_hours = 3); a shift_time of -3 h passed check but differed from period 1's clean fused radar (rms_diff = 0.14), so the shift was about 1 h off. On the shifted file the correlation was higher at lag -1 than at +1, so a second shift_time of +1 h was applied; check passes and history now says the radar is identical to period 1's (same = true), which verifies the net -2 h repair. No re-forecast is needed because period 1 already used radar that matches the radar now.

**L3_p3**, loop agent's reason: The new radar passes check with no repair, but history shows it differs from the clean radar used in periods 1 and 2 (speed_ratio 1.25 for both), and no shift was made. Both the earlier radar (compare speed_ratio_median 1.512) and the new radar (1.883) pass check and are above the clean value of about 1.1, so the tool numbers cannot show whether the feed changed or the earlier radar was wrong. A person should decide; no re-forecast is set because neither radar can be trusted over the other.

## What the demo shows, and its limits
- **Decisions:** v2 made the rule table and the agent safer on fresh cases (more broken models escalated, every shift + fault case handled), and in the loop the agent with memory made no silent errors.
- **Searches:** finding the drifter does not reward correct decisions in these scenarios. Faulty radar can land closer to this one drifter than clean radar (L3, L4), so silent errors stay the measure of decision quality.
- **Not tested:** a scenario where re-forecasting can help (the agent never had a reason to); more than one drifter and 6 scenarios (the seed standard error covers forecast noise only); the v2 skill on different data.

Commands: docs/pipeline.md (F1-F13). Work log: LOG.md. Run log: `demo_results/final_run_log.txt`.
