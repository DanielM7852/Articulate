# Speech trajectory pilot

The original test needs four speakers saying **ba** and **pa**. The [UCLA CV page](https://www.seas.ucla.edu/spapl/cv.html) links to a ZIP for a [different CVC collection](https://www.seas.ucla.edu/spapl/cvc/). Keep the two experiments separate. The CVC result below is a check of the measurement pipeline on one consonant pair. No app behavior changes.

## Reproduce from this directory

Use Python 3.12. The CPU wheel keeps the install smaller on Linux. The tests use synthetic data and run without downloaded audio or weights.

```sh
uv venv --python 3.12
uv pip install --index-url https://download.pytorch.org/whl/cpu torch==2.8.0
uv pip install -r requirements.txt
.venv/bin/python -m pytest -q
```

Keep audio, manifests, cached features and weights local. The public pages do not clarify redistribution terms. Confirm permissions before sharing data or using it beyond local evaluation. For a local copy of the linked ZIP, run the inventory first. The optional preparation step fetches the pinned WavLM Large files (~1.3 GB) and checks the weight digest. Omit it for later offline runs.

```sh
mkdir -p ../../.data/trajectory
archive=../../.data/trajectory/ucla-cvc.zip
curl -fL https://www.ee.ucla.edu/~spapl/cvc/data.zip -o "$archive"
.venv/bin/python pilot.py cvc "$archive" --inventory-only
OPENBLAS_NUM_THREADS=1 OMP_NUM_THREADS=4 .venv/bin/python pilot.py cvc "$archive" --prepare --dims 2 3 4 5 8 16 32
```

For the intended CV release, keep case-sensitive paths such as `ba/ba.1.peg` on a Linux filesystem. Run `.venv/bin/python pilot.py cv /path/to/CV --inventory-only` and inspect missing cells and issues before removing the last flag. Add `--prepare` if needed. This mode expects headerless signed big-endian 16 kHz PCM16, eight takes per target and four speakers. Only synthetic fixtures have exercised this mode so far.

Outputs live in `../../.data/trajectory/{cv,cvc}/`. Inspect `inventory.json` for cell counts and issues, `manifest.json` for file metadata, `results.csv` for the per-fold table, and `results.json` for selected IDs, provenance and per-fold errors after a successful run. Use a new `--output` directory for different input releases. A failed or inventory-only run does not replace earlier results. Check the manifest SHA-256 in both inventory and results before combining them. The sibling `frames/` stores timestamped frame arrays keyed by extraction settings and clip checksum. Frame centers describe the convolution window. Whole-clip attention uses future audio.

## First exploratory run · 2026-12-18

ZIP SHA-256 `f6b0cb147bf353018c1b3a5c7ddde572da386794d77b281a02b36408e93a3304`. The ZIP contained 759 distinct WAV files under two speaker directories and 36 syllable names. We excluded the nested RAR from the count. All WAVs decoded as mono 16 kHz PCM16. We used the five lowest numbered takes in each speaker × speed × prompt cell for **puk** and **tuk**, giving 40 clips. The directory labels identify the prompt and speed. No human verified the spoken content.

WavLM Large produced 1,024 values per frame at transformer block 9. We checked that hidden state index 9 matched that block's output. At each speed, fit per-feature scaling and principal component analysis (PCA, randomized solver, seed 0) on one speaker and test on the other, then swap. For each test clip, compare all 25 pairs of one matching and one contrasting recording by the reference speaker. Use the sum of Euclidean distances along a minimum-cost dynamic time warping path divided by path length. Tied steps prefer diagonal, then vertical, then horizontal. A closer wrong label counts as one error, an equal distance as half. Each method sees the same 250 comparisons per speaker per speed. The 1,000 comparisons reuse 40 clips and are correlated.

| Values per frame | Fast error | Slow error | Overall error |
| --- | ---: | ---: | ---: |
| 1,024 (full) | 8.6% | 23.4% | 16.0% |
| PCA 2 | 40.0% | 47.6% | 43.8% |
| PCA 3 | 33.4% | 47.8% | 40.6% |
| PCA 4 | 31.2% | 47.4% | 39.3% |
| PCA 5 | 31.2% | 48.4% | 39.8% |
| PCA 8 | 31.8% | 48.2% | 40.0% |
| PCA 16 | 6.6% | 41.4% | 24.0% |
| PCA 32 | 3.4% | 26.6% | 15.0% |

[Per-speaker results](cvc-results.csv) include raw counts. Replaying from cached features reproduced the results. Four PCA values lost 23.3 percentage points overall. The 32-value result was close to full width. Two speakers and a single contrast cannot establish an optimal dimension or validate learner feedback. Next, obtain the correct CV release and compare a learned projection on held-out speakers before changing the cursor.

See the [local timings and NRP resource budget](COMPUTE.md) for the autoencoder training benchmark.

## Autoencoder pilot on held-out takes

[Results and limitations](../Articulate_Progress/Autoencoder-pilot.md) · [Run table](../Articulate_Progress/Autoencoder-runs.csv) · [Speaker control](../Articulate_Progress/Unseen-speaker-control.csv)

Run from this directory with the environment above and a completed CVC extraction. Use a fresh output directory when changing the algorithm. The commands below reproduce the model settings locally. Worker locations and timings will differ. The original mixed run used a separate `nrp/results` folder under `repeat` for remote records. If those are present, supply it as `--completed` when resuming. Keep the output CSV separate from the archived report.

```sh
export OPENBLAS_NUM_THREADS=1 MKL_NUM_THREADS=1 OMP_NUM_THREADS=1
root=../../.data/trajectory/repeat
.venv/bin/python make_split.py
.venv/bin/python benchmark_alignment.py
.venv/bin/python sweep.py --input "$root/pilot.npz" --output "$root/prelim" --completed "$root/nrp/results" --seeds 0 1 2 3 4
.venv/bin/python sweep.py --input "$root/direct.npz" --output "$root/prelim" --seeds 0
.venv/bin/python summarize_sweep.py "$root" "$root/runs.csv"
.venv/bin/python speaker_control.py "$root/voice.csv"
.venv/bin/python baseline_diagnostics.py "$root/diagnostics.csv"
```

For parallel runs, give workers distinct `--index` values from 0 through `--shards` minus one with the same seed list and input. Each file records its configuration, feature checksum, update count, validation results, process peak memory and wall time. A completed file is written atomically. Resuming checks the input hash, settings and number of steps. Keep the same software and feature ordering when resuming.

The supervised sweep fits standardization, PCA and scaling on 24 training clips only. Each of eight speaker × speed × word cells supplies three training takes and two validation takes. On each update, the 16 training triples balance the cells. The two references come from the same other speaker at the query speed. The evaluator compares each of 16 validation queries against all four matching and contrasting pairs from the other speaker at that speed. Ties count half. These are 64 correlated comparisons. Validation does not establish transfer to new speakers.

The separate `speaker_control.py` fits preprocessing and the reconstruction model on one speaker, using both speeds, and swaps speakers. Each query has 25 reference pairs from the training voice at that speed. The study includes one contrast. All evaluations are exploratory. Model weights are discarded after scoring.

`fast_dtw.py` compiles exact, unconstrained path selection with Numba. It uses float64 distances and the reference diagonal, up, left tie order. PyTorch recomputes the selected distances in batches for gradients. `benchmark_alignment.py` checks loss and gradient agreement over 30 matched batches, then compares two complete three-branch runs per implementation in alternating order. Wall times exclude feature extraction.

## Broader smoke test on 36 CVC syllables

[Accuracy per run](../Articulate_Progress/36-syllables.csv) · [Accuracy by consonant pair](../Articulate_Progress/36-syllable-pairs.csv) · [Progress slides](../Articulate_Progress/Articulate-Progress.pdf)

With the same 759-clip archive and model cache used above, run the following from this directory. Feature extraction, training and evaluation are local. The two earlier pilots keep their original results.

```sh
export OPENBLAS_NUM_THREADS=1 MKL_NUM_THREADS=1 OMP_NUM_THREADS=1
.venv/bin/python many_words.py --workers 3
.venv/bin/python ../Articulate_Progress/report_many.py
```

The four lowest numbered takes in each speaker × speed × prompt group give 576 recordings. The first three per group supply 432 training clips. The fourth supplies 144 validation clips. Fit standardization and PCA to training frames only. Save the split and aggregate scores under ignored `../../.data/trajectory/many/`. Keep the 32 → 16 → 4 GELU model, Adam, 500 warm-up updates and 500 updates per branch. Run seeds 0 through 4. Half of each 16-triple batch samples different prompts freely. The other half samples pairs that differ only in the initial consonant. The positive and negative references come from the same opposite speaker at the query speed.

Both columns below report **accuracy**. For each held-out take, find the nearest recording among 36 held-out examples from the other speaker at the same speed. Separately compare only the matching reference and one alternative with the same vowel and ending. The 27 such pairs give 216 comparisons per run, counting both query directions, both voices and both speeds. Ties share credit. Chance is 2.8% with 36 choices and 50% with two.

| Representation | 36 choices | Two similar syllables |
| --- | ---: | ---: |
| Full 1,024 | 77.8% | 90.7% |
| PCA 32 | 65.3% | 81.0% |
| PCA 4 | 18.8% | 58.3% |
| Reconstruction (4 values) | 24.2% | 63.6% |
| Ranking (4 values) | 86.4% | 96.2% |
| Combined (4 values) | 82.9% | 95.0% |

The learned models average five initializations on the same validation clips. The two ranking-based models use prompt labels during training. The baseline comparisons use no labels for fitting. Four of the five lowest ranking accuracies among the 27 contrasts involved “tal”. Each pair has only eight comparisons per run. This experiment tests new takes of familiar words from the same speakers. It leaves transfer to unfamiliar words and speakers, tracking of articulator movements, and learning outcomes open.

## Speaker holdouts · 18 December 2026

[Summary](../Articulate_Progress/Speaker-accuracy.csv) · [Per speaker, seed and digit](../Articulate_Progress/Speaker-runs.csv) · [Progress slides](../Articulate_Progress/Articulate-Progress.pdf)

We kept the 32 → 16 → 4 GELU model, Adam, 500 reconstruction warm-up steps, 500 steps per branch and seeds 0 through 4. Every fold starts fresh. WavLM is frozen and processes each clip independently. For each fold we fit standardization, PCA and input scaling on training audio only. Matching uses the nearest reference path by DTW. Ties share credit. This is an exploratory speaker test. The words are familiar, we used the same small model throughout, and pretraining exposure of the frozen speech model is unknown.

### Original UCLA words

We kept the 144 evaluation takes from the 36-syllable experiment. In each of two folds, train with just one speaker's 216 training clips. Same-word positives use distinct takes by this speaker at the same speed. Half of the 16 examples per step contrast just the first consonant. Test only the other speaker's 72 query clips, using a separate fourth take from the training voice for each of 36 choices at the query speed. The previous two-voice training protocol included twice as many recordings and could form matches across voices. This comparison changes all three factors.

The four-value ranking model matched 76.0% of held-out queries, compared with 77.8% using the full features and 68.2% for combined training. Accuracy on the 27 two-choice consonant contrasts averaged 93.1%, 90.3% and 90.1%, respectively. These recordings were used in earlier explorations, so this is a check of transfer within the collection.

### Six speakers reading digits

We added the [Free Spoken Digit Dataset v1.0.10](https://github.com/Jakobovski/free-spoken-digit-dataset/tree/v1.0.10) by Jakobovski and contributors ([CC BY-SA 4.0](https://creativecommons.org/licenses/by-sa/4.0/)). We verified all 3,000 filenames. We used 660 recordings, resampling mono audio from 8 to 16 kHz for local feature extraction. No recordings are included in the report. This speaker rotation uses a subset of the release with a different split from its standard benchmark.

- Rotate all six speakers. In each fold the other five provide five training takes per digit (indices 5–9), giving 250 clips. Ranking draws a query from one training voice and matching and contrasting examples from a different training voice.
- Reserve take 10 as a reference per digit per training voice. Use numbers 0–4 as queries for all speakers. Compare against each eligible reference voice separately. Never use the query speaker as their own reference. The model chooses from ten digits for each comparison. Chance accuracy is 10%.
- Per fold, 50 held-out queries each use five reference voices and 250 familiar queries each use four. The 300 unique query recordings recur across folds and seeds. Average over queries, reference speakers, folds and starts. Speaker indices in the CSV follow the sorted speaker IDs, starting at one.
- Ranking achieved 84.0% on familiar voices and 75.4% on unseen voices. New-speaker accuracy varied from 64.1% to 83.2% across folds after averaging the five starts. The full features scored 66.8% and the combined model scored 73.8% on held-out voices. Only six people contributed, and matching digits is a different task from detecting mispronunciations.

### Reproduce the speaker checks

Start from the earlier local 36-syllable run, including its split and pinned model. The following commands use the same Python environment and single-thread settings documented above. The first feature extraction can use more CPU threads. The archive hash is checked before decoding. Results and clip IDs remain under ignored local storage. The CSV export checks speaker and take separation again.

```sh
root=../../.data/trajectory
curl -fL https://codeload.github.com/Jakobovski/free-spoken-digit-dataset/zip/refs/tags/v1.0.10 -o "$root/fsdd-1.0.10.zip"
OMP_NUM_THREADS=6 MKL_NUM_THREADS=6 .venv/bin/python digit_audio.py
.venv/bin/python speaker_folds.py cvc --workers 2
.venv/bin/python speaker_folds.py digits --workers 3
.venv/bin/python ../Articulate_Progress/report_speakers.py
```

## Input and output width comparison

[Experiment and paired comparisons](../Articulate_Progress/Width-comparison.md) · [Summary](../Articulate_Progress/Width-summary.csv) · [Per speaker](../Articulate_Progress/Width-speakers.csv) · [All runs](../Articulate_Progress/Width-runs.csv)

Use the completed digit speaker folds above. The 32 and 64 inputs use train-only PCA, with one global scale per training projection. The 1,024 input uses all standardized layer 9 values. Each encoder uses one 16-unit GELU hidden layer and 4, 8 or 16 output coordinates per frame. Train the mirrored autoencoder for 500 updates, reset Adam and train the encoder alone for 500 ranking updates. For each seed, use the same sequence of 16-triple batches across all nine designs. The 16-unit hidden layer remains a compression step even at full input width. The number of weights and the dimensionality of the reconstruction target change with the input.

Run from this directory. The shared CPU configuration uses one thread per worker. Lower the worker count to reduce memory pressure.

```sh
export OPENBLAS_NUM_THREADS=1 MKL_NUM_THREADS=1 OMP_NUM_THREADS=1
.venv/bin/python width_sweep.py --workers 6
.venv/bin/python width_report.py ../../.data/trajectory/widths ../Articulate_Progress
.venv/bin/python ../Articulate_Progress/report_widths.py
```

The sweep checks ordered clip IDs against the original speaker folds and compares the 32 → 4 results to the earlier run. It saves an atomic JSON result per combination in ignored local storage, with a fingerprint of the configuration, ordered recordings and frame arrays. Re-running the same protocol skips completed files. Use fresh output storage for algorithm or preprocessing changes. The CSV exporter requires all 270 distinct runs. The report verifies the original per-digit results before calculating differences within each speaker. Keep the earlier Speaker-runs.csv beside the new exports.

## UCLA width sweep on held-out speakers

[Study report](../Articulate_Progress/CVC-width-comparison.md) · [Summary](../Articulate_Progress/CVC-width-summary.csv) · [Per-run results](../Articulate_Progress/CVC-width-runs.csv) · [Accuracy by consonant pair](../Articulate_Progress/CVC-width-pairs.csv)

Use the existing 36-syllable extraction, speaker holdouts and width settings. The updated driver defaults to the digit study. Select `cvc` for the two UCLA folds. The three output widths are distributed across processes for each speaker. The run files under `../../.data/trajectory/cvc-widths` are separate from the earlier digit results.

```sh
export OPENBLAS_NUM_THREADS=1 MKL_NUM_THREADS=1 OMP_NUM_THREADS=1
.venv/bin/python width_sweep.py --corpus cvc --workers 6
.venv/bin/python cvc_width_report.py ../../.data/trajectory/cvc-widths ../Articulate_Progress
.venv/bin/python ../Articulate_Progress/report_cvc_widths.py
```

Each model trains on the same 216 clips from one voice. The 72 evaluation takes by the training voice form the reference set. The 72 held-out takes by the second voice are queries. The scorer matches speed, swaps roles across folds and gives ties fractional credit. There are 144 queries in the 36-way test and 216 comparisons over 27 consonant pairs per seed. Five seeds repeat these same trials. Requiring ten matches to previously recorded 32 → 4 scores guards against unintentional changes to the split, scoring rule or training protocol.

For a possible follow-up, see the [Speech Commands filename inventory](../Articulate_Progress/Speech-commands-coverage.md). No Speech Commands audio was used in the UCLA experiment.

## Hold smoothness on familiar prompts

[Plan](../Articulate_Progress/Trajectory-smoothness-8h.md) · [Report](../Articulate_Progress/Smoothness.md) · [Local replay](../Articulate_Progress/Smoothness.html)

Use the environment above, FFmpeg and the existing FSDD, CVC and Speak assets. This study uses the labeled takes from all eight speaker folds. It has its own ignored directory at `../../.data/trajectory/smoothness/`. Keep the audio, checkpoints and embedded replay local.

```sh
source .venv/bin/activate
export OMP_NUM_THREADS=1 OPENBLAS_NUM_THREADS=1 MKL_NUM_THREADS=1 HF_HUB_OFFLINE=1
python smooth_setup.py
OMP_NUM_THREADS=5 MKL_NUM_THREADS=5 python smooth_data.py
python smooth_run.py pilot
python smooth_run.py core
python smooth_run.py extra
python smooth_run.py score
python smooth_results.py
python smooth_plot.py
python smooth_run.py verify
python smooth_check.py
```

The first two commands after environment setup prepare a new study. Skip them when resuming a completed extraction. The training commands reuse completed, checksum-verified checkpoints. The pilot only uses the first digit fold's training inputs. Each subsequent stage defaults to four processes and waits for the eight folds of each seed before starting the next. Use `--seeds 47` to repeat a stage for seed 47 only. The full report requires all seeds and the optional branches. The scoring and verification commands use clean inputs and the saved training projection. The verification command checks exact agreement with saved paths and scores. The separate table check compares matching with the earlier evaluators and recomputes display jitter directly from saved arrays.

The masked latent branch predicts the teacher's eight coordinates. Its display projection is fixed at the shared warm-up, so a rotation or contraction of the representation can reduce movement on screen. The report checks range, retained variance and brief movements alongside jitter. See the report for the calibration fallback and the two speakers with insufficient hold coverage.

## Adaptive motion, alignment and learner ratings

[Main report](../Articulate_Progress/Adaptive.md) · [Protocol](../Articulate_Progress/Adaptive-protocol.md) · [Extensions](../Articulate_Progress/Adaptive-extensions.md) · [Local replay](../Articulate_Progress/Adaptive.html)

Run in this directory after the smoothness study. Preserve all of its configurations, feature pairs and A/warm checkpoints. Keep the new ignored `../../.data/trajectory/adaptive` directory local. The learner check uses the [OpenSLR 101](https://www.openslr.org/101/) archive `speechocean762.tar.gz` in that directory, SHA-256 `876c34b828c2ebcc35ba2ff1ba5947d50e6b0162fc4a4af91db0942422b3bdd5` for our copy. Do not publish audio or per-learner results. The learner script reads selected members directly from the compressed archive.

```sh
source .venv/bin/activate
export OMP_NUM_THREADS=1 MKL_NUM_THREADS=1 OPENBLAS_NUM_THREADS=1 HF_HUB_OFFLINE=1
OMP_NUM_THREADS=5 MKL_NUM_THREADS=5 python adaptive_data.py
python adaptive_run.py
python adaptive_eval.py
python adaptive_eval.py --verify
python adaptive_align.py
python adaptive_align.py --extensions
python adaptive_stream.py --threads 4 --gate
python adaptive_stream.py --threads 1 --gate
OMP_NUM_THREADS=6 MKL_NUM_THREADS=6 python adaptive_learners.py
python adaptive_expert.py
python adaptive_summary.py
python adaptive_replay.py
python -B -m pytest -q -p no:cacheprovider
ruff check --no-cache *.py
```

Skip adaptive_data.py when the extension already exists. The runner resumes using saved configuration and checkpoint digests. Its first pass retrains the ranking control to require exact agreement with the original A. The evaluator verifies outputs separately. The filter written as Fixed12 uses 12.5%. G50 inherits the whole-clip activity mask. Past50 uses a running activity threshold. Both still operate on whole-clip features except in the prefix experiment. The timing commands use separate directories for each thread count. The filtered errors are calculated after each replay and their cost is outside the CPU queue. Timings will vary with machine load. Treat only the corrected, single-flush replays as current.

## Category-specific phone grading

[Protocol](../Articulate_Progress/Category-protocol.md) · [Report](../Articulate_Progress/Category.md)

Run after the adult SpeechOcean study above. Requires its pinned archive, learners.npz and local WavLM weights. The frame extractor can resume missing batches. Use a fresh ignored categories directory if changing feature inputs. Per-recording features, labels and predictions stay in the ignored ../../.data/trajectory/categories directory. Only the two aggregate tables belong in the progress folder.

```sh
source .venv/bin/activate
export OMP_NUM_THREADS=4 MKL_NUM_THREADS=4 OPENBLAS_NUM_THREADS=1 HF_HUB_OFFLINE=1
OMP_NUM_THREADS=6 MKL_NUM_THREADS=6 python -B category_frames.py
python -B category_study.py
python -B category_report.py
python -B -m pytest -q -p no:cacheprovider
ruff check --no-cache *.py
```

The study uses expected-phone forced alignment and scores every annotated token. The greedy phone edit rate measures agreement with the expected transcript. It cannot validate timings, label a specific substitution or tell whether a phone was missing.

For the follow-up with equal CTC update counts, keep the original aligned.npz and alignment.json. Run `OMP_NUM_THREADS=1 MKL_NUM_THREADS=1 python -B category_study.py --matched`, then `python -B category_report.py` to regenerate both pairs of tables. Each out-of-fold aligner gets 680 steps. The follow-up reuses the original test windows and confidence exactly.

## Grading data and sentence supervision

[Protocol](../Articulate_Progress/Scaling-protocol.md) · [Results](../Articulate_Progress/Scaling.md)

Use the completed equal-update category study and the same archive. The extraction script selects 804 additional training clips, caches frozen features and reads only the expected phone sequences from the scores file. The official evaluation voices stay out of every fitting partition. Individual data remain under the ignored .data/trajectory/sentences folder. Run from research/trajectory.

```sh
source .venv/bin/activate
export OMP_NUM_THREADS=1 MKL_NUM_THREADS=1 OPENBLAS_NUM_THREADS=1 HF_HUB_OFFLINE=1
out=../../.data/trajectory/sentences
OMP_NUM_THREADS=6 MKL_NUM_THREADS=6 python -B sentence_frames.py
python -B scale_grades.py --input ../../.data/trajectory/categories/matched/aligned.npz --output "$out/fixed.csv"
for mode in both short long original expanded; do
    python -B sentence_align.py "$mode"
done
python -B scale_grades.py --input "$out/both/aligned.npz" --output "$out/both/grades.csv"
for mode in short long; do
    python -B scale_grades.py --input "$out/$mode/aligned.npz" --output "$out/$mode/grades.csv" --full-only
done
python -B sentence_report.py
python -B -m pytest -q -p no:cacheprovider
ruff check --no-cache *.py
```

The extraction step resumes existing batches by recording ID. Use a separate clean output location if changing the corpus or encoder. The original and expanded recognizers are evaluated only for transcript agreement. Grading comparisons use disjoint recordings for recognizer training and grading.

For the label-mix diagnostic, run `OMP_NUM_THREADS=1 MKL_NUM_THREADS=1 python -B sentence_balance.py` after the both run. It writes the aggregate Scaling-balance.csv.

## Transfer from transcribed read speech

[Protocol](../Articulate_Progress/Transfer-protocol.md) · [Findings](../Articulate_Progress/Transfer.md)

Use the completed sentence study with the same Python environment. Store the [LibriSpeech dev-clean archive](https://www.openslr.org/12/) as ../../.data/trajectory/transfer/dev-clean.tar.gz. This project uses that split for training only. The script checks the archive against the [published checksum](https://www.openslr.org/resources/12/md5sum.txt) and pins the English PocketSphinx pronunciation file at /usr/share/pocketsphinx/model/en-us/cmudict-en-us.dict. Keep raw data and individual predictions local. The feature cache resumes complete batches. Use a fresh transfer cache if modifying the encoder or source data.

```sh
source .venv/bin/activate
export HF_HUB_OFFLINE=1 OPENBLAS_NUM_THREADS=1 OMP_NUM_THREADS=1 MKL_NUM_THREADS=1
OMP_NUM_THREADS=6 MKL_NUM_THREADS=6 python -B transfer_frames.py
for mode in learner mixed; do
    python -B transfer_align.py "$mode"
    python -B transfer_grade.py "$mode"
done
python -B transfer_grade.py bridge
python -B transfer_report.py
python -B -m pytest -q -p no:cacheprovider
ruff check --no-cache *.py
```

The recognizer and contrastive training use transcripts only. The ridge calibrator uses phone ratings from training clips. The paired report checks held-out speaker ordering and token counts across both experiments. Never use this run for a LibriSpeech dev-clean benchmark.
