# Can unlabeled speech improve an eight-dimensional pronunciation trajectory?

**For this pilot, I’d pretrain with both masking and reconstruction, then switch to ranking alone.** With 800 extra recordings this schedule took 36-way syllable matching from 63.9% to 69.9%, and digit matching from 78.1% to 80.7%. Reconstruction alone before ranking already reached 69.0% on syllables. Adding masking improved that result by about one percentage point. Masking alone before ranking did best on the two digits absent from training.

[Means](Masking-means.csv) · [Scores by held speaker and seed](Masking-runs.csv) · [Errors for each consonant pair](Masking-pairs.csv) · [Experiment code](../trajectory/masked_study.py)

## Six schedules with 80 labeled and 800 extra clips per fold

Entries are percent correct. Each row uses the same eight output coordinates per frame, five training speakers and one held-out speaker per fold. Each of the six speakers took a turn as the held-out speaker. We averaged three initializations per fold, then the six folds equally.

| Schedule | All digits | Trained digits | New digits | 36 syllables | Initial consonants |
| --- | ---: | ---: | ---: | ---: | ---: |
| A · Ranking only | 78.1 | 77.0 | 82.6 | 63.9 | 84.4 |
| B · Reconstruct, then rank | 78.5 | 77.0 | 84.6 | 69.0 | 84.9 |
| C · Reconstruct, then continue reconstruction during ranking | 73.7 | 70.9 | 84.8 | 65.7 | 82.6 |
| D · Predict masked frames, then rank | 80.4 | 78.2 | **89.2** | 64.8 | 83.0 |
| E · Predict masked frames, then continue prediction during ranking | 75.7 | 72.9 | 87.0 | 64.5 | 83.1 |
| F · Reconstruct and predict masked frames, then rank | **80.7** | **78.9** | 87.8 | **69.9** | **86.3** |
| Extra control · Twice as many ranking updates | 78.7 | 77.5 | 83.4 | 65.2 | 85.3 |

**What the columns measure**

- For each held-out voice we matched 50 queries against ten reference digits from each of the other five voices separately. The trained and new columns group the queries by whether their digit appeared in training. Both still give ten choices. Zero and nine were excluded from both training stages. Their reference examples are available at evaluation. These two digits may be easier to distinguish, so compare schedules within each column. The CSV also reports a separate two-choice test between zero and nine.
- The 36 consonant-vowel-consonant syllables came from a different UCLA collection. We used the same 144 evaluation clips in every run, matching each clip against the other voice at the same speed. Neither voice nor any UCLA clip was used to train these projections. The final column restricts the choice to pairs with the same vowel and final consonant, averaged over 27 pairs. The project has explored these recordings before.
- Every comparison uses mean Euclidean distance along a dynamic time warping path, with credit shared on ties. This measures matching given a reference. It does not establish whether the paths correspond to tongue movements or whether feedback helps a learner.

![Score differences by fold on digits and syllables](Masking-folds.svg)

**How consistent were the changes?** F beat A in five of six speaker folds for digits and five of six for UCLA syllables. On the syllables the change ranged from −0.9 to +12.3 percentage points. F beat the longer ranking control in all six folds on syllables, and beat reconstruction pretraining alone in four. Those folds reuse the same two UCLA speakers, and the digit training sets overlap. These are descriptive comparisons. Treating all seed runs or all pairwise decisions as independent would exaggerate the evidence.

**Why separate the training stages?** Continuing reconstruction during ranking cost 4.8 points on digits compared with stopping reconstruction after pretraining. Continuing masked prediction cost 4.7 points compared with stopping it. Both declines appeared in all six speaker folds. This comparison tests one auxiliary weight. Before any ranking updates, reconstruction, masking and both together reached only 36.3%, 40.0% and 39.7% respectively on digits.

## Does ten times as much unlabeled audio help?

We kept the 80 labeled recordings and all update counts fixed, then repeated the experiment using just 80 of the 800 auxiliary clips. The ranking-only controls reproduced exactly across both runs. Each auxiliary recording was seen 50 times in the small pretraining run and five times in the large run. The comparison trades repetition for variety.

| Pretraining and fine-tuning schedule | Digits with 80 → 800 extra clips | Syllables with 80 → 800 extra clips |
| --- | ---: | ---: |
| B · Reconstruction | 79.0 → 78.5 | 68.7 → 69.0 |
| C · Reconstruction continued | 70.0 → 73.7 | 66.1 → 65.7 |
| D · Masking | 80.8 → 80.4 | 67.5 → 64.8 |
| E · Masking continued | 78.6 → 75.7 | 65.9 → 64.5 |
| F · Both, then ranking alone | 79.8 → 80.7 | 70.1 → 69.9 |

There is no consistent benefit from adding more takes of the same words from the same speakers at fixed update count. We used the dataset labels to balance and separate splits, then discarded them for auxiliary training. This does not answer how well unlabeled conversational speech will scale. The next comparison should hold hours and updates fixed and vary the number of speakers and words. Reserve additional voices, whole word families and brief consonant contrasts before fitting anything.

## What happens to the trajectories?

| Schedule with 800 extra clips | Repeat distance ratio | Jitter | Speak margin | Release movement |
| --- | ---: | ---: | ---: | ---: |
| A | 0.447 | 1.235 | 0.198 | 1.192 |
| B | 0.423 | 1.083 | 0.207 | 0.866 |
| C | 0.508 | 1.051 | 0.168 | 0.684 |
| D | 0.448 | 1.220 | 0.169 | 0.969 |
| E | 0.493 | 1.144 | 0.173 | 0.890 |
| F | 0.409 | 1.094 | 0.161 | 0.795 |

- The repeat ratio divides mean distance between distinct takes of the same digit by mean distance between different digits from the same held-out speaker. F separated repeats from other digits best. Jitter divides the root mean square of successive changes in velocity by that of frame displacements. Lower values indicate smoother movement, which can also hide short events.
- All six schedules consistently put slowed US “speak” closer to the original than US “seek”. The margin is the distance to “seek” minus the distance to the slowed version, divided by their sum. This is one word contrast with a digitally slowed copy. It cannot establish sensitivity to genuine learner omissions.
- Release movement compares average frame displacement within 30 ms of the acoustic /k/ release cue with the whole-clip average, averaged across [two “speak” recordings](../trajectory/SPEAK.md). In F, movement around that cue was less pronounced than in A. This is a reason to check short consonants with annotated boundaries before using the smoother path for feedback. More movement can also be noise.
- On the 27 onset pairs F averaged 86.3%, yet “kal/tal” reached only 64.6% and “puk/tuk” reached 97.9%. Each pair has only eight decisions per model. The two speakers and repeated use of these recordings limit generalization.

## Sensitivity to mask placement

In the first pass six short clips lost all context to the mask and guards. Shortening the targets on 15 clips guaranteed at least two visible frames in every clip. All clean features stayed identical. The table uses the corrected runs. The best digit schedule with 800 extra clips changed from D (79.5%) to F (80.7%), with D now at 80.4%. F remained the best transfer schedule, moving from 70.6% to 69.9% on syllables. This sensitivity makes a 0.3-point difference between schedules weak evidence. Repeating the study with several mask draws per recording would test stability.

Both budgets were rerun using the current Speak crop. That crop affects only the last two trajectory columns. Independent repeats of the first seed with George held out reproduced all recorded metrics exactly for both budgets.

## Reproduction

Use the [trajectory environment](../trajectory/README.md) with the existing pinned WavLM Large, FSDD v1.0.10, UCLA CVC and [Speak](../trajectory/SPEAK.md) caches, plus FFmpeg on PATH. Run from research/trajectory on a Linux CPU.

```sh
export OPENBLAS_NUM_THREADS=1 OMP_NUM_THREADS=1 MKL_NUM_THREADS=1
OMP_NUM_THREADS=5 MKL_NUM_THREADS=5 python masked_features.py
python masked_study.py --workers 6
python masked_study.py --workers 6 --small
python masked_results.py --output ../Articulate_Progress
python ../Articulate_Progress/plot_masking.py
python -m pytest -q -p no:cacheprovider test_masked_metrics.py test_masked_study.py
```

- For each training speaker and digit 1–8 we used FSDD takes 5 and 6 for ranking, takes 11–30 for auxiliary training (11–12 for the smaller pool), and take 10 of all ten digits as references. Held-speaker queries were takes 0–4. Standardization used labeled training frames only. No learner recordings or model updates to WavLM were involved. These exclusions apply to the small downstream model. We cannot verify the original WavLM pretraining inventory from this study.
- The frozen model produced clean 1,024-dimensional layer 9 frames. On the second pass we replaced one contiguous span with WavLM's mask vector before the context encoder, plus one guard frame on either side where possible. Targets were the clean frames inside the span only. The seed was 481. Each clip kept one fixed mask. Of 960 clips, 313 had two target frames, 334 had four and 299 had eight, about 40, 80 and 160 ms at a 20 ms hop. Fourteen short clips had five to seven targets. The guard rule left at least two visible frames in every clip. Six clean batched extractions matched the prior cache within 0.00029 maximum absolute difference.
- The learned path uses a 1,024-to-32 linear layer with GELU, a residual five-frame convolution with GELU, then a linear projection to eight values. A shared linear decoder predicts standardized clean features. These are offline trajectories with future context.
- Each pretraining stage has 250 updates of 16 clips. Reconstruction uses all valid clean frames. Masking predicts the clean target from the corrupted view. Both use per-utterance mean squared error averaged across the batch. F averages both losses on the same clips, requiring two encoder passes. Ranking uses 250 matched batches of 16 cross-speaker triplets with a normalized distance margin of 0.1. C and E add 0.1 times the auxiliary loss on another minibatch. Adam starts fresh at 0.001 for each stage, with gradient norm clipped at one. Seeds were 11, 23 and 47. The longer control runs for 500 ranking updates. Update counts match across B–F, while computational costs differ.
- The local cache under `.data/trajectory/masking/` stores paired features and per-fold scores. The CSV rows labeled `rec`, `mask` and `both` are pretraining-only checkpoints. The `long` control continues A. Pool size for A and long identifies which run produced the row. Neither uses the auxiliary pool. The per-pair CSV reports error fractions, while the other CSVs report accuracy fractions and trajectory metrics. The scripts retain scores only, with no trained weights saved.
