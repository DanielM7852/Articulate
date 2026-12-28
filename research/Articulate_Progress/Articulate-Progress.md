# Articulate research walkthrough

*28 December 2026 · Offline experiments, engineering decisions and proposed next steps*

Can someone use a moving cursor to practise an unfamiliar word, then pronounce it better when the cursor disappears?

Consider a learner practising **speak**. If they stretch the vowel, the cursor should give them time to finish. If they leave out the **p** and say **seek**, the system should notice the missing sound. If they try again, it should tell them whether the second attempt improved. Each of those judgments needs a different test.

**We have a promising way to display speech and track a slower reading. We still miss serious pronunciation errors, and the current streaming implementation falls short of its timing and accuracy targets.** No study so far has measured whether learners improve after using the display.

| Question | Strongest evidence so far | What remains open |
|---|---|---|
| Can a small set of numbers preserve sound differences? | Eight learned values matched 89.64% of spoken digits on held-out voices. | How many visual cues can a learner use at once? |
| Can a cursor stay steady through a vowel and move quickly at a consonant? | Adaptive smoothing cut height jitter by 28.6% on additional digit recordings while preserving 98.6% of peak movement. | Can people see and interpret the changes? |
| Can the path follow a slow speaker? | Matching by progress reduced slow-reading path error by 43.7% on two voices. | Will it also reveal an omitted consonant? |
| Can the model grade individual sounds? | The shared model reached 0.3488 error on a 0–2 expert scale. | How often can we catch a serious mistake without interrupting a correct reading? |

**Read by topic** · [Speech representation](#speech-representation) · [Cursor and timing](#cursor-and-timing) · [Pronunciation grading](#pronunciation-grading) · [Understanding 0.353](#understanding-0353) · [Next experiments](#next-experiments) · [Reproduction](#reproduction)

## How the pieces fit together

The research prototype begins with WavLM Large, a pretrained speech model. We take 1,024 numbers from its ninth layer roughly every 20 milliseconds. The sequence of those measurements forms a path through the recording. We keep WavLM's weights fixed while testing different ways of using that path.

```mermaid
flowchart TD
    A[Reference and practice recordings] --> B[WavLM speech features]
    B --> C[Compress the path for display]
    C --> D[Smooth height, radius and colour]
    B --> E[Estimate progress through the reference]
    D --> F[Visual comparison]
    E --> F
    G[Expected sounds in the prompt] --> H[Locate each expected sound]
    B --> H
    H --> I[Estimate the expert grade]
    B --> I
    B -.-> J[Proposed independent check for missing or changed sounds]
    J -.-> K[Proposed corrective feedback]
    I -.-> K
```

The display can use a few cues while the grader retains richer speech information. Progress determines where to draw the cursor horizontally. Elapsed time remains available so the learner can also review pacing. The dotted connections show proposed work. The completed components have been evaluated separately in offline studies.

## Speech representation

### 1. What should a small model remember?

The first challenge was to keep the difference between **puk** and **tuk** when compressing speech. The planned four-speaker *ba/pa* archive led to a different collection. We used 40 UCLA recordings of *puk/tuk* from two voices at two speeds. The original four-speaker test remains open.

For each query, we compared two recordings from the other speaker. One matched the prompt and one began with the other consonant. Dynamic time warping lined up similar parts of the recordings while allowing speaking speed to vary. A mistake meant the other syllable was closer.

| Values kept per moment | Fast speech error | Slow speech error | Overall error |
|---|---:|---:|---:|
| All 1,024 | 8.6% | 23.4% | 16.0% |
| 32 principal components | 3.4% | 26.6% | 15.0% |
| 4 principal components | 31.2% | 47.4% | 39.3% |

Principal component analysis (PCA) keeps directions of large variation. A brief consonant difference can be important even when it accounts for little variation. With four components, the slow-speech result approached the 50% error expected from guessing. The 1,000 comparisons reused the same 40 clips.

We then trained a small neural network to compress 32 inputs through 16 hidden units into four outputs. An **autoencoder** learns by rebuilding its input. **Ranking** rewards the model for placing matching syllables closer together than competing syllables. We also tried both goals together.

| Training goal | Matching error on new takes of the two familiar voices |
|---|---:|
| Rebuild the input | 32.19% |
| Rank matching words closer | 0.00% |
| Combine both goals | 0.31% |

These five-start averages cover only 16 validation recordings. Both voices contributed to training. In a separate test, training the reconstruction model on one speaker and testing it on the other gave **37.2% error**, compared with 15.8% for full features under that protocol. Testing cross-speaker ranking on a third voice required a larger collection.

**Compute check.** Compiling the alignment calculation and processing comparisons in batches cut a matched training run from 46.2 to 5.7 seconds, with identical scores for both starts. The broader pilot completed 242 runs and scored 726 branches. These timings start with cached speech features and exclude live audio processing.

[Initial protocol and PCA results](../trajectory/README.md) · [Autoencoder results](Autoencoder-pilot.md) · [Architecture timing study](Architecture-sweep.md)

### 2. How many values survive a change of speaker?

We expanded to 36 UCLA syllables. On new takes from familiar voices, a four-value ranking model identified 86.4% of syllables. Training on one voice and testing on the other brought accuracy to 76.0%. That change also halved training data and removed cross-speaker training pairs. On six voices from the Free Spoken Digit Dataset, the corresponding familiar and held-out results were 84.0% and 75.4%.

We then varied input and output size across nine designs. For digits, five speakers trained the model and the sixth took a turn as the unfamiliar voice. For syllables, the two speakers swapped roles. Each design used five random starts per split.

| Matching task | Model input | 4 outputs | 8 outputs | 16 outputs |
|---|---|---:|---:|---:|
| 10 digits | 32 PCA values | 75.43% | 79.88% | 82.25% |
| 10 digits | 64 PCA values | 78.24% | 83.96% | 85.64% |
| 10 digits | All 1,024 values | 87.41% | **89.64%** | 89.45% |
| 36 syllables | 32 PCA values | 75.97% | 82.50% | 85.42% |
| 36 syllables | 64 PCA values | 76.25% | 82.22% | 85.83% |
| 36 syllables | All 1,024 values | 75.69% | 86.11% | **88.61%** |

Directly matching full features scored 66.80% on digits and 77.78% on syllables. With just two choices that differed in the first consonant, the 16-output model reached 96.11% across 27 syllable pairs. Those comparisons had only eight trials per pair per start.

**Decision.** Keep eight to sixteen internal values available for matching. Test a simpler display separately. Recognizing a word from a list tells us little about whether someone can see a particular consonant change on screen.

An inventory of Speech Commands found 33 validation speaker IDs with at least three examples of each of ten commands. Only filenames were checked. No models were trained on that collection.

[Speaker checks](Speaker-accuracy.csv) · [Digit results](Width-comparison.md) · [Syllable results](CVC-width-comparison.md) · [Speech Commands inventory](Speech-commands-coverage.md)

### 3. Could individual features give the learner a meaningful cue?

We changed pitch, the loudness of one part of a word and the loudness of the entire recording. On one reading of *speak*, feature 60 rose from 4.01 to 5.47 as local gain moved from −9 to +9 dB. It stayed near 4.59 when the whole recording changed by the same amount.

We then examined natural variation in repeated digit recordings. Features 35 and 510 consistently tracked relative loudness in opposite directions. Feature 713 showed a possible pitch association that varied considerably by speaker. Removing 35 and 510 together changed only six of 1,500 digit decisions.

**Decision.** Relative loudness is worth exploring as a cue. The evidence is too inconsistent to label a single model output as pitch or interpret it as a mouth movement.

[Interactive feature explorer](Components.html) · [Controlled edits](../trajectory/COMPONENTS.md) · [Natural speech results](Natural-correlations.md)

### 4. Can recordings without grades help?

We gave each training fold 80 labelled digit recordings and 800 extra clips. Before ranking words, the model could practise rebuilding its inputs, predicting hidden sections of speech, or both. Two digits were absent from supervised training. We also tested transfer from digits to UCLA syllables.

| Training sequence | All digits | Two unseen digit labels | 36 syllables |
|---|---:|---:|---:|
| Ranking alone | 78.1% | 82.6% | 63.9% |
| Reconstruction, then ranking | 78.5% | 84.6% | 69.0% |
| Predict hidden frames, then ranking | 80.4% | **89.2%** | 64.8% |
| Both pretraining tasks, then ranking | **80.7%** | 87.8% | **69.9%** |

Reconstruction accounted for most of the syllable gain. Predicting hidden frames helped most on unseen digits. The smaller labelled set and different training task explain why the percentages here cannot be read as a continuation of the width comparison.

[All training schedules and controls](Masking.md)

## Cursor and timing

### 5. Why did the first smoothing methods fail?

During a sustained vowel, movement from one frame to the next can make the cursor hard to follow. During a consonant transition, that movement may be the very thing the learner needs to see. We measured both jitter during steady sections and the size of brief movements.

| Method | Digit jitter reduction | Digit peak movement retained | UCLA jitter reduction | UCLA peak movement retained |
|---|---:|---:|---:|---:|
| Predict masked features | 14.0% | 96.8% | 2.2% | 88.9% |
| Penalize movement during holds | 55.0% | 72.7% | 69.1% | 61.1% |
| Fixed display filter | 47.3% | 60.7% | 55.3% | 58.2% |

The fixed filter erased roughly four tenths of peak movement. Two digit speakers also lacked enough recordings with steady sections to satisfy the original protocol. We kept that test inconclusive and examined additional recordings in a follow-up.

[Compare 16 recordings](Smoothness.html) · [Methods and limitations](Smoothness.md)

### 6. Can the sound itself tell us when to smooth?

The adaptive filter compares the distribution of energy across frequencies in nearby audio frames. During steady speech it gives the previous cursor position up to half the weight. At a sharp change it follows the current position almost immediately. The filter runs after matching, so the underlying recognition scores stay the same.

| Follow-up sample | Height jitter reduction | Peak movement retained |
|---|---:|---:|
| 2,340 additional digit takes | 28.6% | 98.6% |
| UCLA syllables | 32.9% | 99.8% |

These were additional takes of familiar voices. The same acoustic signal helped control the filter and define the test regions. A peak in that signal is only a proxy for a meaningful speech event.

**Decision.** Prototype the 50% cap. The version called *Past50* uses only loudness observed so far and performed similarly. The speech encoder underneath it still uses future audio.

[Try the adaptive comparison](Adaptive.html) · [Results by speaker](Adaptive.md)

### 7. Should the cursor follow time or progress?

Open the [Speak replay](Speak.html), choose **Slower reading**, and switch from **Time** to **Progress**. The same recording takes 212 ms longer than the reference in both views. Progress lets the cursor wait for the learner. Next select **Without /p/**. Alignment also brings parts of *seek* closer to *speak*, even though the quiet interval after the initial **s** is missing.

The replay uses two provisional dictionary references, an artificially slowed copy and a separate recording of *seek*. Its consonant cue was chosen on those examples. We then compared alignment methods on natural fast and slow UCLA readings, swapping the two voices.

| Method | Slow-reading path error ↓ | Correct choice between initial consonants ↑ |
|---|---:|---:|
| Elapsed time | 1.460 | 83.0% |
| Forward progress | 0.822 | 93.8% |
| Alignment with the entire recording available | 0.805 | 93.5% |

Forward progress reduced average deviation across the three displayed properties by **43.7%**. Even then, only 31.1% of slow-reading frames fell inside the height band formed by three reference takes of the same prompt. Treating every excursion as a mistake would give misleading feedback.

**Decision.** Show progress alongside elapsed time. Keep the band descriptive and evaluate consonant presence separately.

[Replay construction and limits](../trajectory/SPEAK.md) · [Alignment comparison](Adaptive-alignment-all.csv)

### 8. Can the cursor keep up with speech?

We replayed 397 frames from 12 short clips and recomputed the encoder as more audio became available. Each setting had to deliver 95% of frames within 150 ms, stay within 0.35 training standard deviations of the offline path on each channel, and process a second of speech in under a second.

| Extra audio available | Median delay | 95th percentile delay | Height error | Radius error | Colour error |
|---|---:|---:|---:|---:|---:|
| 0 ms | 103 ms | 158 ms | 0.505 | 0.959 | 1.224 |
| 40 ms | 145 ms | 201 ms | 0.360 | 0.715 | 0.672 |
| 80 ms | 187 ms | 237 ms | 0.311 | 0.558 | 0.512 |

These examples use four CPU threads and 80 ms updates. Waiting for more audio improved agreement but increased delay. **None of the 12 configurations met all three targets.** Microphone capture, alignment, filtering and rendering would add more time. A live prototype needs an encoder that can reuse earlier computation and a full microphone-to-screen measurement.

[All streaming measurements](Adaptive-prefix.csv) · [Timing methodology](Adaptive.md)

## Pronunciation grading

### 9. Does a smoother cursor predict expert ratings?

We moved from matching words to predicting human judgments. The SpeechOcean762 release contains ratings from five experts. We selected eight recordings per adult from the official speaker split. These speakers were adult Mandarin-speaking learners of English. The sample provides no direct evidence about the experience of deaf and hard-of-hearing learners.

| Sample | Speakers | Sentences recorded | Individual sounds rated |
|---|---:|---:|---:|
| Training | 67 | 536 | 11,316 |
| Evaluation | 61 | 488 | 10,401 |

First we predicted **sentence-level** pronunciation accuracy and fluency. We compared timing and word count alone with models that added summaries of the cursor or the full speech features. The table shows mean absolute error in points on the **0–10** sentence scale.

| Information available | Accuracy error ↓ | Fluency error ↓ |
|---|---:|---:|
| Timing and word count | 1.083 | 0.882 |
| Add raw cursor | 1.077 | 0.845 |
| Add smoothed cursor | 1.075 | 0.842 |
| Add full speech features | **0.935** | **0.674** |

For the smoothed cursor, the estimated accuracy gain was 0.008 points with a 95% interval from −0.056 to +0.076. We could not establish a benefit. The full features improved accuracy by 0.148 points, with an interval from 0.054 to 0.249.

The full model's predictions correlated strongly with **average scores across speakers** (0.903). Once each speaker's average was removed, the correlation across their sentences fell to **0.154**. A learner asking “Was my second try better?” needs the second kind of sensitivity. These recordings contain different sentences, so repeated attempts still need a direct test.

[Sentence-level evaluation](Adaptive.md) · [Expert comparison data](Adaptive-expert.csv)

### 10. Would separate graders help different kinds of sounds?

For individual sounds, the expert scale changes to **0–2**. A 2 means correct, a 1 can mean correct with a heavy accent, and a 0 includes incorrect or missing sounds. Averaging raters produces fractional grades. A lower rating can reflect accent, so treating every score below 2 as a correction target would be inappropriate.

We compared one shared eight-value representation with six specialist representations for vowels, stops, fricatives, nasals, approximants and affricates. The idea was that a short stop such as **p** might need different information from a sustained vowel. We also tried giving the model an extra training goal of preserving distances within each family.

The dataset supplies expected sounds but lacks verified timestamps. A recognizer estimates where each expected sound is most likely to occur. This is called **forced alignment**. It can assign a position to a sound even when the learner omitted it.

| First family comparison | Equal-family RMSE ↓ |
|---|---:|
| Expected sound and recognizer confidence | **0.394** |
| One shared representation | 0.468 |
| Six representations | 0.478 |
| Six representations with the extra distance objective | 0.474 |

Root mean squared error (RMSE) gives larger misses extra weight. The table computes it separately for each family, then averages the six results. Nasal specialists showed promise, but the overall ordering changed when we changed alignment. The recognizer had also seen some training recordings during fitting, so confidence on them differed from confidence on unfamiliar recordings. This made confidence a less reliable input to the grader.

**Decision.** Keep a simple confidence model in every comparison and test a recognizer trained on separate recordings.

[Category study](Category.md) · [Protocol](Category-protocol.md)

### 11. Which additional data helped?

We varied three things separately. **Transcripts** tell the recognizer what the prompt contains. **Expert grades** teach the grader how a production was judged. **The mix of low and high scores** changes how often it encounters difficult examples.

| Comparison | Result | Interpretation |
|---|---|---|
| 536 vs 1,340 transcribed recordings at 1,680 training updates | Phone edit rate fell from 42.6% to 38.1%. | The extra 804 transcripts helped. Longer sentences alone showed no advantage. |
| 7, 17, 34, 50 and 67 graded speakers with a fixed recognizer trained on the separate 804 recordings | Specialist RMSE went from 0.427 to 0.398. Low-vs-perfect AUC rose from 0.769 to 0.838. | Ranking improved more consistently than exact grades. Larger subsets also received more training updates. |
| 615 vs 1,043 low scores among 10,888 training sounds | Specialist AUC rose from 0.821 to 0.836 while RMSE worsened from 0.384 to 0.409. | Extra difficult examples helped separate groups but shifted the numerical grades. This was one matched swap. |

**Phone edit rate** counts the insertions, deletions and substitutions needed to turn the recognizer's output into the expected sequence, divided by the number of expected sounds. It combines recognizer mistakes with genuine differences in what people said. It cannot tell us whether a particular sound boundary is accurate.

**AUC** here measures how often a randomly selected sound rated 1 or lower receives a lower prediction than a sound rated exactly 2. Ties count half. This comparison leaves out scores between 1 and 2. It measures ordering and gives no threshold for interrupting a learner.

![Average grading error across six sound families at five training speaker counts under two alignment methods](Scaling.svg)

[Scaling study](Scaling.md) · [Matched low-score comparison](Scaling-balance.csv)

### 12. Where did the audiobook improvement come from?

We added 759 clips from 40 LibriSpeech narrators, about 88 minutes and 53,583 expected sounds. We used the *dev-clean* split as **training data**. The audiobook recordings contributed no expert pronunciation grades.

The learner-only recognizer used the 804 separate learner recordings. The mixed recognizer added the audiobook clips. Both trained for 2,040 updates. The mixed batches contained more audio. Phone edit rate fell from **42.10% to 37.89%**, a reduction of 4.21 percentage points with a 95% paired speaker interval of 3.12 to 5.27 points. This is a different training budget from experiment 11.

For grading, consider a prompt that calls for **s**. Around the estimated position, the model measures similarity to a typical **s** and the margin over the nearest competing fricative. A calibration model combines those measurements with the expected sound and recognition confidence. Only the 536 rated training recordings teach it to map these inputs to expert grades.

We added a middle condition to isolate the effect of recognition. It used the improved recognizer to locate sounds but still learned the compact representation and reference examples from learner recordings alone.

| Where audiobook speech was used | Confidence only | Full-feature distances | Shared projection | Six projections |
|---|---:|---:|---:|---:|
| Neither stage | 0.3817 | 0.3702 | 0.3650 | 0.3658 |
| Recognition only | 0.3644 | 0.3509 | 0.3491 | 0.3511 |
| Recognition and representation | 0.3644 | 0.3508 | **0.3488** | 0.3525 |

All entries are equal-family RMSE on the 0–2 scale. Every model also knows which sound the prompt calls for.

- Changing the recognizer reduced shared-model error by **0.0159**. Adding audiobook recordings to the representation stage reduced it by only **0.0003** more. The latter interval included zero.
- The estimated difference between six projections and one was +0.0038, with a 95% interval from −0.0067 to +0.0115. The ordering reversed when we omitted the 69 affricates. The evidence does not establish a clear winner.
- The planned comparison of six projections plus the extra distance objective against confidence alone also remained uncertain. The difference was −0.0116, with an interval from −0.0241 to +0.0006.

**Decision.** Use the mixed recognizer and shared eight-value projection as the compact baseline. Keep full-feature distances and confidence as controls. The same 61 evaluation voices have been examined repeatedly, so these results are exploratory. The intervals resample speakers while holding the fitted models fixed.

[Transfer report](Transfer.md) · [Protocol](Transfer-protocol.md) · [Grade results](Transfer-grades.csv) · [Paired comparisons](Transfer-pairs.csv)

## Understanding 0.353

**The most concerning result is how generously the grader scored sounds that experts rated zero.** The often-quoted 0.353 is the six-projection model's 0.3525 equal-family RMSE rounded to three decimal places. It is measured in grade points. It cannot be read as a 35.3% chance of making a mistake.

### What happens at an illustrative cutoff?

Suppose the app asked a learner to try again whenever the prediction fell below 1.5. We inspected stored test predictions from the mixed six-projection model without the extra distance objective. The rows below are mutually exclusive. The 10,401 sounds were scored in each of three training runs, and the results are averaged across runs.

| Expert grade | Sounds | Mean prediction | Predicted at least 1.5 | Average flags per run, rounded |
|---|---:|---:|---:|---:|
| Exactly 0 | 308 | 1.221 | **23.6%** | 235 |
| Above 0 through 1 | 338 | 1.401 | 38.4% | 208 |
| Above 1 and below 2 | 1,509 | 1.669 | 72.7% | 412 |
| Exactly 2 | 8,246 | 1.849 | 92.3% | **636** |

The cutoff would miss about **73 of 308 zero-rated sounds** per run. It would also flag about **636 perfect sounds**. Even a 7.7% false-alarm rate on perfect sounds generates many interruptions because 79.3% of the sample received a perfect score. We cannot classify every intermediate grade as either a mistake or an acceptable variant from these ratings alone.

The 1.5 cutoff illustrates the problem using existing predictions. It was never validated as a feedback rule. The shared model's low-vs-perfect AUC of 0.891 also needs context. Within the same speaker and expected sound it fell to 0.853, and the two examples could still come from different words.

### Why the average can look reassuring

| Prediction rule | Pooled mean absolute error ↓ | Pooled RMSE ↓ |
|---|---:|---:|
| Always give a 2 | **0.1567** | 0.4535 |
| Mixed six-projection grader | 0.2171 | **0.3715** |

Always giving a 2 gets most examples exactly right, so it wins on mean absolute error. Its large misses on poor productions hurt it more under RMSE. The grader's pooled RMSE of 0.3715 weights every sound equally. Its equal-family RMSE of 0.3525 gives the 69 affricates the same total weight as the 4,162 vowels.

**The practical question is how many serious errors we can catch at a tolerable rate of unnecessary corrections.** A single average cannot answer it.

## Next experiments

The following studies are proposals. The operating points, training sizes and practice groups are starting choices for a protocol. No new training or participant study has been run for this report.

### 13. Detect serious errors at a controlled false-alarm rate

This is the first priority. Compare the current grader with weighted regression, a class-balanced classifier, focal loss that emphasizes hard cases, ordered grade prediction, pairwise ranking, modelling acceptable examples, and a two-stage detector that estimates severity after identifying a likely mistake.

1. Write down the primary comparison and error definitions before fitting. Report exact zeros separately from the broader group rated 1 or lower. A 1 can describe an acceptable accent.
2. Split training speakers into groups. Fit on all but one group at a time and score the excluded group. Use only these training-speaker predictions to select models and thresholds. Keep the saved test predictions out of fitting and threshold selection.
3. Compare recall on zeros at proposed false-alarm targets of **1%, 5% and 10%** on perfect sounds. Report the actual rate achieved, the fraction of flags that are true errors, and how closely predicted probabilities match observed outcomes. Show intermediate ratings separately.
4. Break results down by sound family and report counts. Resample the same speakers across models to estimate uncertainty in their differences. Confirm the preferred rule on fresh speakers with independent judgments of acceptable variants.

Advance a detector if it catches more serious mistakes at comparable false-alarm rates and the improvement holds on fresh speakers. Leave uncertain cases ungraded.

### 14. Verify omissions and substitutions independently

Collect or obtain independently marked recordings with actual sound identities and boundaries. The annotated L2-ARCTIC subset is a candidate if access permits. Test the detector against the existing forced-alignment approach.

| Attempt at *speak* | What to check |
|---|---|
| A slower correct reading | Does progress wait without reporting a missing sound? |
| *Seek* | Can the detector identify the absent **p**? |
| *Steak* | Can it distinguish a **t** substitution from an omission? |
| A final **k** without an audible release | Does it allow a variant judged acceptable by listeners? |

Measure event precision, recall, timing error and confusion between sound types. Include repeated attempts at the same word so improvement can be tested directly.

### 15. Find out how much more recognition data helps

Compare approximately 0, 1.5, 5, 10 and 25 hours of extra transcribed speech. Consider 50 hours only if earlier gains justify the cost. Run both matched-compute and expanded-compute comparisons. Include an established phone recognizer where feasible. Check whether fewer transcript edits also mean better boundaries and fewer missed mistakes on independently annotated speech.

### 16. Measure a complete live system

Compare a smaller streaming encoder, reuse of earlier computations and a model trained to imitate the offline features with limited audio context. Give the reference and attempt the same context limits. Measure microphone-to-screen delay, drift from the offline path and sustained throughput on the intended device. Test whether a responsive cursor can be paired with a more detailed assessment after each attempt.

### 17. Find out whether learners improve

First ask people to locate a brief change and follow a steady section using raw and adaptively smoothed displays in randomized order. Then, with consent and input from deaf and hard-of-hearing collaborators, compare audio practice alone, a visual path, a path with checkpoints, and a path with checkpoints plus personalized feedback.

Use matched word lists and balance the order of practice conditions. Have listeners who do not know the condition rate recordings before practice, immediately afterward **with the display removed**, after a delay and on new words containing the same sounds. Record cursor-following accuracy separately. The outcome that matters is improvement that lasts and transfers to unfamiliar words.

## Reproduction

[Original experiment plan](../Articulate_Experiment_Plan.md) · [Prototype roadmap](../Articulate_Roadmap.md) · [Research code and reproduction commands](../trajectory/README.md)

The links above point to local reports, aggregate tables and browser replays. Keep the original audio, model caches and individual learner predictions local. The following read-only check reproduces the cutoff table and pooled errors from the existing SpeechOcean762 adult evaluation split. It requires the local research environment and the mixed-model predictions described in the [transfer protocol](Transfer-protocol.md).

Run from the repository root.

```sh
cd research/trajectory
.venv/bin/python -B - <<'PY'
import numpy as np

with np.load("../../.data/trajectory/transfer/mixed-grades.npz") as data:
    y, p = data["y"], data["separate"]
assert p.shape == (3, 10401) and y.shape == (10401,)
groups = [y == 0, (y > 0) & (y <= 1), (y > 1) & (y < 2), y == 2]
for group in groups:
    scores = p[:, group]
    print(group.sum(), scores.mean(), (scores >= 1.5).mean(),
          (scores < 1.5).sum(axis=1).mean())
for name, errors in [("always 2", 2 - y), ("six projections", p - y)]:
    print(name, np.abs(errors).mean(), np.sqrt((errors ** 2).mean(axis=-1)).mean())
PY
```
