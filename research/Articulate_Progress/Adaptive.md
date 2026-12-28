# A steadier cursor that still shows brief changes

**Prototype the adaptive display filter with a 50% cap.** Keep the existing ranking model, show progress alongside elapsed time, and evaluate consonants separately. On 2,340 additional digit recordings the filter reduced height jitter during holds by **28.6%** and preserved **98.6%** of peak movement. On UCLA syllables it reduced jitter by **32.9%** and preserved **99.8%** of peak movement. This is evidence for a visual prototype. It does not establish that a learner can interpret the path or improve pronunciation.

[Try the interactive comparison](Adaptive.html) · [Original protocol](Adaptive-protocol.md) · [Follow-up checks](Adaptive-extensions.md) · [Roadmap](../Articulate_Roadmap.md) · [Reproduce locally](../trajectory/README.md#adaptive-motion-alignment-and-learner-ratings)

## 1. Where should smoothing happen?

The [earlier experiment](Smoothness.md) found that aggressive smoothing could erase useful motion. We tested whether the acoustic signal could tell us when to ease off. Starting with the same ranking model A, we tried changing the training loss, preserving movement from a frozen copy of A, and applying a filter only to the three displayed values.

**How to read the table.** Each pair gives **additional digits / UCLA**. A higher reduction in hold jitter is better. Movement and height range should stay near 100%. We set a floor of 90% for each. The percentages compare equal-weight speaker means after averaging three seeds per speaker. A positive change in matching accuracy is better.

| Method | Less height jitter | Peak movement kept | Height range kept | Matching change, percentage points |
|---|---:|---:|---:|---:|
| Fixed 12.5% filter | 14.1 / 16.2% | 90.4 / 91.2% | 98.9 / 97.8% | 0 / 0 |
| Fixed 50% filter | 49.6 / 55.3% | 61.4 / 58.2% | 92.6 / 87.3% | 0 / 0 |
| Adaptive filter, 35% cap | 21.1 / 24.3% | 99.0 / 99.9% | 99.5 / 99.9% | 0 / 0 |
| **Adaptive filter, 50% cap** | **28.6 / 32.9%** | **98.6 / 99.8%** | **99.3 / 100.0%** | **0 / 0** |
| Adaptive filter, 70% cap | 37.4 / 42.9% | 98.2 / 99.9% | 99.0 / 99.9% | 0 / 0 |
| Binary hold loss, 2.5% | 40.7 / 57.3% | 72.6 / 71.6% | 71.0 / 85.0% | −0.46 / +1.85 |
| Adaptive loss, 1% | 35.0 / 57.8% | 61.8 / 54.1% | 73.9 / 64.7% | +0.15 / +2.55 |
| Adaptive loss, 2.5% | 49.2 / 65.1% | 50.9 / 51.4% | 65.0 / 62.8% | +0.19 / −1.85 |
| Adaptive loss, 2.5% + movement floor | 27.9 / 46.3% | 91.5 / 108.2% | 105.4 / 139.5% | −0.04 / +1.16 |

**The direct loss needed a safeguard.** Even the 1% version shrank brief motion. The same model could distinguish prompts without producing a large visible change. Training with a movement floor rescued much of the lost movement. At 2.5% it met the average lower bounds on the expanded panel, but one digit voice retained just 84.6% of peak movement and UCLA height range expanded by 39.5%. The floor penalizes under-shooting, so it leaves room to overshoot. The 5% protected branch lost 3.94 points on UCLA matching. A two-sided constraint is worth testing if we return to learned smoothing.

**The filter is simpler to control.** It leaves the underlying comparison and classifier untouched. The 50% cap was our primary candidate. Its lowest speaker-level retained peak on the additional recordings was 97.1%. The 70% cap is also promising and produced steadier holds. Compare these two in a blinded visual pilot before choosing the stronger setting. The 50% filter reduced radius and colour jitter by 30.1% and 30.0% on additional digits and 34.2% and 30.7% on UCLA. Mean absolute peak timing error did not increase in either collection.

### Apply it to the display

Every 20 ms, take a 25 ms audio window and compute the length-normalized magnitude spectrum. Let d be the largest difference between adjacent spectra over the current and two previous changes. Set τ to the training 40th percentile of active spectral changes. For a quiet or missing change, give the prior display zero weight. Otherwise use

    g = 0.50 × exp(−(d / τ)²)
    displayed[t] = (1 − g) × raw[t] + g × displayed[t−1]

Initialize with the first raw point. During a stable sound, a larger share of the last position carries forward. During a sharp change, the cursor follows the new value almost immediately. **Past50** estimates activity from the loudest RMS seen so far. It gave virtually the same results as G50, which used the whole clip's peak. Use Past50 for streaming experiments. Only its filter is causal. The underlying offline speech encoder still uses future audio.

**Why the timing of the filter matters.** Shifting the same weights by half a recording reduced the improvement to 9.3% on digits and 4.1% on UCLA. The aligned filter concentrates smoothing in the intended places. The same spectral signal defines the gate and the test regions, which favors a well-aligned gate. Brief spectral peaks are proxies for audible changes. They have no verified phoneme labels. The separate onset comparison below provides a check against prompt labels.

### Did the result repeat?

The earlier digit panel had only six qualifying recordings for Theo and none for Yweweler. We retained those results as inconclusive under the original rule. With the original filter candidate G50, available-case height jitter fell 27.7% on that panel. We then evaluated all 39 additional takes per digit and speaker, outside this model's supervised training. All 2,340 passed the duplicate and overlap checks. The same voices reappear, so this addresses take coverage, not population generalization.

| Held-out speaker | Recordings with holds | Isolated changes | Less jitter, G50 | Peak movement kept |
|---|---:|---:|---:|---:|
| George | 150 / 390 | 385 | 32.6% | 98.4% |
| Jackson | 239 / 390 | 275 | 29.8% | 99.2% |
| Lucas | 87 / 390 | 476 | 26.7% | 99.3% |
| Nicolas | 161 / 390 | 195 | 26.1% | 97.1% |
| Theo | 85 / 390 | 421 | 29.5% | 99.0% |
| Yweweler | 60 / 390 | 336 | 27.1% | 98.9% |
| UCLA female | 34 / 72 | 123 | 34.6% | 99.7% |
| UCLA male | 30 / 72 | 81 | 31.0% | 99.9% |

All eight cleared the minimum of 10 clips and 10 events on the expanded comparison. The filter passed the proposed engineering thresholds there. Ranking A matched 90.73% of additional digit trials and 85.88% of the 36-way UCLA trials. The filter cannot change those scores because it runs downstream. The model's internal scores alone do not tell us how distinguishable the paths look.

[All 16 conditions](Adaptive-means.csv) · [Speaker results](Adaptive-folds.csv) · [Seed-level results](Adaptive-runs.csv)

## 2. Should learners follow time or progress?

We made a fast target from three readings per prompt by one UCLA voice. We used the other voice's fourth reading at both speeds and then swapped voices. The progress algorithm can wait or advance up to three reference frames per update. Here it operates on whole-clip features, so the alignment decisions are forward-only but the features are offline. For each query, we also compared its displayed path against a different onset with the same ending. All 27 available contrasts were tested in both directions.

| Baseline A against fast targets | Fast error | Slow error | Fast onset choice | Slow onset choice | Slow frames in height band |
|---|---:|---:|---:|---:|---:|
| Elapsed time | 1.262 | 1.460 | 83.3% | 83.0% | 17.4% |
| Forward progress | 0.824 | 0.822 | 96.6% | 93.8% | 31.1% |
| Offline alignment | 0.762 | 0.805 | 96.3% | 93.5% | 31.9% |

Error is average absolute deviation across all three standardized channels. Forward progress lowered slow-reading error by **43.7%**. Both voices improved, from 1.288 to 0.736 and from 1.633 to 0.907. The correct onset choice rate rose 10.8 points. Height alone achieved 84.6% on slow readings with progress, compared with 93.8% using all three values. That supports testing the extra cues in the interface, although a distance calculation cannot establish that people can read them.

With Past50 applied to both target and attempt, the slow progress error was 0.811 and onset choice stayed at 93.8%. G50 gave 93.5%, G70 gave 94.1%, and protected training at 2.5% gave 93.5%. These are close on a small panel. The full-feature cost in the CSV uses the first template while the screen uses the average of three aligned readings. The comparison cannot isolate feature width.

**Do not grade a learner by whether they are outside this band.** Even after alignment, about seven in ten frames from a same-prompt slow reading fell outside the three-take height envelope. Preserve elapsed time separately and collect target readings from more speakers before setting tolerances. The changed-onset examples are different prompts. The experiment did not validate natural deletions, accents or correct unreleased stops.

[All alignment comparisons](Adaptive-alignment-all.csv) · [Baseline by voice and speed](Adaptive-alignment.csv)

## 3. Does a steadier cursor tell us who pronounced a sentence well?

We used [Speechocean762, OpenSLR 101](https://www.openslr.org/101/), from Zhang and colleagues, under CC BY 4.0. Its five expert raters provide a separate test of sentence pronunciation accuracy and fluency. There were 40 identical adult prompts across the official splits, all from just two speakers per side. We therefore tested whether summary statistics predict ratings across sentences. We made no phone-level claims.

Eight recordings per adult were selected by ID hash. The 536 training recordings from 67 adults and 488 test recordings from 61 other adults stayed separate. We fit a simple linear model with regularization selected by grouped training-speaker validation. Controls were duration, word count, words per second and active fraction. Added path statistics were the mean, spread, RMS velocity and RMS acceleration of each channel. The full-feature model added 1,024 mean WavLM values to the controls. The cursor encoder was frozen.

| Predictors | Accuracy error | Fluency error | Accuracy correlation within speaker | Fluency correlation within speaker |
|---|---:|---:|---:|---:|
| Timing and word count controls | 1.083 | 0.882 | 0.220 | 0.363 |
| Controls + raw cursor | 1.077 | 0.845 | 0.193 | 0.326 |
| Controls + Past50 cursor | 1.075 | 0.842 | 0.189 | 0.326 |
| Controls + full speech features | 0.935 | 0.674 | 0.154 | 0.344 |

Error is mean absolute difference on a 0–10 scale. Positive improvement means lower error. With 2,000 paired speaker bootstrap draws, Past50's accuracy improvement was 0.008 points (95% interval −0.056 to 0.076), and fluency improved by 0.040 (−0.007 to 0.090). Both intervals include zero. Full features improved accuracy by 0.148 (0.054 to 0.249) and fluency by 0.209 (0.108 to 0.309).

**Keep the scoring and display branches separate.** Full features predicted average differences across speakers much better than variation within one speaker. The correlation of predicted versus actual speaker-average accuracy was 0.903, but after subtracting each person's mean it was 0.154. These are different sentences, not before-and-after attempts. None of these models has demonstrated that it can tell a learner whether their latest attempt improved. The ratings apply to adult Mandarin-L1 speakers and cannot stand in for feedback from deaf and hard-of-hearing learners.

[Expert comparison and uncertainty intervals](Adaptive-expert.csv) · [Release documentation](https://github.com/jimbozhang/speechocean762)

## 4. Can the cursor keep up with speech?

**None of the 12 settings met all three budgets.** We wanted 95% of frames available within 150 ms, mean absolute error at most 0.35 training standard deviations on each channel, and less than one second of processing per second of audio. Four threads and four new frames per update came closest on latency. Waiting for more audio improved fidelity at the cost of delay.

| Extra audio | Median delay | 95th percentile | Compute / audio | Height error | Radius error | Colour error |
|---|---:|---:|---:|---:|---:|---:|
| 0 ms | 103 ms | 158 ms | 0.765 | 0.505 | 0.959 | 1.224 |
| 40 ms | 145 ms | 201 ms | 0.792 | 0.360 | 0.715 | 0.672 |
| 80 ms | 187 ms | 237 ms | 0.760 | 0.311 | 0.558 | 0.512 |

This table uses four threads and 80 ms updates. Past50 was applied to both the streaming approximation and the offline reference. At 80 ms extra context the raw errors were 0.313, 0.558 and 0.514. Smoothing barely changed the discrepancy. Shortening updates to 40 ms made the processor fall behind even with four threads (417–602 ms at the 95th percentile). With one thread, even the 80 ms updates needed 1.43–1.53 seconds of compute per second of speech.

We replayed 397 frames from 12 short clips, resetting between clips. Each update recomputed WavLM Large through layer 9 on the audio available so far. We recomputed the whole-clip reference on the same CPU setup and checked every frame against the saved features within 0.001 relative L2 error. Delay starts at the frame centre and includes buffering, queued work, preprocessing, the encoder and projection. We measured filtered errors afterwards. Microphone capture, filtering, alignment and rendering add costs outside this measurement. Each setting had one timing pass on this machine. A review caught redundant processing at the end of a clip. All reported runs flush the remaining frames once.

[All settings and raw errors](Adaptive-prefix.csv) · [Four-thread comparison](Adaptive-prefix-gate.csv)

## What to try next

1. **Test whether people can see the difference.** Randomize raw, 50% and 70% displays on the same recordings. Ask learners to identify the brief change and follow the steady section. Then measure performance on fresh attempts with the display removed. This separates preference from transfer.
2. **Test a streaming encoder that reuses previous computation.** Give the reference and attempt the same context limits. Recheck against the offline path as well, then time the complete microphone-to-screen loop on the target device.
3. **Validate consonant feedback separately.** Collect repeated attempts with independently marked onset times and errors. Check whether a separate event detector catches omissions and substitutions without penalizing acceptable variants. Keep the visual band descriptive until that evidence exists.

## Reproduction and checks

All 24 ranking controls reproduced the previous weights and losses after 250 updates. We trained 168 additional branches and checked that reloaded checkpoints reproduced paths and metrics. Training strengths in the first table describe the initial auxiliary gradient relative to the prior median active ranking gradient, calibrated over 20 batches. The protected loss uses frozen A as its movement reference. Filter percentages instead cap the contribution from the previous displayed point.

The three panels cover 14 speaker-panel combinations, three seeds and 16 conditions including A. The export contains [672 individual scores](Adaptive-runs.csv), [224 speaker rows](Adaptive-folds.csv) and [48 panel means](Adaptive-means.csv). These rows reuse voices and checkpoints. They are not independent participants. The local suite passed 153 tests and Ruff checks. The [interactive comparison](Adaptive.html) passed browser checks across 72 recordings. See the [reproduction commands](../trajectory/README.md#adaptive-motion-alignment-and-learner-ratings) for the run order and cache requirements.
