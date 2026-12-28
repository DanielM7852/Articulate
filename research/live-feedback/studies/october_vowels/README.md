# October work on vowels and nasals

This is the background to the December studies. Most of it is already on `main`; this page says where, and records the
parts that are not.

## Already in the repository

| Work | Result | Where |
|---|---|---|
| Live vowel tracker (F1/F2, the two lowest mouth resonances) | Median F1/F2 error of 19.2 / 41.7 Hz on clean test vowels | [eval decision](../../../../vowel-mapper/eval-results/decision.md) |
| Does the tracker reject non-vowels? | No. It accepted 34.4% of nasal frames and 48.6% of glide/liquid frames | same file |
| Filtering nasals with simple rules | None of 294 rule settings passed. The best removed 55.7% of nasal frames and lost 5.5% of vowel frames | same file |
| Vowel targets scaled to voice size | Better inside one dataset, but hits fell to 26–46% on a second dataset, and three of its four pre-registered criteria failed | [refinement results](../../../../vowel-mapper/research/target-scaling/results/refinement.md), [voice targets](../../../../vowel-mapper/VOICE_TARGETS.md) |

## Not in the repository

**Nasal detector with 200 ms of history.** Protocol fixed first, then tested on 6 fresh speakers (20 clips). It failed.

| Clean speech | Needed | One frame | 200 ms of history |
|---|---|---|---|
| Nasal frames removed | ≥ 70% | 50.0% | 36.5% |
| Vowel frames lost | ≤ 5% | 3.5% | 5.7% |
| Detections that were right | ≥ 90% | 16.8% | 17.5% |
| Nasals found | ≥ 70% | 12.6% | 16.3% |
| False detections per minute | ≤ 1 | 39.7 | 49.1 |

The code and result files are not included, so these numbers cannot be checked from this branch. Those six test speakers
have now been used and cannot serve as a fresh test again. A separate trial of a pretrained recognizer on *n* vs *m* was
inconclusive, and its files are not here either.

**A memo on the word lesson's voice check** (2026-10-25). It advised against letting a learner's own vowels move the target,
because deaf speakers' vowels are often squeezed toward the centre and the target would follow the error. The team decided
that day to leave the check as it was, so this is input for a later decision. The same reasoning is worked out for S and SH in
the [calibration study](../calibration/IDEAS.md).

## What carried forward

- A detector that looks good frame by frame can still fail as an event detector. The k/p/t study met the same problem.
- A target that follows the learner hides the learner's error.
- A rule tuned on one dataset can fail on the next. Both sides of this branch need fresh speakers.
