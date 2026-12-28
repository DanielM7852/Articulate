# Category-specific grading pilot · 24 December 2026

## Question and decisions before scoring

Do phoneme families benefit from their own compressed spaces when grading an expected sound? Use the same 1,024 adult recordings as the [earlier sentence study](Adaptive.md), with the official 67 training and 61 test speakers. Keep stress-stripped expected phones, including low scores. Use the released 0–2 phone scores. These combine judgments of accent and correctness. Do not infer which sound the learner actually produced.

Use frozen WavLM layer 9 frames, fit a CTC recognizer on training transcripts only, align to expected phones and report unconstrained phone edit error separately. Use short windows around the resulting peaks. There are no annotated times. Detecting a missing sound independently, validating a boundary and testing live feedback are outside what this alignment demonstrates.

| Model | Projection | Objective |
|---|---|---|
| A | One shared eight-value space | Predict phone score by squared error |
| B | Same shared space | Score plus category-specific local geometry |
| C | Six eight-value spaces routed by expected phone | Predict phone score by squared error |
| D | Six spaces as in C | Score plus category-specific local geometry |

Use identical training batches, seeds 11, 23 and 47, a common hidden layer and a common readout conditioned on phone identity. A–D refer to this experiment alone. Compare a control routing phones into arbitrary groups of the same inventory sizes. Include a training phone-mean baseline and an acoustic confidence baseline. Compute all projections and select one per token for scoring and backpropagation. Specialists have more stored parameters and see fewer examples per projection.

For B and D, encourage distances between examples of the same expected phone to retain differences in their frozen speech features. Compare the central region for vowels and nasals, rapid changes for stops, local variation for fricatives, movement across the window for approximants and both change and variation for affricates. These are acoustic proxies, without verified releases, spectral targets or articulatory labels. An additional shared three-value student will test whether transferring D's within-phone distances helps a narrow grading space. This is a compression test. A continuously animated cursor requires a separate evaluation.

Primary comparison is D vs A on the equal-weight mean of six category RMSEs in score units. Also report C vs A, B vs A, D vs C, per-category results, overall error, and discrimination of scores ≤1 from perfect 2s. Average metrics across seeds. Bootstrap paired held-out speakers with replacement (2,000 draws) for the main comparisons. Prefer specialization only with a clear improvement over shared grading and arbitrary routing. Treat all subgroup findings as exploratory, especially scarce affricates. No tuning against test results.

## Implementation details fixed during feature extraction

Estimate training phone positions and confidence out of fold by withholding one of three speaker groups. For the official test use all 67 training speakers to fit the aligner. Score each phone from the mean of the three central frames, expected identity and alignment confidence. Pair examples of the same phone randomly within the training split. B and D add 0.1 times the squared error between cosine distances in the bottleneck and the specified acoustic proxy. The arbitrary-group control with the auxiliary retains the correct proxy for each phone and shuffles only the projection assignment. Use the same weight for the three-value distillation comparison. Train 16 epochs with AdamW at 0.002, using batches of 512 pairs, no test selection.

To check whether pooling hides transitions, repeat A–D and the shuffled routing with auxiliary loss using additional inputs for every model. Concatenate the central mean, differences across 40 and 80 ms and five-frame standard deviation. The larger input increases first-layer capacity. Compare models within each input setting. Estimate intervals using the same speakers for both models in each draw. The intervals do not include retraining uncertainty.
