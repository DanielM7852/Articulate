# How many values should we keep?

**1,024 → 8 had the highest mean accuracy on held-out voices at 89.64%.** The strongest four-output setting was 1,024 → 4 at 87.41%. The original 32 → 4 baseline scored 75.43%. Comparing uncompressed WavLM features directly with the same distance rule gave 66.80%.

[Summary](Width-summary.csv) · [Per speaker](Width-speakers.csv) · [All runs and per-digit results](Width-runs.csv) · [Slides](Articulate-Progress.pdf)

## Accuracy on unfamiliar voices

Each row describes what the encoder sees at each moment. The first two rows use PCA fitted only to training recordings. The last row receives all standardized WavLM layer 9 features. Each column describes how many values the encoder emits per frame. Higher accuracy is better. Chance is 10%.

| Input | 4 outputs | 8 outputs | 16 outputs |
| --- | ---: | ---: | ---: |
| 32 | 75.43% | 79.88% | 82.25% |
| 64 | 78.24% | 83.96% | 85.64% |
| 1,024 | 87.41% | 89.64% | 89.45% |

For a four-channel cursor, switching from 32 PCA inputs to all 1,024 inputs changed accuracy by +11.99 percentage points. Accuracy improved for all six speakers. The difference between 1,024 → 4 and 64 → 16 was +1.77 points.

## What changed for each speaker?

All changes are percentage points of held-out accuracy. We averaged each speaker’s five seeds before subtracting scores. The last column shows the smallest and largest changes across the six speakers. Each comparison changes just one width.

| From | To | Mean change | Speakers improved | Range of changes |
| --- | --- | ---: | ---: | ---: |
| 32 → 4 | 32 → 8 | +4.45 | 6/6 | +0.16 to +7.60 |
| 32 → 8 | 32 → 16 | +2.37 | 6/6 | +0.08 to +3.92 |
| 64 → 4 | 64 → 8 | +5.72 | 6/6 | +2.16 to +7.76 |
| 64 → 8 | 64 → 16 | +1.68 | 5/6 | +0.00 to +4.16 |
| 1,024 → 4 | 1,024 → 8 | +2.23 | 6/6 | +0.08 to +5.20 |
| 1,024 → 8 | 1,024 → 16 | -0.19 | 3/6 | -1.84 to +1.84 |
| 32 → 4 | 64 → 4 | +2.81 | 5/6 | -1.60 to +5.36 |
| 64 → 4 | 1,024 → 4 | +9.17 | 6/6 | +4.64 to +18.80 |
| 32 → 4 | 1,024 → 4 | +11.99 | 6/6 | +8.56 to +21.04 |
| 32 → 8 | 64 → 8 | +4.08 | 6/6 | +2.40 to +5.68 |
| 64 → 8 | 1,024 → 8 | +5.68 | 6/6 | +1.76 to +11.12 |
| 32 → 8 | 1,024 → 8 | +9.76 | 6/6 | +5.68 to +14.08 |
| 32 → 16 | 64 → 16 | +3.39 | 6/6 | +0.96 to +7.12 |
| 64 → 16 | 1,024 → 16 | +3.81 | 6/6 | +0.08 to +6.16 |
| 32 → 16 | 1,024 → 16 | +7.20 | 6/6 | +4.80 to +12.56 |

## Accuracy on new recordings from familiar voices

| Input | 4 outputs | 8 outputs | 16 outputs |
| --- | ---: | ---: | ---: |
| 32 | 83.98% | 87.75% | 89.48% |
| 64 | 90.79% | 93.69% | 94.73% |
| 1,024 | 96.49% | 97.34% | 97.25% |

## How the numbers were measured

- We used the [same six speaker splits](../trajectory/README.md#six-speakers-reading-digits) from the [Free Spoken Digit Dataset v1.0.10](https://github.com/Jakobovski/free-spoken-digit-dataset/tree/v1.0.10). In each split, five people supplied the training data and the sixth supplied 50 unseen queries. For each query, the model picked the nearest digit path from a different speaker. The ten candidates came from a single reference voice at a time. We averaged over five reference voices for an unseen query and four for a familiar query.
- All nine settings used a 16-unit GELU hidden layer, Adam at 0.001, 500 reconstruction updates and then 500 ranking updates on the encoder. Each ranking batch contained 16 cross-speaker triples. We used five seeds per speaker and setting. The 270 runs reuse 300 held-out query recordings. All 30 original 32 → 4 scores were reproduced, including the per-digit breakdown.
- This compares complete model designs. Wider inputs increase parameter count and change the reconstruction task. Even the full input passes through 16 hidden units. The results cannot isolate information lost to PCA or establish how much pronunciation information WavLM contains.
- This is an exploratory comparison on six speakers already used to develop the approach. The highest mean needs confirmation on new speakers and closer sound contrasts. Matching digit labels does not establish that a four-channel display preserves articulator movements or helps learners.
