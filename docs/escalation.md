# Escalation review (Lab 4)

Which escalations in our runs were needed, which were not, which were missed, and which faults should always go to a
person. Every count comes from `python src/agent_value.py --loop runs/results/loop_rep12`
(`runs/results/agent_value/`), which re-reads decisions that were already scored; nothing was re-decided.

## What the runs contain
| Set | Decisions per policy | Judged against | Agent repeats |
|---|---|---|---|
| Single-fault (October, Lab 3) | 14 | hidden answer key | 1 (`oct_rep1`); August: `rep1` = `rep2` on 14/14 |
| Harder (October, Lab 3) | 8: two faults at once, rotations, a faulty model | hidden answer key | 2 (`cmp_rep1`, `cmp_rep2`) |
| Search loop (Lab 4) | 24 radar deliveries, faults starting mid-stream | the clean radar (no key) | 2 (`loop_rep1`, `loop_rep2`) |

## Results
| Class | Agent (every run) | Rule table |
|---|---|---|
| Needed escalation, escalated | 1 of 1 (harder case07, faulty model; both repeats) | 0 of 1 |
| Needed escalation, missed | 0 | 1 (case07: repaired good radar, then forecast with the broken model, 180 km off) |
| Escalated when not needed | 0 | 0 |
| Silent error (fault let through) | 1 (loop case17) | 1 (loop case17) |
| False alarm (clean radar rejected) | 1 (loop case21) | 1 (loop case21) |

The agent escalated exactly once in 70 decisions (14 + 8 + 8 + 24 + 24), and that once was the only case where no
automatic choice was safe. **Caveat:** the benchmarks hold only one escalate-only case, so this is a weak test of
escalation; it shows the agent does not over-escalate, not that it reliably escalates.

## The cases that went wrong (agent and rule table alike)
- **Loop case17 (×100 + 3 h shift): silent error.** Both agent runs and the rule table chose `rescale 0.01` then
  `shift_time -4`, and `check` passed. The correct shift was −3 h. The lag estimate is biased by the clean data's own
  −1 h best lag, and a 1 h residual is below what the frozen lag test can see (known since 2026-11-15). Nothing in the
  evidence looked wrong, so neither policy had a reason to escalate.
- **Loop case21 (clean delivery ending 2021-10-23 18:00): false alarm.** It fails `speed_ratio` (2.14) and
  correlation (corr_v 0.09). Both agent runs explained that no menu repair fits and chose `model_only`. The
  radar is lost, but nothing unsafe happens.
- **Harder case05 (radar rotated 90°): radar lost, not a safety error.** No repair on the menu is a 90° rotation; the
  agent tried a time shift, then chose `model_only` (both repeats), the same as the rule table.

## Criteria: which fault types should go to a person
These are proposed for a versioned v2 of the skill and baseline, to be tested on fresh cases. The frozen Lab 3 and
Lab 4 pieces (`forcing_tools.py`, `configs/thresholds.yaml`, `src/baseline.py`, `SKILL.md`) stay unchanged.

**Always escalate: there is no safe automatic choice**
1. **The model fails its own sanity checks** (speeds above the speed bound, unit mismatch, fill values). `model_only`
   is the fallback for every bad radar, so a broken model breaks every option. Evidence: harder case07.
2. **Radar and model both fail, or the model has gaps or a time offset** over the forecast period. Same reason:
   nothing trustworthy is left. Not yet in any benchmark.

**Escalate, or require a person to confirm, before using the radar: a repair could pass `check` but be wrong**
3. **A time-shift repair combined with any other repair** (a compound fault that includes a lag). The ±1 h bias in the
   lag estimate is invisible to `check`. Evidence: loop case17 (silent error, every policy). Cost of the rule on our
   runs: harder case03 (×100 + 3 h shift, repaired correctly with −3 h) would also have gone to a person, so it trades
   one silent error for one extra escalation.
4. **A fault starts mid-stream** in a feed that was clean. The repair may be right, but a changed feed is worth a
   person's look (operational advice; not scored in our runs).

**Do not escalate: `model_only` is safe, only radar is lost**
5. **`check` fails and no menu repair matches the evidence** (rotations other than 180°, weak correlation on clean
   data such as case21, heavy blanking). Fall back to the model and log it.
6. **Faults below the detection limit** (a time offset of 1 h or less). They cannot be seen, so they cannot be
   escalated; the cost is small (0.74 km at 24 h on the August benchmark).

## What would test this properly
More escalate-only cases (a faulty model with faulty radar, model gaps, a model time offset), several fault seeds,
and the v2 lag fix, all on fresh cases generated after the criteria are frozen.
