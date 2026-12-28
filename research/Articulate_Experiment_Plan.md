# Articulate speech trajectory plan

**First decision** — Can a shared four-dimensional path preserve consonant differences across speakers well enough to justify testing a new cursor? Start with a reproducible UCLA benchmark. Keep the current lessons and scoring unchanged while we answer that question.

Based on [the dataset brief](Articulate_Datasets.md) and Articulate `2252b08`. The [two-speaker pilot](trajectory/README.md) verified extraction and PCA on “puk” and “tuk”. The original four-speaker test remains open. The [progress deck](Articulate_Progress/Articulate-Progress.pdf) and [autoencoder pilot](Articulate_Progress/Autoencoder-pilot.md) cover the follow-up on 40 CVC recordings. Ranking improved matching on new takes from familiar voices. The separate reconstruction-only speaker test supports keeping 32 inputs. The [speaker holdouts](trajectory/README.md#reproduce-the-speaker-checks) now cover the 36 syllables and six speakers reading digits. The next test needs more voices saying similar syllables and verified pronunciation differences before choosing a cursor.

## What the app already does

The [word lesson](../web/src/screens/WordLesson.tsx) already separates a live cursor from an after-attempt [phone judge](../web/src/live/phoneJudge.ts) for **track, sheep, rent and brain**. The [phone service](../services/phones/README.md) sends probabilities. [GhostBoard](../web/src/components/GhostBoard.tsx) uses a [target-aware cursor](../web/src/live/phoneCentroid.ts) and a fixed [phone map](../web/src/game/ghost/phone-map.json).

This creates a useful test case. The map places /p/ at (0.04, 0.03) and /b/ at (0.08, 0.05), about 0.045 units apart. The [off-path threshold](../web/src/game/ghost/phoneMap.ts) is 0.12. Even a confident /p/ at a /b/ target can fall inside the band. That geometry alone says nothing about the separate phone verdict. Measure what the model distinguishes, what the screen shows, and what the learner can act on separately.

## 1. Build the smallest reproducible test

Create a standalone Python experiment under `research/trajectory/` on a feature branch. Keep audio, model weights and per-recording caches in ignored local storage such as `.data/trajectory/`. Version the code, fixed experiment settings, synthetic tests and permitted aggregate results.

1. **Inventory UCLA.** Verify access and permitted uses. Resolve the brief's 1,728 versus 1,472 discrepancy by counting actual files. Use one row per recording with ID, speaker, consonant, vowel, repetition, relative path, checksum, duration and label source. Flag duplicate audio, missing combinations, invalid filenames and corrupt files. Decode headerless signed big-endian 16-bit audio at 16 kHz per the brief. Check sample values with a known byte fixture and listen to a small sample before processing the corpus.
2. **Extract a frozen baseline.** Reuse the [WavLM Large pin](../services/articulation/articulate_models/models.lock.json) and [asset verification](../services/articulation/articulate_models/assets.py). Add a direct hidden-state extractor. Verify which output corresponds to transformer block 9. Save frame timestamps, measured width, sample rate, model revision, preprocessing, padding, context and audio hash. Store one sequence per clip. Keep short releases intact. Mark whole-clip context explicitly.
3. **Run one contrast end to end.** For /ba/ versus /pa/ if available, pick A and B from one speaker and X from a different, held-out speaker. Match vowel context, test both X labels, count ties as half an error and divide total errors by valid trials. Use the same path-length-normalized dynamic time warping (DTW) settings across representations. Cache pairwise distances. Verify known wins, losses, ties, paths of different lengths and speaker exclusion with synthetic tests. The [backend pitch comparator](../backend/app/audio/compare.py) has a different objective.

**First deliverable** — One command regenerates the inventory report, four held-out speaker splits, trial counts and per-speaker ABX error for full layer 9 and a 4D PCA projection. Include two same-syllable repetitions and a contrasting example on a shared timeline. A clean checkout can test the evaluator without private audio or a GPU.

In parallel, prepare access requests for L2-ARCTIC, UW/NU and Memphis, and document conditions on training, derivative features and redistribution. A pending request need not block the UCLA pilot.

## 2. Decide how many dimensions to keep

### First autoencoder experiment

**Decision for v1** — Train a shared 32 → 4 → 32 autoencoder. The main objective is to match the same pronunciation across voices while distinguishing a changed consonant. Reconstruction is a secondary objective. The 32D input is a starting point supported by one small pilot. Retain the full 1,024D features for comparison.

**Representation.** Freeze WavLM layer 9. Within each training split, fit frame standardization and 32-component PCA once across all training prompts and speeds. Apply that transform to every voice in the split. Use the same nonlinear frame encoder for all recordings. Its four outputs form the path. The decoder predicts the original 32 PCA scores at each frame. It receives no speaker, text, target or skip connection. Use the path before any display smoothing or snapping. The four coordinates have no predefined anatomical meaning.

**Loss 1 — pronunciation ranking.** Let X be “ba” from one speaker. A is “ba” and B is “pa” from a second speaker. Both references share a voice, vowel, ending and speed condition. Match X to the same context and speed. Reverse the consonants and speaker roles equally often. Balance contrasts and speakers. For learners, use verified productions or annotations. Exclude ambiguous examples where only the intended prompt is known. The UCLA filename labels are provisional for the engineering pilot.

Compute D on the 4D paths using the [same DTW rule as evaluation](trajectory/abx.py). Minimize accumulated Euclidean cost, then divide by path length. In training, find the path using detached costs, then recompute the mean of its selected distances with gradients. The current NumPy evaluator returns floats and is evaluation-only. Do not average a syllable into a single vector.

    d+ = D(X, A)            d− = D(X, B)
    L_rank = mean over triplets of max(0, 0.10 + (d+ − d−) / (d+ + d− + 1e−8))

The difference divided by the sum makes uniform rescaling of the path largely irrelevant. For nonzero distances the margin asks the matching distance to be roughly 82% or less of the contrasting distance. This training margin is independent of the percentage-point evaluation thresholds.

**Loss 2 — reconstruction.** Divide the mean squared error of the decoded 32D scores by a fixed training-set mean square of the input scores. For both quantities, average first over 32 coordinates and valid frames within each clip, then equally across clips. Exclude padding. Use a denominator floor of 1e−8. Predict the pre-encoder PCA scores, with no gradient through the target.

    L_total = L_rank + 0.10 × L_reconstruction

The margin and coefficient are fixed starting choices for the first run. The coefficient does not imply that reconstruction contributes exactly 10% of the gradients. Log both terms and the fraction of triplets violating the margin. Check for collapsed coordinates or saturated display channels. Use reconstruction-only training for initialization and branch the comparison models from the same checkpoint. Give the reconstruction-only control the same total number of updates.

**What to run and when**

1. With the current two speakers, run the reconstruction-only model on one speaker and evaluate on the other, then swap. Within-speaker triplets using different takes are useful for testing code only. Training on both speakers would leave no new speaker for testing.
2. With at least three speakers, reserve one for testing and train on cross-speaker triplets from the rest. With four, use two for training and one for validation inside each outer fold, then refit on all three training speakers for the selected duration. Refit preprocessing at every split. Keep all takes and speeds from each speaker together.
3. Compare full WavLM, 32D PCA, 4D PCA, reconstruction alone, ranking alone after warm-up and the combined loss. Use the same clips, folds, seeds and trial lists. Recompute the PCA baselines with the shared transform. The first exploratory CSV fitted separate transforms by speed.
4. Select by held-out validation ABX error, with final reporting on untouched test speakers. Apply the engineering tolerances below. Inspect per-contrast and per-speed results, jitter on sustained sounds and preservation of short releases. If reconstruction hurts matching, prefer the ranking-only variant. If 32D itself fails, test 64D and full inputs before blaming the 4D bottleneck.

**Deferred terms.** Cross-speaker pairs already train the desired comparison. A speaker classifier is unnecessary for the first test. Penalizing every rapid movement could erase a valid consonant release. Measure jitter first and restrict any future smoothing penalty to verified stable intervals. A separate listener study must establish whether a learner can use the four display channels.

### Evaluation and follow-up

Before opening held-out results, freeze the feature normalization, DTW frame cost and step rules, contrast list, aggregation and tolerances. A proposed engineering gate is **at most 2 percentage points more ABX error overall and 5 points per priority contrast** relative to full layer 9. These are pilot thresholds, subject to agreement before evaluation. Check that full layer 9 itself separates the contrast reliably from 50% chance. Treat weak or unstable baselines as inconclusive.

- Rotate through all four held-out speakers. Fit normalization, PCA and learned models only on the other speakers. Keep model selection inside the training split. Record random seeds and use identical trials across methods.
- Compare full layer 9 with PCA, a reconstruction autoencoder and a contrastive encoder at 2, 3, 4, 5, 8, 16 and 32 dimensions. Start with PCA. For contrastive learning, pair the same syllable across speakers and use same-vowel consonant contrasts as hard negatives.
- Report /p–b/, /t–d/, /k–g/, /s–ʃ/, /s–θ/ and /f–v/ wherever covered. Show counts, unavailable cells, within-syllable spread and between-syllable distances. Average across speakers and contrasts with equal weight. Plot error against dimension and show each speaker individually. Four speakers support a pilot, even with many repeated trials.

| Observation | Next decision |
| --- | --- |
| Full layer 9 struggles | Audit decoding, onset preservation and alignment. Compare layers and context windows before compression. |
| 4D preserves priority contrasts | Freeze the simplest successful encoder. Test the display mapping and streaming behavior. |
| Only a wider model passes | Keep the smallest reliable scoring representation. Test a separate learned 4D projection and quantify which errors disappear on screen. |
| Results vary sharply by speaker | Gather broader evidence before choosing a dimension. Consider TIMIT if access and labels suit the missing contrasts. |

## 3. Check where the path diverges

Use the manually annotated L2-ARCTIC subset, starting with shared sentences. Split by speaker before training, tuning thresholds or selecting references. Join audio to intervals by speaker and utterance ID. Keep intended and produced phones separate. Use acceptable matches and annotated substitutions in comparable contexts. Test substitutions, deletions and additions separately, including a synthetic missing-consonant case that the aligner must penalize.

For UW/NU, select shared, acceptable readings after checking flagged errors and short-phone boundaries. Choose the reading with the lowest mean aligned distance to the others. Estimate a local tolerance band from the remaining reference variation, always excluding the learner. If access is delayed, prototype the overlay with manually checked acceptable L2 readings and label it provisional.

**Deliverable** — Overlay two acceptable readings and one substitution with annotation boundaries and the distance trace. Report event precision, recall, timing error and false alarms on correct phones by speaker and error type. Compare against the existing phone scorer where targets are supported. Keep target-based cursor snapping out of the raw measurement.

## 4. Test live feasibility before changing lessons

Run a small streaming replay as soon as the first offline baseline works. The [current articulation collector](../services/articulation/README.md) uses future audio. Feed the candidate only samples available at each instant and account for any lookahead. Measure median and p95 capture-to-render latency, first usable frame, jitter, dropouts, skipped phones and divergence from offline trajectories. Repeat the contrast test under streaming conditions. Measure the current cursor on the same recordings where supported.

Prototype a replay-only view first, then a feature-flagged [GhostBoard](../web/src/components/GhostBoard.tsx) mode with fallback to the existing cursor. Give reference and learner the same transform for position, size and colour. Use a separate timestamped display format with explicit units. The current [GhostPoint](../web/src/game/ghost/types.ts) stores F1/F2, and learned axes have no established anatomical meaning. Test visibility after smoothing, clipping and scaling, including a colour-independent cue. Keep existing verdicts until validation supports changing them.

## 5. Establish whether feedback helps

- With timing alignments, use Speechocean762 to test incorrect versus acceptable phones. Report false alarms separately for strongly accented and other correct phones. Use the Speech Accent Archive to examine valid variants.
- Reserve Memphis for independent evaluation of tracking failures and agreement with passage-level intelligibility. Avoid inferring individual phone errors from passage ratings.
- In a consent-based pilot with deaf and hard-of-hearing learners, counterbalance practice with and without the cursor. Have blinded listeners rate recordings, including repetitions without feedback and unfamiliar words with the same contrast. Make retained improvement and transfer the learning outcomes. Track cursor accuracy and latency separately.

Defer large-scale LibriSpeech training until the smaller experiments identify a data limitation. The first milestone ends with evidence for or against a 4D path, before any production rollout.
