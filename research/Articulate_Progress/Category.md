# Should different phoneme families have separate grading spaces?

**Keep a shared grader as the benchmark.** Separate spaces helped nasals relative to a shared neural grader in both runs. Across all six families their advantage changed direction when we changed how training speech was aligned. A simple model of expected phone and recognition confidence still had the lowest category-average error in both runs. These results support testing a nasal specialist on independently aligned speech before building six grading systems.

[Protocol](Category-protocol.md) · [Aggregate scores](Category-metrics.csv) · [Paired comparisons](Category-comparisons.csv) · [Reproduction](../trajectory/README.md#category-specific-phone-grading)

## What the models learned

For each sound in an expected sentence, predict the average expert score from 0 to 2. In the [SpeechOcean762 release](https://www.openslr.org/101/), 2 means correct, 1 means correct with a heavy accent, and 0 includes incorrect or missing sounds. A difference in these scores can reflect accent. They are a research target, not a rule for correcting a learner.

We used the same 1,024 recordings from 128 adults as the [sentence study](Adaptive.md). We kept the official speaker split, with 536 recordings by 67 training speakers and 488 by 61 test speakers. The model sees which phone was expected, alongside speech features and the recognizer's confidence. This question is narrower than identifying what was said from audio alone.

All four graders share the same design for their first layer and score readout. Each run trains its own weights. A and B use one eight-value projection. C and D have six projections, initialized as identical copies of the shared one. For example, /s/ and /ʃ/ select the fricative projection while /t/ selects the stop projection. There is no switch inside a visual cursor. Only the selected projection contributes to the grade.

B and D also learn from pairs of examples of the same expected phone. If two /t/ recordings differ in how their speech features change around the aligned peak, the model is encouraged to keep that difference visible in its eight values. For vowels we instead use differences in the average features at the centre. The [protocol](Category-protocol.md) details all six rules. These proxies can capture irrelevant differences between speakers. We had no independent release labels or ground-truth phone boundaries.

## How to read the comparisons

- **Category-average error** gives each family equal influence. Compute root mean squared error (RMSE) per family, then average. **Pooled error** gives every annotated phone equal influence. Both use the original 0–2 scale, with lower values better.
- **AUC** measures how often a phone scored 1 or lower receives a lower prediction than a perfect phone, counting ties as half. Intermediate scores above 1 and below 2 are excluded only from this diagnostic. All scores contribute to training and RMSE. Pooled AUC can reflect differences in error rates across phones and speakers.
- **Uncertainty** uses 2,000 paired resamples of test speakers, keeping each person's recordings together. We averaged metrics from three training seeds. A negative change in RMSE favours the first model. These intervals describe speaker sampling with the fitted models held fixed. Interpret individual categories cautiously given the number of comparisons.
- **Controls** include the training mean for the expected phone and a linear regression on expected identity and recognizer confidence. Random routing keeps the same number of projections and distinct phone types per projection, but the numbers of recordings per projection can change. The auxiliary control retains the correct acoustic rule for the phone. Only the routing changes.

## Primary results

| Design | Category-average RMSE ↓ | Low vs perfect AUC ↑ |
|---|---:|---:|
| Training mean per expected phone | 0.410 | 0.619 |
| Expected phone + recognition confidence | **0.394** | **0.791** |
| A · shared space | 0.468 | 0.742 |
| B · shared + family-specific distance loss | 0.475 | 0.747 |
| C · six spaces | 0.478 | 0.746 |
| D · six spaces + family-specific distance loss | 0.474 | 0.741 |
| Arbitrary groups + family-specific distance loss | 0.461 | 0.738 |

D increased error relative to A by 0.0064 points (95% paired interval −0.0095 to +0.0204). We cannot distinguish a small improvement from a small loss. D also failed to beat arbitrary routing, with a change of +0.0127 (−0.0074 to +0.0366). This matters because simply adding five projections increases capacity. Even the training phone means beat every neural design on category-average RMSE.

| Family | Phones | Scores ≤ 1 | A RMSE | D RMSE |
|---|---:|---:|---:|---:|
| Vowels | 4,162 | 314 | 0.554 | 0.540 |
| Stops | 2,110 | 89 | 0.413 | 0.437 |
| Fricatives | 1,859 | 117 | 0.474 | 0.505 |
| Nasals | 1,082 | 61 | 0.506 | 0.466 |
| Approximants | 1,119 | 63 | 0.438 | 0.437 |
| Affricates | 69 | 2 | 0.420 | 0.461 |

The largest apparent benefit was for nasals. The fricative and stop results went the other way. We should replicate these differences before selecting individual specialists. Affricates account for only 69 of 10,401 test tokens yet carry one sixth of the primary metric. Their two low scores make the AUC especially unstable.

**Extra time information.** Appending change and variation over five frames increased the input width for all four models. A scored 0.483 and D scored 0.497. This wider grader still receives a summary, so the result leaves open the value of a temporal detector trained on actual release times.

**Can a specialist teach a smaller space?** The shared three-value grader scored 0.460. Adding a loss to reproduce D's distances between examples of the same phone increased error to 0.481. The change was +0.0216 (+0.0074 to +0.0405). These were individual phone scores. This test cannot establish how a continuous cursor would move or whether a learner would understand it.

## What limits the result?

The release supplied expected phones and ratings without phone timestamps. We trained a CTC recognizer on the expected sequences and aligned each recording to its prompt. Without that prompt constraint, greedy decoding took 5,109 edits to match 10,401 expected test phones (49.1%). This counts substitutions, insertions and deletions against the prompt. It conflates recognizer errors and actual differences in production. Forced alignment assigns a position even when a sound is missing, so these positions cannot validate a deletion detector.

The recognizer used for test clips saw 67 training speakers. Each training clip was aligned by a model trained on just 44 or 45 other speakers. With 20 epochs each, the out-of-fold training edit rate was 86.2%. Mean probability at the aligned expected phone was 0.047 on training clips versus 0.429 on test clips. This shift can distort both grade calibration and which speech frames the models see. The simple confidence model also relies on this feature, so its strong performance here needs independent replication.

## Follow-up after seeing the confidence gap

The original training-fold aligners had only 440 or 460 optimizer updates compared with 680 for the recognizer used on test speakers. We repeated training with 680 updates for every aligner, reusing the exact same test windows, probabilities and labels. The repeat used one CPU thread instead of four. The out-of-fold edit rate fell to 83.0% and mean confidence rose to 0.072, still well below 0.429. This is a sensitivity analysis on the same people, not an independent replication.

| Model | Original category RMSE | Equal-update category RMSE |
|---|---:|---:|
| Expected phone + confidence | **0.394** | **0.396** |
| A | 0.468 | 0.474 |
| B | 0.475 | 0.482 |
| C | 0.478 | 0.471 |
| D | 0.474 | 0.461 |
| Arbitrary groups + family-specific distance loss | 0.461 | 0.478 |
| Shared three-value grader | 0.460 | 0.481 |
| Three-value grader trained with D | 0.481 | 0.480 |

D now beat A by 0.0130 (D minus A interval −0.0234 to −0.0035) and arbitrary routing by 0.0164 (−0.0290 to −0.0027). With extra temporal features, D beat A by 0.0245 (−0.0354 to −0.0127). This is evidence that specialization can help under some alignment conditions. The size and direction of the original comparison were sensitive to preprocessing. The advantage also depended on the metric. In the repeat D had slightly lower pooled mean absolute error than the confidence model (0.221 vs 0.230), but worse pooled RMSE (0.491 vs 0.412) and lower AUC (0.751 vs 0.767).

**Nasals are the clearest lead.** Relative to A, D reduced nasal RMSE by 0.041 in the original run and 0.026 in the repeat. Both paired intervals excluded zero. The vowel improvement was smaller and uncertain in the repeat. Fricative results reversed. For stops the pooled-input specialists had higher error both times. These observations motivate a new test on unseen speakers with independently verified boundaries. They do not establish a benefit for an individual learner.

[Equal-update scores](Category-matched-metrics.csv) · [Equal-update paired intervals](Category-matched-comparisons.csv)

## Next decision

Use a single independently trained, frozen aligner for all splits. Audit timestamps and missing phones against human labels before fitting graders. Compare the simple confidence model with a shared grader and a nasal specialist on the same windows. Include enough low-rated sounds to measure missed errors and false alarms on acceptable productions. Keep the display separate until a study measures whether learners can use the feedback.

Both runs covered 11,316 training and 10,401 test phones across all 39 expected phone types in the training inventory. The maximum relative discrepancy between recomputed clip means and the earlier feature cache was below 0.00005. We verified identical test inputs across runs, ran 78 neural grading fits, and passed 161 tests and Ruff. No live application behavior changed.
