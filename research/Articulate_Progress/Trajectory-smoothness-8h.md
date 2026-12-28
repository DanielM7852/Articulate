# Eight hours to test whether masking makes a better practice path

**Decision for hour eight** — Should the next cursor prototype use ranking alone, a simple display filter, masked prediction, or an explicit smoothness penalty? The main test is whether masking alone steadies the cursor during sustained sounds while keeping short changes visible.

This is a proposed local experiment. The [roadmap](../Articulate_Roadmap.md) calls for steady holds and separate consonant checkpoints. The [previous study](Masking.md) used extra recordings and held out two digits. It found that masked pretraining changed whole-clip jitter from 1.235 to 1.220. It did not measure steadiness during holds separately. This time, **every training recording has a prompt label and every test prompt occurs in training**.

## Eight-hour schedule

Times are elapsed from launch. The budget includes implementation, validation and analysis.

| Elapsed | Work | Exit condition |
| --- | --- | --- |
| 00:00–00:30 | Restore the [local Python environment](../Articulate/research/trajectory/README.md#reproduce-from-this-directory). Verify model and audio caches, speaker splits and disk space. Freeze the run manifest. | One clean batch and one masked batch agree on lengths. No audio overlaps across training and evaluation. |
| 00:30–01:30 | Mark stable and changing regions from the audio. Build the measurements and display filter. Start extracting masks for the labeled takes. | Inspect 12 training clips across vowels, fricatives and stop releases. Test a constant path, noisy hold, ramp and sharp step. |
| 01:30–02:45 | Add the masked latent and curvature losses to the existing temporal encoder. Save checkpoints and per-clip paths. | Verify gradients, padding, teacher updates, loss scaling, visible context and reproducibility. |
| 02:45–03:15 | Time one fold on a training-only split. Check for collapse. Estimate remaining wall time from the measured throughput. | Freeze settings before scoring any held-out voice. Establish which runs will fit. |
| 03:15–05:15 | Run the four core conditions on UCLA and spoken digits. Finish seed 11 across all conditions and folds before adding 23 and 47. | Up to 96 matched fits, with resumable results and training logs. |
| 05:15–06:15 | Compare the display filter, check a second mask draw and run the optional target comparison if time permits. | Separate the effect of the objective from filter delay and mask placement. |
| 06:15–07:15 | Evaluate all completed matched runs. Plot each speaker's change and replay the same examples side by side. | Report failures by sound, speaker and speed alongside means. |
| 07:15–08:00 | Replay one saved checkpoint, verify the tables against raw results and write the decision. | A report, fold-level CSV, visual examples and one recommendation, including an inconclusive outcome if warranted. |

## Core comparison

Start each fold and seed with 250 supervised ranking updates. Save that checkpoint and branch from it. Run 250 more matched ranking updates per branch with fresh, identical optimizers. This gives the clean teacher a useful starting representation and isolates the effect of adding each loss during training.

| Run | Final 250 updates | Question |
| --- | --- | --- |
| A | Ranking | How stable is the encoder by itself? |
| B | Ranking + masked latent prediction | Does predicting missing spans encourage smoothness on clean speech? |
| C | Ranking + curvature penalty during holds | How much can a direct penalty accomplish? |
| D | Ranking + both objectives | Does masking add anything once we explicitly smooth holds? |
| A-filter | Apply a causal exponential moving average to A at display time | Can we get the same benefit without changing the model? |

**Primary comparison** — B versus A. Compare C with A to measure direct smoothing, D with C to isolate masking's added contribution, and each candidate with A-filter for practical value. A-filter needs no training. Use 0.5 times the current display value plus 0.5 times the previous filtered value, initialized at the first frame. Keep its underlying ranking scores unchanged. Measure the filter's delay on the displayed path.

### Training details

- Reuse [the temporal encoder](../Articulate/research/trajectory/masked_study.py) with frozen WavLM Large layer 9, 1,024 inputs, 32 hidden units, a five-frame residual convolution and eight outputs. Keep the same initial weights, training clips, 16-triplet batches, normalized DTW margin of 0.1, Adam at 0.001 and gradient clipping at one across branches. Fit scaling on training frames only.
- For B and D, mask one span of two or four frames, roughly 40 or 80 ms, before WavLM's contextual layers. Use [the existing guard rule](../Articulate/research/trajectory/masked_features.py) and keep at least two visible frames. Use the same mask draws across branches. Cache new pairs for the labeled takes. The previous auxiliary cache covers different recordings.
- Predict the eight clean latent values at hidden frames only. Use a training-only linear prediction head and a clean teacher initialized from the shared checkpoint. Stop gradients through the teacher and update its weights by exponential averaging with decay 0.99. Average squared error over hidden frames within each clip, then over clips. Scale errors by the clean teacher's running variance with a numerical floor. Discard the head and teacher at evaluation.
- For C and D, penalize mean squared second differences of the clean path only where three consecutive frames are in the same stable region. Divide by training-batch latent variance with a floor. Exclude padding, silence and transition neighborhoods. Skip clips without eligible frames and log coverage. Keep ranking on the clean path throughout.
- Set each auxiliary weight once using training batches at the shared checkpoint. Target an auxiliary gradient norm on the encoder of 10% of the ranking gradient norm, using the median over 20 batches. Use identical weights in the corresponding single and combined branches. If a median is zero or nonfinite, diagnose it before proceeding. Log the resulting weights. Treat this as an initial setting.

## Data and controls

Use [the existing speaker splits and samplers](../Articulate/research/trajectory/speaker_folds.py) separately for each collection. Each training recording is eligible for every loss. No extra unlabeled pool, external compute or learner recordings are needed.

| Collection | Training in each fold | Evaluation |
| --- | --- | --- |
| UCLA, 36 consonant-vowel-consonant syllables | One speaker, two speeds, three takes per prompt and speed, 216 clips | Hold out the other speaker. Use the fourth take at each speed and the training speaker's separate fourth take as reference. Reverse roles. Report 36-way accuracy and 27 onset contrasts. |
| FSDD, ten digits | Five speakers, takes 5–9 of every digit, 250 clips | Hold out each of six speakers in turn. Query takes 0–4 against each other voice's take 10. Report ten-way accuracy and repetition consistency. |

Four branches × eight folds × three seeds gives 96 branch fits and 24 shared warm-ups. The two collections answer different questions. Keep their results separate. Average seeds within each speaker fold before summarizing. These are familiar research datasets, so the comparisons are exploratory.

## What counts as smoother?

**Measure what a learner would see.** For each fold, fit a three-component PCA display on the shared warm-up's clean training paths. Freeze its axes and scale for all branches. Use elapsed time horizontally and map the components to height, radius and colour. Show all candidates at the same scale without per-clip stretching. Measure the displayed channels and the underlying eight-dimensional path separately. Check for axis rotation by reporting variance retained by the fixed projection. Use PCA for this diagnostic display only. The axes have no established phonetic meaning.

1. **Stable holds.** Use 20 ms audio hops. Exclude frames more than 35 dB below the clip's peak RMS. Compute change in the normalized magnitude spectrum between adjacent frames. Use the bottom 40% of active training-frame changes as the stable threshold and the top 10% as the transition threshold. Fix these cutoffs for evaluation. Require at least five consecutive stable frames and exclude frames within 40 ms of a transition. Report eligible time and clips, with voiced and unvoiced holds separated where possible. These are acoustic proxies.
2. **Primary endpoint.** Measure RMS second differences of displayed height during holds, divided by that fold's shared training height standard deviation. Pool eligible frames within a speaker. Report radius, colour, the corresponding eight-dimensional metric and [the earlier jitter ratio](../Articulate/research/trajectory/masked_metrics.py) as secondary checks. Score clean inputs with no test masks.
3. **Brief changes.** Choose the strongest spectral change in each ±80 ms neighborhood above the transition threshold. Exclude overlapping windows by retaining the stronger peak first. Measure the largest frame-to-frame displacement in standardized display coordinates within ±80 ms of each retained event. Record its absolute timing error relative to the spectral peak. Compare with A on the same events. Inspect the [“speak”, slowed “speak” and “seek” examples](../Articulate/research/trajectory/SPEAK.md) and the UCLA “puk/tuk” and “kal/tal” contrasts. Keep the full-feature checkpoint detector outside this comparison. Spectral changes are not verified phoneme boundaries.
4. **Useful distinctions.** Report cross-speaker accuracy, onset errors, same-digit versus different-digit DTW distance, and total display range. Inspect for collapsed paths, flat holds that erase contrasts, and jumps displaced into neighboring sounds. A silent or constant cursor cannot win.

## Decision rule

Use the same eligible regions for every branch. Require at least 10 clips with stable holds and 10 isolated events per held-out voice before applying the rule. Compute changes from paired speaker means within each corpus and check the movement and range limits separately on both corpora.

These are proposed engineering thresholds for the pilot. They have not been validated with learners. Lock them before examining held-out results.

| Requirement relative to A | Proposed threshold |
| --- | --- |
| Steadier height during holds | At least 15% lower mean hold jitter on digits, improvement in at least four of six digit folds, and improvement on average on UCLA |
| Preserve matching | At most 1 percentage point loss on ten-way digits and at most 2 points on each UCLA accuracy measure |
| Keep brief changes visible | Retain at least 90% of median peak movement and increase median absolute timing error by at most one 20 ms frame |
| Avoid collapse | Retain at least 90% of the baseline height range measured between the 5th and 95th percentiles, with finite, nonconstant outputs |

If B passes, masking alone is a candidate for the next visual test. If only C or D passes, credit the direct penalty and prefer C unless D gives a repeatable additional gain. If A-filter passes and its hold jitter reduction is within five percentage points of the best passing model or better on both collections, choose the simpler filter. If none passes, retain A and report the trade-off. If stable holds or events are too sparse to compare, mark that question unresolved. A pass justifies a learner study. Only a learner test can establish whether the display makes pronunciation easier to correct.

## Time and failure budget

The archives, frozen weights and prior results are local. The previous temporary Python environment is missing. Budget for restoration and use the measured pilot time to size the run. Start with four CPU workers, one thread each, and load WavLM once for feature extraction. Record elapsed time and peak memory. Keep raw clips, checkpoints, predictions, configurations and per-run status under ignored `Articulate/.data/trajectory/smoothness/`. Keep this study separate from the earlier masking cache.

- **If ahead**, repeat B and D with a second mask draw, then compare B with a branch predicting masked 1,024-dimensional WavLM features under identical ranking exposure. This tests whether the prediction target matters.
- **If behind**, drop the optional target comparison and second draw first, then reduce seeds uniformly. Preserve paired comparisons across speakers. Stop launching work at hour six. Report completed and missing folds explicitly.
- **If extraction fails**, run A, C and A-filter from cached clean features. Keep the masking question open. Masking contextualized layer 9 vectors would change the experiment.
- **If the runtime cannot be restored**, document the failed dependency and prepare the split manifest and review examples. Do not report new training results.

This is an offline test. Future context in WavLM and the convolution means it cannot establish live latency. A later streaming replay and a blinded learner task should test whether people can locate and correct an error from the cursor.
