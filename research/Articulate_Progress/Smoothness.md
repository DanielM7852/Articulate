# Does masking steady the practice cursor?

**Keep ranking alone for the next prototype.** Masked prediction helped matching slightly, but it did not reliably steady the path while keeping short changes visible. The explicit penalty and the display filter both reduced jitter substantially. They also removed too much of the movement the learner would need to see.

[Play 16 recordings side by side](Smoothness.html) · [Compare speakers](Smoothness-folds.svg) · [Read the original plan](Trajectory-smoothness-8h.md)

**The primary question remains unresolved.** The plan required at least 10 recordings with stable holds and 10 isolated changes per held-out speaker. All eight voices cleared the event minimum. On digits, Theo had only six recordings with holds and Yweweler had none. We kept the rule fixed. Independently of this coverage problem, every candidate missed at least one movement or range requirement.

## What changed on screen

Each cell gives **digits / UCLA**. Jitter reduction is the percentage decrease in height jitter during holds relative to ranking alone. Movement and range are percentages of the baseline retained, with a minimum of 90% for each on each collection. The last column gives the change in absolute timing error. The limit was a 20 ms increase.

| Method | Less hold jitter | Peak movement kept | Height range kept | Timing change, ms |
| --- | ---: | ---: | ---: | ---: |
| B · Masked latent prediction | 14.0% / 2.2% | 96.8% / 88.9% | 88.8% / 86.9% | −2.8 / +6.7 |
| C · Hold penalty | 55.0% / 69.1% | 72.7% / 61.1% | 60.8% / 76.2% | −6.7 / +10.0 |
| D · Both objectives | 53.3% / 69.7% | 67.1% / 70.1% | 61.4% / 64.3% | −7.2 / +16.7 |
| A-filter · Causal display filter | 47.3% / 55.3% | 60.7% / 58.2% | 92.2% / 87.3% | +1.7 / 0.0 |

The digit jitter means use five measurable voices, including Theo. All six contribute to movement, range, timing and matching. UCLA has two voices. We averaged seeds within each speaker and weighted speakers equally, then took ratios of the means. The event measures are medians within each speaker and seed. Timing measures the distance from a spectral peak, so an earlier or later cursor peak can have the same error. It does not measure live latency.

![Change in hold jitter and retained peak movement for each speaker](Smoothness-folds.svg)

### Why the masking result is fragile

- **Coverage matters.** Four of the five measurable digit voices improved with B. George and Nicolas improved by 25.9% and 27.7%. Jackson worsened by 0.6%. Restricting the summary to the four voices with enough holds changes the estimated reduction from 14.0% to 16.4%. That sensitivity check cannot substitute for the missing voices or establish a pass at 15%.
- **The random seed matters.** With the first mask draw, UCLA jitter increased by 24.3% and 9.6% for seeds 11 and 23, then fell by 39.5% for seed 47. The two speaker means moved in opposite directions. Taking the second mask draw instead gave a 13.1% mean reduction on UCLA and 15.1% on digits. Height range still fell to 87.7% and 79.9%, respectively.
- **The fixed display sees less of the model.** On UCLA, the three warm-up axes captured 72.9% of A's eight-dimensional variance and 43.2% of B's. The raw eight-dimensional hold jitter rose from 1.781 to 1.957 while displayed height jitter fell from 0.651 to 0.636. Radius jitter fell from 0.956 to 0.879 but colour jitter rose from 0.777 to 1.072. This pattern is consistent with a change in direction or scale of the representation. It weakens the case for a general smoothing effect.
- **Adding masking to the penalty gave no consistent gain.** Compared with C, D reduced jitter slightly more on UCLA and slightly less on digits. With the second draw, D reduced jitter by 53.2% on digits and 63.4% on UCLA. Neither draw preserved enough range.
- **Predicting the full feature vector also shrank the path.** E predicted 1,024 clean standardized features at hidden frames with the same ranking exposure. Jitter fell 21.1% / 34.2%, but peak movement retained was 82.1% / 65.7% and range retained was 60.8% / 69.5%. This was a training-only prediction head. None of the branches required full-frame reconstruction.

## Matching on familiar prompts from unfamiliar speakers

| Method | 10 digits | 36 UCLA syllables | 27 UCLA onset pairs | UCLA fast | UCLA slow |
| --- | ---: | ---: | ---: | ---: | ---: |
| A · Ranking | 89.62% | 85.88% | 97.53% | 80.56% | 91.20% |
| B · Masked latent | 89.98% | 87.96% | 97.99% | 81.02% | 94.91% |
| C · Hold penalty | 89.93% | 82.41% | 96.45% | 77.31% | 87.50% |
| D · Both | 90.87% | 85.42% | 98.92% | 81.48% | 89.35% |
| B2 · Second draw | 90.47% | 87.27% | 98.30% | 83.33% | 91.20% |
| D2 · Second draw | 90.71% | 84.72% | 96.91% | 80.56% | 88.89% |
| E · Masked features | 90.73% | 88.19% | 97.53% | 81.94% | 94.44% |

A-filter leaves every matching score unchanged. B gained 0.36 percentage points on digits and 2.08 points on UCLA. The gain on slow syllables was larger than on fast ones. C lost 3.47 points on UCLA, exceeding the two-point limit. D had the best core digit and onset scores, yet lost roughly a third of peak movement on both collections.

**Where matching failed.** For B, digit 4 was least accurate at 80.4%. Lucas gained 5.9 points overall while Jackson lost 2.0. On UCLA, “tuk” was correct just 41.7% of the time in the full 36-way task, even though B scored 95.8% on the restricted “puk/tuk” contrast, down from 100% for A. “Kal/tal” rose from 87.5% to 91.7%. Pairwise performance can hide errors against other prompts. These comparisons reuse recordings, and the two UCLA speakers cannot establish population performance.

**Repeatability.** On digits, the mean same-digit versus different-digit distance between repetitions by the held speaker was 0.350 as a ratio for A and 0.338 for B. Across voices, the mean distances to correct and incorrect references were 2.134 and 4.512 for A, versus 2.227 and 4.876 for B. A model's scale affects these absolute distances.

## Inspect the replay

Start with **“sig” slow** to see a hold, then compare **“puk” and “tuk” fast** and **“kal” and “tal”** at both speeds. The green bands come from the audio. Several short examples have none. On **US “speak”**, inspect the peak near 0.23 s, then compare the slowed version and “seek”. The UK reading has a hold but no isolated spectral peak under this threshold. These markers cannot replace independent consonant checkpoints.

All five paths use seed 11 and the same display fitted on the UCLA male training takes. The UCLA replay clips come from the other voice. The dictionary clips are illustrative external examples, the slowed clip reuses the US source, and “seek” is a separate word. See [recording credits and processing](../trajectory/SPEAK.md#recording-credits). Keep the replay local.

## What ran and how to reproduce it

On 23 December 2026, the local CPU study completed all **96 core fits and 72 additional fits**. Each of eight speaker folds and three seeds shared one 250-update ranking warm-up and one training-only PCA projection. A through E and the two repeat draws each received another 250 identical ranking batches with fresh Adam optimizers. The display filter uses equal weights on the current value and previous filtered value. There was no additional unlabeled pool. Every held-out prompt was familiar.

- FSDD v1.0.10 used 250 training clips per fold, 50 held-out queries and five other reference speakers. UCLA CVC used 216 training clips and 72 held-out queries against the other voice at matched speed. Features came from frozen whole-clip WavLM Large layer 9. The encoder maps 1,024 inputs through 32 hidden units and a five-frame residual convolution to eight outputs.
- One masked span per training clip covered two or four frames before contextualization. Guard frames excluded adjacent overlap and left at least two visible frames. Both draws used the same 732 training-eligible recordings and differed on 713 of them. B and D used a clean teacher with exponential decay 0.99. C and D penalized second differences only inside stable regions. All evaluation used clean audio.
- **Calibration adjustment.** The original 20-batch median ranking gradient was zero in all 24 warm-ups because most triplets already met the margin. With weights frozen, we sampled additional training batches until 20 gave nonzero gradients, requiring 84–869 draws. We targeted 10% of that active median per auxiliary, with the original 20-batch auxiliary medians. No extra optimizer steps were taken. This measures the strength of an active update and may overweight auxiliary objectives relative to the typical batch. [Calibration records](Smoothness-calibration.csv)
- Holds used 25 ms windows, 20 ms hops, a −35 dB activity cutoff and the training 40th percentile of adjacent normalized spectral changes. We excluded ±40 ms around changes above the 90th percentile, then required five consecutive stable frames. This yielded 17.74 seconds across 105 digit clips and 14.82 seconds across 64 UCLA clips. The primary measure pools squared height second differences at eligible centers before taking the square root. Height uses the warm-up training standard deviation. Voicing is an autocorrelation proxy.
- Brief changes used local spectral maxima within ±80 ms, keeping the stronger peak when windows overlapped. There were 263 digit and 204 UCLA events. Peak movement is the largest adjacent displacement in standardized three-channel coordinates within that window. Range spans the 5th to 95th percentile of displayed height. All paths were finite and nonconstant.
- **Verification.** The first cache comparison stopped on a small numerical mismatch. With both CPU thread settings at five, all 1,236 clips passed the original tolerance and the maximum relative frame error was 0.0026%. Extraction took 175 seconds and peaked at 1.96 GiB. The training-only pilot took 21.4 seconds. Four single-thread workers ran the study, with a maximum recorded resident size of 1.23 GiB per worker. The core run resumed from saved checkpoints after an interruption during seed 47. The pilot and the corresponding production warm-up and four branches had identical weights.
- Review caught eight event markers that were weaker than a neighboring peak. We corrected the local-maximum check and rescored every branch. All 4,320 clip-by-fold hold and voicing masks matched the originals. All 168 saved branch checkpoints reproduced their arrays and scores exactly. The original matching evaluators and an independent height-jitter calculation reproduced the results. The research suite passed 133 tests and Ruff. Offline Chromium checked playback, scrubbing and five synchronized markers across 16 recordings, plus mobile width.

[Reproduction commands](../trajectory/README.md#hold-smoothness-on-familiar-prompts) · [Means](Smoothness-means.csv) · [Speaker folds](Smoothness-folds.csv) · [Individual runs](Smoothness-runs.csv) · [Prompt and onset results](Smoothness-prompts.csv)

**Next test.** Collect or identify longer sustained sounds across speakers with independently marked transitions, then repeat the comparison using a display with a fixed interpretation. The current PCA axes have no established phonetic meaning. Whole-clip processing uses future audio. Only a streaming test can establish live latency, and a learner study is needed to measure whether people can use these paths to correct pronunciation.
