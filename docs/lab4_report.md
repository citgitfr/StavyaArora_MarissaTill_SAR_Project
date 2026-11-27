# Lab Report 4: text for sections C1, C2 and E (2026-11-26)

Draft text for the report template, written from files in `runs/results/` (named in each item). Sections A, B1 and
B2 are unchanged from the 2026-11-25 draft except where noted. All results are hindcasts (the forcing is known
afterwards) from overlapping 24 h windows; treat small differences as unconfirmed.

## Answers to the Lab 3 feedback
| Feedback | What we did | Where |
|---|---|---|
| Fair baseline, real-drifter validation, determinism, where the agent beats rules | Same tools for agent and rule table; second agent run of the search loop; repeat agreement 14/14, 8/8, 24/24; the agent wins on a broken model (escalated), a 180° rotation and two swapped deliveries | `runs/results/agent_value/`, `runs/results/loop_rep12/` |
| Compound faults, escalation evaluation, more drifters | 8 harder + 24 mid-stream loop cases; escalation classes and proposed always-escalate criteria; 24 drifters in 5 periods (2020-2022) | `docs/escalation.md`, `runs/results/drifter_windows/` |
| Current vs wind error | Windage 0-3%, Leeway and no-motion forecasts on 2,431 windows; residual velocity fitted against wind | `runs/results/drifter_windows/`, `runs/results/error_split/` |

## B1 addition (one sentence for the diagram)
OpenDrift box: add "or Leeway (person in water, PIW-1)". Sentence: *The forecast can also run OpenDrift's Leeway model
for a person in the water, driven by the same currents and ERA5 wind.*

## C1 · How did this agent system empower our research?
- **It keeps a search as good as perfect data while faulty data stream in.** Search loop, 6 scenarios × 4 periods,
  radar faults starting mid-stream; mean chance the real drifter was found by 24 h: agent 0.867 in both runs, perfect
  radar 0.866, rule table 0.852, no QC 0.824 (13 silent errors), model only 0.806. The agent repaired two swapped
  deliveries the rule table threw away (that scenario 0.761 vs 0.674). Cost: $5.21 and $5.35 per 24-case run.
  (`runs/results/loop_rep12/summary.json`)
- **It is consistent and escalates only when needed.** Two independent runs made the same choice and repairs on 14/14
  single-fault, 8/8 harder and 24/24 loop cases. It escalated once in 70 decisions, on the only case with no safe
  automatic choice (a broken model file); the rule table forecast that case 180 km off. Radar recovered: 6 vs 5 of the
  harder cases, 22 vs 20 of the loop deliveries. (`runs/results/agent_value/`, `docs/escalation.md`)
- **It let us test wind on many more drifters quickly, and the answer was "current first".** Along 24 drifters in 5
  periods (2,431 forecasts of 24 h), the HYCOM current with no windage gave the smallest mean miss (13.0 km); every
  added windage made it worse (0.5%: 14.5, 1%: 16.4, 2%: 20.9, 3%: 26.0 km), and 0% was the best windage for 25 of
  27 drifter-periods. A no-motion guess missed by 13.7 km, so the model current only beats "it did not move" in
  half the windows (50.3%). (`runs/results/drifter_windows/summary.csv`)
- **Separating current and wind error.** Method: take the drifter's velocity minus the model current at the same
  place and hour (the residual), and fit it to the 10 m wind as r = aW (complex least squares; |a| is the windage,
  arg a its angle to the wind, R² the share of residual variance wind explains). Result: R² 0.04 hourly and 0.05 daily
  over all drifters (at most 0.17 in one period), fitted at 1.2% but about 150° from the wind, i.e. the model current
  already moves water downwind faster than the drifters did. The 24 h errors agree: with 0% windage the forecast ends
  5.5 km downwind of the drifter on average, and the cross-wind error is only 3.4 km. So current error dominates;
  adding wind on top of HYCOM double-counts it. (`runs/results/error_split/fits.csv`)

**Caveats for C1.** Most drifters kept their drogue (15 m); only 2 to 4 of the 24 had lost it during these periods, so they feel little
wind; a person in the water or a boat would. The Leeway model (person in water) missed by 17.0 km and lost to 0%
windage in 81% of windows, but our drifters are not people, so this is not a test of Leeway. Only the October period
has radar (radar + model 17.0 km on that drifter vs 20.3 km for the model alone).

## C2 · Where did the system break, and where was our input mandatory?
1. **OpenDrift stretched radar into gaps (Lab 3 wording corrected).** "Radar where it has data, else the model" was
   really 56% radar, 40% radar copied into holes up to 30 km away, and 3% model. README and the demo now say so;
   `blend.py` builds one gap-free file instead.
2. **Lag bias gives silent errors, for the agent and the rule table alike.** A ×100 + 3 h fault was repaired with a
   −4 h shift; `check` passes because a 1 h offset is below what it can see. Fixing it needs a versioned v2 tested on
   fresh cases, not an edit after seeing results. We proposed v2 escalation criteria (`docs/escalation.md`).
3. **The frozen check fails clean data on short slices.** On 24 h slices it often rejects clean radar; the loop uses
   72 h deliveries (19 of 21 clean slices pass, every planted fault caught). One clean slice is still a false alarm.
4. **A silent fallback in our own pipeline.** When repaired radar files were missing, the loop quietly used the model
   and produced plausible but wrong numbers. We caught it by comparing with the committed run; the loop now refuses
   to run if any repaired file is missing.
5. **A test that leaked the answer.** Using the drifter's own first hours as a marker buoy cut the miss from 19.8 to
   11.7 km; with a separate real drifter as the marker the correction made forecasts worse (8.0 to 11.0 km).
6. **Walls only people can set:** answer keys and the drifter's test period out of the agent's workspace, frozen
   tools and thresholds, approval of permission changes, the ERA5 licence and key, and every download.

## E · Plan until the final report
| Step | What | Owner | Date |
|---|---|---|---|
| 1 | Agent judgement inside the loop: per period, trust the radar now or not, re-forecast or only update, escalate on contradictory evidence; more scenarios and fault seeds, with confidence intervals | [owner] | [date] |
| 2 | Lag-bias fix and the escalation criteria as a versioned v2 of the skill and baseline, tested on fresh cases | [owner] | [date] |
| 3 | Uncertainty learned from the 24 drifters (spread that matches the 13 km misses) so a planner can beat the IAMSAR square | [owner] | [date] |
| 4 | Radar for the new periods once NOAA's server is back; repeat the drifter study with radar | [owner] | [date] |

**Risks.** Few independent drifters and overlapping windows; mostly drogued drifters (wind and Leeway untested for real
SAR objects); hindcast forcing; NOAA's radar server down since 2026-11-25.

## AI usage disclosure (add to the 2026-11-25 text)
2026-11-26: Claude Code (Opus 5.5) added the Leeway option, a second loop agent run, the agent-value and escalation
review, the multi-drifter window study and the current-vs-wind error split, corrected the Lab 3 wording, and drafted
this text, the README status and the slides. We set up the CDS key, accepted the ERA5 licence, installed packages,
approved the plan and review the results in the pull request.
