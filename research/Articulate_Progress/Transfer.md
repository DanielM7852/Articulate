# Can a model trained on audiobooks help grade learner speech?

[Study protocol](Transfer-protocol.md) · [Recognition](Transfer-recognition.csv) · [Grade results](Transfer-grades.csv) · [Paired comparisons](Transfer-pairs.csv) · [Reproduction](../trajectory/README.md#transfer-from-transcribed-read-speech)

**Yes. The clearest benefit came from training the recognizer on more transcribed speech.** Adding 88 minutes of audiobook recordings reduced phone edit rate from **42.1% to 37.9%**. A shared eight-value representation then reduced error against expert grades from **0.365 to 0.349**. Nearly all of that gain remained when we used the audiobook speech only for the recognizer. We did not add any expert grades.

## Where did the improvement come from?

Both recognizers trained for 2,040 updates. Adding audiobook speech reduced the edits needed to match the same 10,401 expected phones from 4,379 to 3,941. The reduction was **4.21 percentage points** (95% paired speaker interval 3.12–5.27). The earlier [scaling study](Scaling.md) used a different update budget and should not be treated as the matched control.

| Training condition | Confidence alone | Raw distances | Shared projection | Six projections | Six + local loss |
|---|---:|---:|---:|---:|---:|
| Learner only | 0.3817 | 0.3702 | 0.3650 | 0.3658 | 0.3657 |
| Audiobooks for recognition only | 0.3644 | 0.3509 | 0.3491 | 0.3511 | 0.3512 |
| Audiobooks for both stages | 0.3644 | 0.3508 | 0.3488 | 0.3525 | 0.3527 |

The table gives equal-family RMSE on the 0–2 expert scale. Lower is better. Every column uses the expected phone and recognizer confidence. The distance models add measures of the speech signal.

- **Changing the recognizer** lowered shared-model error by 0.0159 (95% interval 0.0056–0.0260). This changes the alignment peaks and confidence, including the inputs from which the projection learns.
- **Also using audiobook speech for the projection and templates** lowered error by just 0.0003 (interval −0.0040 to 0.0050). This comparison held recognition fixed. It does not separate projection training, normalization and template construction.
- **Adding shared projection distances** to the mixed confidence model reduced error by 0.0156 (0.0062–0.0240). Raw 1,024-value distances already captured much of that improvement. The shared projection is a compact candidate, and the raw features are an important control.

## Do separate spaces help?

The planned primary comparison was six projections with the local loss against the mixed confidence model. The difference was −0.0116 (95% interval −0.0241 to +0.0006). The direction was promising but the interval includes zero. Adding the local loss to six contrastive projections changed error by +0.0002. We found little reason to retain this extra penalty at the tested weight.

| Family | Test phones | Confidence | Shared | Six spaces |
|---|---:|---:|---:|---:|
| Vowels | 4,162 | 0.432 | 0.413 | 0.411 |
| Stops | 2,110 | 0.346 | 0.338 | 0.333 |
| Fricatives | 1,859 | 0.351 | 0.318 | 0.323 |
| Nasals | 1,082 | 0.372 | 0.375 | 0.373 |
| Approximants | 1,119 | 0.371 | 0.365 | 0.361 |
| Affricates | 69 | 0.314 | 0.284 | 0.314 |

The mixed shared model had the lowest equal-family error, but the difference between six spaces and one was +0.0038 (−0.0067 to +0.0115). Six spaces did slightly better when pooling all tokens (0.3715 vs 0.3727). The 69 affricates carry one sixth of the primary average. As a sensitivity check, omitting them reverses the ordering (0.3602 for six vs 0.3617 shared). There is no clear overall winner between these architectures.

## Would it catch a weaker production by the same speaker?

Under mixed training, pooled low-vs-perfect AUC was 0.881 for confidence, 0.892 for raw distances, 0.891 for the shared projection and 0.891 for six spaces. Restricting comparison to the same speaker and expected phone gave 0.849, 0.857, 0.853 and 0.847 respectively across 303 eligible speaker–phone combinations. This stricter view leaves only a small advantage for distance features. It does not show that the grader can recognize improvement from one attempt to the next.

**Recommendation.** Keep the mixed recognizer and use the shared eight-value projection as the next compact grading baseline. Retain raw distances as a control and compare specialist feedback on independently marked examples of errors and acceptable variants. The recognizer still disagrees with many expected phones. Audit substitutions and missing sounds before using a forced position to issue corrective feedback. A visual cursor and a learner intervention still need separate evaluation.

## How ordinary written transcripts entered the experiment

We used [LibriSpeech dev-clean](https://www.openslr.org/12/) by Vassil Panayotov, Guoguo Chen, Daniel Povey and Sanjeev Khudanpur, distributed under [CC BY 4.0](https://creativecommons.org/licenses/by/4.0/). We used this split for training only and checked the download against the [release checksum](https://www.openslr.org/resources/12/md5sum.txt). We converted the supplied text into expected phones with the installed US English PocketSphinx dictionary. We took the default reading of each word and ignored stress. No expert pronunciation grades or phone timestamps were required for these clips.

Of 2,703 recordings, 694 contained at least one word without a complete dictionary mapping. Among the rest, 1,189 lasted 4–12 seconds. We sampled up to 20 clips per narrator by a fixed hash, giving 759 clips from 40 narrators, 88.3 minutes and 53,583 expected phones. This excludes many unusual words. A default reading can also be wrong in context.

The [SpeechOcean762](https://www.openslr.org/101/) learner data retained the [previous split](Scaling.md). We used transcripts from 804 recordings whose grades we ignored to fit the speech models. Another 536 recordings by the same 67 training speakers supplied 11,316 expert phone grades for calibration. We evaluated on 10,401 phone grades from 488 recordings by 61 other speakers. These test speakers have been examined in earlier experiments. This comparison is exploratory.

## Three training conditions

| Condition | Recognizer training | Projection and template training |
|---|---|---|
| Learner only | 804 learner recordings | Same 804 recordings |
| Mixed | 804 learner + 759 audiobook recordings | Same 1,563 recordings |
| Mixed alignment only (bridge) | Same mixed recognizer | 804 learner recordings realigned by it |

Both recognizers used WavLM layer 9, one training seed and 2,040 CTC updates. This equalizes optimizer steps. The longer mixed batches process more audio. The recognizer first decoded the test audio freely to measure agreement with the expected transcript. Then it used the expected sequence to locate a likely peak for each phone. The forced alignment cannot independently verify substitutions, omissions or the timing of a consonant release.

For each peak, we averaged three nearby speech frames. The projection learned to bring examples of the same expected phone from different voices together and push competing phones in that family apart. We compared one shared eight-value projection with six family-specific eight-value projections. The optional local loss also encouraged two examples of the same sound to keep their original acoustic distance. Each projection design used three matched starts. We then froze the projections.

For example, when the prompt calls for /s/, we measure how similar the recording is to the average /s/ and how far ahead it is of the closest other fricative. A calibration model converts these measures, the expected phone and recognizer confidence into an estimate of the expert score. We fit this last step on the rated training recordings. A raw-feature control computes the same two measures directly in 1,024 dimensions. The average templates include all expected examples, including potentially imperfect productions.

## Reading the tables

- **Grading error** is the mean of six per-family root mean squared errors (RMSE), on the 0–2 expert scale. Lower is better. The pooled score instead weights each token equally. Affricates have only 69 test tokens.
- **AUC** is how often an example scored 1 or lower is ranked below a perfect 2, with ties counting half. Higher is better. The stricter version averages the AUC within each speaker and expected phone where both score bands occur. Those examples can still differ in word, position and surrounding sounds.
- **Within-family match** asks whether the expected phone beats every alternative in its family after forced alignment. It is a diagnostic of template separation. It does not measure how well the model recognizes an unknown sound.
- **Intervals** resample 61 test speakers together across conditions 2,000 times, holding fitted models fixed. They cover speaker sampling, without retraining uncertainty. The 0–2 expert scale can reflect accent as well as mistakes. Predicted scores do not establish that a learner improved or can use visual feedback.

## Verification

The longer prompts exposed an integer overflow when tracing CTC state numbers beyond 127. We corrected the state update and tested a 160-phone sequence. The longest selected audiobook recording had 149 phones, compared with 42 in the earlier learner inventory. After rerunning the mixed model, we checked speaker order, phone identities, ratings and counts across all three conditions. The learner-only projection and calibration rerun reproduced every stored prediction exactly. All 176 tests passed and Ruff reported no issues. No application or live grading code changed.
