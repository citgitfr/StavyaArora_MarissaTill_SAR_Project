# Lab 4 demo: cleaning agent vs rule table in the search loop

Written by `python src/run_lab4_demo.py` at commit `9d7d411`. No Claude calls: the agent's saved decisions are replayed. One real drifter (October 2021), 6 scenarios x 4 periods of 6 h, radar faults starting mid-stream. Small differences come from 6 overlapping scenarios; there are no confidence intervals.

## Checks
| Check | Result | Detail |
|---|---|---|
| loop: rerun baseline equals runs/results/baseline_loop | PASS | 24/24 identical |
| loop: agent loop_rep1 repaired files reproduce with the frozen tool | PASS | 15/15 identical in value |
| loop: agent loop_rep2 repaired files reproduce with the frozen tool | PASS | 15/15 identical in value |
| agent repeat agreement loop_rep1 vs loop_rep2 | PASS | 24/24 identical |
| loop reproduces runs/results/loop_rep12/summary.json | PASS | no_qc 0.8241, model_only 0.8062, scripted 0.8522, agent_loop_rep1 0.8668, agent_loop_rep2 0.8668, perfect 0.8662 |

## What happens to each radar delivery
1. **Decide:** the rule table and the agent each choose fused / repair / model_only / escalate, using the same frozen tools.
2. **Forcing:** approved radar becomes one file with radar where it has data and the model elsewhere; otherwise the model alone.
3. **Forecast:** OpenDrift, 500 particles, currents only, K = 1600 m2/s.
4. **Search:** highest-odds plan, 3 assets (333.6 km2 per period), scored at the real drifter's position; the odds are lowered where nothing was found.

![Lab 3 vs Lab 4 per policy](lab4_figures/lab4_lab3_vs_lab4.png)

## Result per policy (6 scenarios x 4 periods)
*Chance found by 24 h* = 1 - product of (1 - chance each period's plan would have found the drifter). *Silent error* = radar used that differs from the clean radar. *False alarm* = clean radar not used.

| Policy | Chance found by 24 h | Radar periods (of 24) | Silent errors | False alarms | Escalations | Cost |
|---|---|---|---|---|---|---|
| No QC (radar as delivered) | 0.824 | 24 | 13 | 0 | 0 | $0 |
| Model only | 0.806 | 0 | 0 | 0 | 0 | $0 |
| Rule table | 0.852 | 21 | 1 | 1 | 0 | $0 |
| Claude agent (loop_rep1) | 0.867 | 23 | 1 | 1 | 0 | $5.21 |
| Claude agent (loop_rep2) | 0.867 | 23 | 1 | 1 | 0 | $5.35 |
| Perfect radar (reference) | 0.866 | 24 | 0 | 0 | 0 | $0 |

## Chance found by 24 h, per scenario
| Scenario | No QC (radar as delivered) | Model only | Rule table | Claude agent (loop_rep1) | Claude agent (loop_rep2) | Perfect radar (reference) |
|---|---|---|---|---|---|---|
| S1 | 0.908 | 0.859 | 0.892 | 0.892 | 0.892 | 0.908 |
| S2 | 0.646 | 0.907 | 0.859 | 0.859 | 0.859 | 0.859 |
| S3 | 0.778 | 0.875 | 0.859 | 0.859 | 0.859 | 0.845 |
| S4 | 0.892 | 0.841 | 0.908 | 0.908 | 0.908 | 0.908 |
| S5 | 0.927 | 0.844 | 0.922 | 0.922 | 0.922 | 0.916 |
| S6 | 0.793 | 0.511 | 0.674 | 0.761 | 0.761 | 0.761 |

## Agent vs rule table, delivery by delivery
Same decision on 22 of 24 deliveries. Where they differ:

| Delivery | Scenario | Period | Rule table | Agent | Rule table silent error | Agent silent error |
|---|---|---|---|---|---|---|
| case12 | S6 | 2 | model_only (after trying flip_sign(u), flip_sign(u)) | repair: swap_components | no | no |
| case13 | S6 | 4 | model_only (after trying flip_sign(u), flip_sign(u)) | repair: swap_components | no | no |

## Best case for the agent: scenario S6 (+0.087 chance found)

| Period | Delivery | Policy | Choice | Radar used | Silent error | Found this period | Found so far |
|---|---|---|---|---|---|---|---|
| 1 | case14 | Rule table | fused | True | False | 0.599 | 0.599 |
| 2 | case12 | Rule table | model_only | False | False | 0.046 | 0.645 |
| 3 | case23 | Rule table | repair | True | False | 0.014 | 0.659 |
| 4 | case13 | Rule table | model_only | False | False | 0.015 | 0.674 |
| 1 | case14 | Claude agent (loop_rep1) | fused | True | False | 0.599 | 0.599 |
| 2 | case12 | Claude agent (loop_rep1) | repair | True | False | 0.111 | 0.710 |
| 3 | case23 | Claude agent (loop_rep1) | repair | True | False | 0.005 | 0.715 |
| 4 | case13 | Claude agent (loop_rep1) | repair | True | False | 0.045 | 0.761 |

**case12**, agent's reason: The swapped correlation (0.3484) was far above the direct correlations, and the lag curve was nearly flat (0.06107 at lag 0 vs 0.0657 at lag 3), so the radar u and v looked swapped and the lag failure was a side effect. After swap_components every check test passes, so the repaired radar is used.
**case12**, rule table's reason: check still fails after 2 repairs.

**case13**, agent's reason: Only the correlation_sign test failed, and the swapped correlation (0.3586) was far above the direct correlations, which points to radar u and v being swapped. After swap_components the check passes (corr_u 0.3418, corr_v 0.3753), so the repaired radar file runs/work/agent/case13/radar_repaired.nc should be used for fused forcing.
**case13**, rule table's reason: check still fails after 2 repairs.

Blue: probability map from the forecast; orange: the cells the plan searches; star: where the drifter really was. Each period the odds drop where the search found nothing.

![Search maps, scenario S6](lab4_figures/lab4_search_S6.png)

The same search hour by hour, as it would unfold: particles drift with the currents each side approved, a search every 6 h, and the odds fade where nothing was found:

![Search, scenario S6, hour by hour](lab4_figures/lab4_search_S6_hourly.gif)

Same forecast and effort, two ways to plan the search (here the square happened to cover the drifter slightly better; over the whole loop the highest-odds plan wins, 0.867 vs 0.810):

![Greedy vs IAMSAR plan](lab4_figures/lab4_planners_S6.png)

## Where the agent still fails
| Delivery | Scenario | Period | Agent | Rule table | Problem |
|---|---|---|---|---|---|
| case21 | S1 | 1 | model_only | model_only | false alarm |
| case17 | S5 | 4 | repair: rescale(0.01), shift_time(-4) | repair: rescale(0.01), shift_time(-4) | silent error |

## Forecast and probability maps across 24 drifters
![Wind vs miss](lab4_figures/lab4_wind.png)

![Spread calibration](lab4_figures/lab4_spread.png)

More Lab 4 results (blend recipes, IAMSAR vs greedy, wind): README.md and LOG.md. Run log: `demo_results/lab4_run_log.txt`.
