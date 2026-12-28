# Autoencoder pilot · 18 December 2026

**Keep the 32 → 16 → 4 model with GELU and Adam as the small baseline.** Carry both ranking and combined training into the next experiment. A four-value reconstruction model alone lost much of the distinction between “puk” and “tuk” on a new speaker. No change to the live cursor is justified yet.

[Run table](Autoencoder-runs.csv) · [Speaker control](Unseen-speaker-control.csv) · [Loss diagnostics](Baseline-diagnostics.csv) · [Reproduction instructions](../trajectory/README.md) · [Progress deck](Articulate-Progress.pdf)

## Can it match a new recording of a familiar voice?

These tables show average word-matching error. Lower is better. For each of two speakers, two speeds and two words, the first three takes trained the model and the last two formed the validation set. Preprocessing used the 24 training clips alone. Each of the 16 validation recordings was compared to four pairs of recordings by the other speaker at the same speed. Ties count half. These **64 comparisons reuse 16 clips**. Multiple training seeds measure sensitivity to initialization and sampling on this fixed split. They add no speakers or words.

Each run shares 500 reconstruction updates, then trains three separate branches for 500 updates each. Ranking asks the model to put matching words closer together. Combined training adds 0.1 times normalized reconstruction loss to ranking. All learned paths have four values per frame. Before training, 32 PCA values, 64 PCA values and full features each missed 3 of 64 comparisons. Four PCA values missed 31.

### Five starts per design at each input size

| Group | Runs | Rebuild input | Match word | Both |
| --- | ---: | ---: | ---: | ---: |
| 32 | 110 | 13.57% | 0.94% | 1.18% |
| 64 | 110 | 15.75% | 1.09% | 2.14% |

### Same settings at all three input sizes, first start only

| Group | Runs | Rebuild input | Match word | Both |
| --- | ---: | ---: | ---: | ---: |
| 32 | 20 | 16.25% | 1.09% | 0.70% |
| 64 | 20 | 16.33% | 1.41% | 3.44% |
| 1024 | 20 | 18.12% | 0.16% | 2.03% |

The full-width comparison has one seed. The deepest full-width SwiGLU model hit a nonfinite gradient norm with both optimizers. We excluded that design at all three widths in this table, leaving 20 matched settings each. We retried both runs with a double-precision norm calculation on overflow and the same stopping rule for genuinely nonfinite gradients. Both retries finished. The run CSV marks them in the `initial_norm_overflow` column. Their mean matching errors for reconstruction, ranking and both were 19.53%, 2.34%, 2.34%, respectively.

### Matched training choices at 32 and 64 inputs

| Group | Runs | Rebuild input | Match word | Both |
| --- | ---: | ---: | ---: | ---: |
| GELU | 100 | 10.64% | 0.06% | 0.30% |
| SwiGLU | 100 | 13.14% | 1.69% | 2.39% |
| Adam | 100 | 12.00% | 0.89% | 1.38% |
| AdamW | 100 | 11.78% | 0.86% | 1.31% |

These comparisons use the same five hidden-layer layouts for each activation. The extra width-11 SwiGLU control is excluded here. Equal hidden widths give SwiGLU more parameters. Adam uses zero weight decay and AdamW uses 0.01, so this also changes regularization. Small differences on these clips cannot establish an optimizer winner.

### Sensitivity to the random start across 32 and 64 inputs

| Group | Runs | Rebuild input | Match word | Both |
| --- | ---: | ---: | ---: | ---: |
| 0 | 44 | 15.84% | 1.53% | 2.27% |
| 1 | 44 | 14.03% | 0.75% | 1.42% |
| 2 | 44 | 13.60% | 0.43% | 1.03% |
| 3 | 44 | 13.10% | 1.24% | 2.20% |
| 4 | 44 | 16.73% | 1.14% | 1.38% |

### How well does the original small model do both jobs?

| Goal | Matching error | Normalized reconstruction error | Below target margin |
| --- | ---: | ---: | ---: |
| Reconstruction | 32.19% | 0.219 | 79.1% |
| Ranking | 0.00% | 0.358 | 8.4% |
| Combined | 0.31% | 0.246 | 14.1% |

These five-start averages cover only the 32 → 16 → 4 GELU model with Adam. The diagnostics reran this model locally and checked all 15 matching scores against the run table. Rebuilding error uses equal clip weights and training-set input energy. During ranking alone the decoder stays at its warm-up weights. This measure describes that decoder and cannot determine how much information another decoder could recover. A correct match can still fall short of the 0.10 training margin.

## Does it work on a new speaker?

We separately trained on one voice and compared the other voice against it, then swapped. Each fold fitted one transform across both speeds, so earlier results with separate transforms per speed are a different experiment. Each method has 1,000 related comparisons across the same 40 recordings per pass. The small reconstruction model averages five starts.

| Representation | Fast | Slow | Overall error |
| --- | ---: | ---: | ---: |
| Full 1,024 | 8.8% | 22.8% | 15.8% |
| PCA 32 | 4.2% | 28.6% | 16.4% |
| PCA 4 | 31.8% | 54.4% | 43.1% |
| Learned 4, reconstruction only | 28.8% | 45.6% | 37.2% |

Cross-speaker ranking uses two training voices. A third is needed for a new-speaker test and a fourth would allow independent validation. Only one contrast was tested. Word matching does not establish that the path follows speech movements or improves learning.

## Compute and cleanup

The laptop completed 218 runs and two NRP CPU workers completed 24, for 242 distinct runs and 726 scored branches. Each NRP worker requested one CPU and 2 GiB of memory. A usage sample showed roughly 97% CPU and 342–352 MiB of memory per worker. Worker peak resident memory reached 438 MiB. The two pods shared one physical node and reserved no GPUs. We stopped the indexed Job early after the smaller models, verified the returned records and finished the remaining cases locally. The Job, workers, staging pod and 1 GiB volume were removed. The [training](nrp/pilot.yaml) and [staging](nrp/stage.yaml) manifests document this run.

Only the training scripts and the reduced 32/64-dimensional feature arrays with clip lengths went to the temporary volume. Audio, original 1,024-dimensional frame caches and model weights stayed local. Redistribution rights remain unresolved. No checkpoints were kept.

The [local alignment test](Alignment-timing.json) compared 30 batches of 16 triples and verified losses and gradients. Median time dropped from 20.29 to 0.78 ms. A [separate matched training benchmark](Alignment-training-timing.json) averaged 46.2 to 5.7 seconds for one small run, **8.1× faster**, with identical scores for both seeds. This includes all three branches and scoring on cached features. Both benchmarks ran alongside other work. The per-run CSV records elapsed seconds and the worker's cumulative peak memory in KiB. Neither is an isolated performance comparison across machines.
