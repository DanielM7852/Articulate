# Can sentence transcripts help grade individual sounds?

[Protocol](Scaling-protocol.md) · [Reproduction](../trajectory/README.md#grading-data-and-sentence-supervision) · [Previous category study](Category.md)

**Transcribed sentences helped. Longer sentences alone did not.** Adding 804 recordings reduced the phone edit rate by 4.54 percentage points, with no extra pronunciation grades. The biggest grading gain came when we used one recognizer trained on separate sentences to locate the sounds for both training and testing. This also removed most of the previous confidence mismatch.

## Did additional transcripts help recognition?

| Training recordings | Approx. audio | Expected phones | Updates | Test edit rate ↓ |
|---|---:|---:|---:|---:|
| 402 shorter | 27 min | 6,638 | 1,020 | 84.6% |
| 402 longer | 35 min | 10,102 | 1,020 | 85.9% |
| Both sets, 804 | 62 min | 16,740 | 1,020 | 40.8% |
| Original 536 | 42 min | 11,316 | 1,680 | 42.6% |
| Original + both sets, 1,340 | 105 min | 28,056 | 1,680 | **38.1%** |

The cleanest comparison is the last two rows. Adding transcripts reduced edits from 4,432 to 3,960 on the same 10,401 expected test phones. The 95% paired interval for the reduction was **3.74 to 5.34 percentage points**. In the shorter vs longer comparison, the longer set had 1.32 points more error (0.56 to 2.07). Both small fits performed poorly. The large jump when pooling them may reflect how the recognizer trained. With one recognizer seed, we cannot establish a minimum sample size or attribute the jump to length. Different sentences also cover different sounds. The study did not compare equal minutes.

[Recognition results](Scaling-recognition.csv) · [Paired intervals](Scaling-recognition-pairs.csv)

## Did additional expert grades help?

![Two learning curves on identical evaluation speakers](Scaling.svg)

The left panel uses the earlier study's equal-update alignments. In the right panel the recognizer trained only on the extra 804 sentences. Both panels use the same grades and the same speaker subsets. The aligner is fixed within each panel. We kept the 1,340-recording recognizer out of the grading comparison because it trained on the grading recordings themselves.

| Graded speakers | Shared A error | Specialist D error | Confidence model error | D pooled AUC ↑ |
|---:|---:|---:|---:|---:|
| 7 | 0.439 | 0.427 | 0.418 | 0.769 |
| 17 | 0.426 | 0.405 | 0.387 | 0.778 |
| 34 | 0.439 | 0.414 | 0.399 | 0.815 |
| 50 | 0.440 | 0.405 | 0.386 | 0.822 |
| 67 | 0.446 | **0.398** | **0.388** | 0.838 |

With the 804-sentence aligner, D improved by 0.029 from 7 to 67 speakers, including 0.007 from 50 to 67. Its ability to rank low scores below perfect scores improved more consistently. A's error increased slightly even as its AUC rose from 0.754 to 0.833. More grades helped identify relatively weak examples more reliably than they helped estimate the actual score. The subsets were nested in three orders. Each order had its own initialization. More data also meant more updates over 16 epochs. The curves cannot isolate these effects.

At full size, D's training error was 0.114 and its test error was 0.398. For A these were 0.139 and 0.446. The gaps are consistent with overfitting. Training and test speakers also have different score distributions. More graded speakers alone did not close the gaps.

## Why alignment matters for specialization

With all grades held fixed, D went from 0.461 on the earlier alignments to 0.398 with the extra-sentence aligner, a **13.7% error reduction**. The shared model moved from 0.474 to 0.446. Mean recognizer confidence on grading training versus test clips changed from 0.072 vs 0.429 to 0.544 vs 0.546. The new recognizer heard the grading training voices on different recordings and never heard test voices. Both recognizer training and the alignment procedure changed, so the grading improvement cannot be assigned to transcript count alone.

| Phone family | Shared A | Specialist D | Phone + confidence |
|---|---:|---:|---:|
| Vowels | 0.528 | 0.507 | 0.445 |
| Stops | 0.391 | 0.353 | 0.358 |
| Fricatives | 0.435 | 0.384 | 0.377 |
| Nasals | 0.443 | 0.400 | 0.386 |
| Approximants | 0.401 | 0.367 | 0.382 |
| Affricates | 0.475 | 0.376 | 0.380 |

D beat A in all six family means and in all three full-size runs on average across families. The simple confidence model remained stronger overall (AUC 0.865 vs 0.838 for D). D combines a different projection with a different objective. This comparison alone cannot isolate their contributions. On the shorter and longer training sets alone, D scored 0.448 and 0.449 respectively.

[Grading averages and ranges](Scaling-grades.csv) · [All runs](Scaling-runs.csv)

## What if we have more examples with low scores?

We swapped 428 training tokens for higher-rated examples by the same speaker of the same expected phone. Both samples contained 10,888 graded phones. With 615 low scores, D had 0.384 error and 0.821 AUC. With 1,043 low scores it had 0.409 error and 0.836 AUC. The direction was similar for A and the confidence baseline. The test set contains 6.2% low ratings, closer to the smaller share (5.6% vs 9.6%). Changing the training mix may help discrimination while shifting the predicted scores. One random pairing leaves context and acoustic difficulty uncontrolled. [Matched comparison](Scaling-balance.csv)

## Next experiment

Keep the extra-sentence recognizer and simple confidence model as controls. Use independently annotated phone boundaries and errors on unseen voices to audit alignment. Then test whether a specialist can improve the confidence model's score on stops and approximants. If collecting more transcripts, prioritize varied speakers, phonetic contexts and clean audio before seeking especially long sentences. This study has no evidence on reading passages longer than ten words.

We completed five recognizer fits and 84 neural grading fits. The original full-size grading averages reproduced within 0.000001. All 168 local tests and Ruff passed. No live grading or application behaviour changed.

## What a transcript can teach

A recording of a sentence provides many examples of sounds in context. For example, for “We call it bear,” the training target is an ordered sequence of expected sounds. Connectionist temporal classification (CTC) sums over possible positions of that sequence in the recording. It can learn from sentences without anyone marking the beginning and end of every sound.

At evaluation we used the recognizer two ways. First we let it decode freely and compared the result with the prompt. Second we supplied the expected sequence, found likely positions for those phones and sent short windows around them to the graders. A prompted alignment has to place every expected sound somewhere. If the speaker omitted a sound, the position can be wrong. A transcript alone cannot teach the system that a production was acceptable or that a learner improved.

For ordinary text, normalize numbers and abbreviations, look up pronunciations, allow legitimate variants and flag uncertain readings. Distinguish a script from a transcript of what someone actually said. Split long recordings at natural pauses and keep speech and text together in the same speaker split. Here the [SpeechOcean762 archive](https://www.openslr.org/101/) already supplied the expected phone sequences. We removed stress markers. These experiments do not validate automatic text conversion, paragraphs, or spontaneous conversation.

## Two sources of training information

- **Expert grades.** The same 536 recordings from 67 adults supply up to 11,316 phone scores. A uses a shared eight-value projection. D uses six projections and an auxiliary distance loss chosen by phone family. The linear baseline uses expected phone identity and recognition confidence. The [earlier report](Category.md) describes the grading models.
- **Transcripts only.** The 804 previously unused training recordings contain 12 more sentences per adult. We ignored every grade on these recordings. Pooling the six shorter prompts per speaker gave a median of 16 phones, versus 25 for the six longer prompts. Median word counts were six and eight. The longest prompt had ten words. The groups overlap in length because the split was made separately for each speaker.
- **Common evaluation.** All experiments use 488 recordings from 61 other adults, with 10,401 expected phones. These recordings were also used in the earlier pilot. This is a comparative experiment on familiar test data, not a fresh validation cohort. The participants are adult Mandarin-L1 speakers of English. Success here cannot establish benefit for deaf and hard-of-hearing learners.

## How to read the numbers

Phone edit rate counts insertions, substitutions and deletions against the expected transcript, divided by expected phones. Lower is better. This mixes actual speech differences with recognizer mistakes. It cannot validate boundary accuracy. Bootstrap intervals use 2,000 paired draws of test speakers with replacement, with the fitted recognizers fixed.

Grading error is the mean of six phone-family root mean squared errors (RMSE), in points on the original 0–2 scale. Lower is better. Affricates get the same weight as vowels despite only 69 test instances. We also report pooled RMSE and the chance of ranking a score ≤1 below a perfect 2 (AUC, higher is better). In this corpus the lower scores can reflect accent as well as incorrect or missing sounds. The low-score threshold is an analysis choice, not a clinical standard.
