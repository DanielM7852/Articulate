# k / p / t stop study

Can a small, causal classifier show the stops k and p (t as control) live, sooner than the pretrained phone
recognizer ("the router") and reliably enough for a visual aimed at deaf speakers? This is a research experiment, not
product code. The data is CMU ARCTIC: seven typical adults reading aloud. Nothing here is about deaf speakers,
children or spontaneous speech.

Terms used below: a **stop** is a sound made by closing the mouth and letting go (p t k b d g). The **release** is the
small burst when it opens. **Causal** means a decision uses only audio that has already arrived. ARCTIC does not label
releases, so every release time here is an estimate from a detector.

Verdicts and evidence are in `REPORT.md`; follow-up work in `NEXT_EXPERIMENTS.md`; new concepts in
`../../CONCEPTS.md` section 21; sources in `LITERATURE_ADDITIONS.md`.

## Rerun

Run from `research/live-feedback/`. CPU only. Keep to 3 workers. The scripts write only inside
`studies/kp_stops/`.

Inputs read from outside this folder: the ARCTIC audio and labels, the router's cached decodes in `data/cache/`, and
`studies/phonetic_buckets/` (shared code and results). The router itself is never rerun.

Run in this order. Times are rough, for the machine the study ran on; those marked * are guesses, not measurements.

| # | Command (prefix each with `.venv/bin/python studies/kp_stops/scripts/`) | Time | Question it answers |
|---|---|---|---|
| 01 | `01_features.py` | 1 min | Which stops are there, in what context, and when does each release? Builds the feature cache. |
| 02 | `02_place_at_release.py` | few min | How much audio after the release do k / p / t need, and does a trained model beat simple cues? |
| 03 | `03_stream_train.py lr`, then `mlp`, then `mlp_eq` (`--workers 3`) | few min* | Trains the live models and saves their probability every 10 ms. |
| 04 | `04_timing.py` | 1 min* | How long does the live classifier take to compute per audio chunk? |
| 05 | `05_stream_eval.py` | 1 min* | Live over whole clips: right marks, false marks, and delay next to the router. |
| 06 | `06_gap_voicing.py` | under 1 min | Can cheap rules show "closure now" and "voice on / off"? |
| 07 | `07_stream_stronger.py prep`, `train a`, `train b`, `train c`, `timing`, `eval` | 15 min | Was the negative live result due to weak training? Added after the first test results had been seen. |
| 08 | `08_gap_voicing_model.py` | 6 min | Does a trained model do gap and voicing better, and does its voicing answer follow the sound or the letter? |
| 09 | `09_prompted.py --workers 3` | 10 min | If the exercise says which word is coming, how well is k / p / t named, and what does abstaining cost? |
| 10 | `10_figures.py` | seconds | Draws the figures from `results/`. Reads no audio and trains nothing, but needs `stops.parquet` from 01. |

Then check the citations (needs the network; sends DOIs only) and run the tests:

```sh
.venv/bin/python studies/kp_stops/scripts/verify_citations.py    # exit code 1 if a DOI fails
.venv/bin/python -m pytest -q studies/kp_stops/tests             # 51 tests, a few seconds
```

`cache/`, the `.parquet` tables and `stream_stops.csv` (one row per stop) are not in git, so a fresh checkout has to start at 01.
Script 10 also reads `stops.parquet`, so run 01 before redrawing the figures.

## Outputs

| Where | What |
|---|---|
| `results/stops.parquet`, `inventory.csv`, `release_check.csv` | the stop table and counts (01) |
| `results/place_*` | accuracy against look-ahead, by split and speaker (02) |
| `results/stream_*`, `timing.json` | live classifier: training, coverage, false marks, delay, router comparison (03-05) |
| `results/gap_*`, `voicing_*` | rule-based closure gap and voicing (06) |
| `results/stronger_*` | stronger training (07) |
| `results/gapmodel_*`, `voicemodel_*` | trained gap and voicing models (08) |
| `results/prompted_*` | prompted case (09) |
| `results/citation_verification.json` | DOI metadata. It shows a paper exists, not that a quoted finding is right. |
| `figures/fig01_look_ahead.png` | accuracy against audio heard after the release |
| `figures/fig02_latency.png` | time from the start of a stop to a mark: classifier and router |
| `figures/fig03_coverage_by_speaker.png` | stops marked and false marks, per speaker |
| `figures/fig04_operating_curve.png` | coverage and accuracy against false marks, computed after the fact |
| `figures/fig05_voicing_made_vs_expected.png` | "voiced" answers against the letter and the measured closure |
| `figures/fig06_SKETCH_stop_display.png` | a sketch of the display the verdicts allow; not data |

## What changes between reruns

Three files hold timings, so they are not byte-identical: `results/timing.json` (04),
`results/stronger_timing.csv` (07, `timing`) and `results/prompted_compute.csv` (09; measured only if the file is
missing).

The delay numbers include that compute time (under 1 ms). So after a new timing run, the latency tables and latency
columns written by 05 and 07, and by 09 if its timing file was deleted, can differ slightly, and `fig02_latency.png`
with them.

The figures are byte-identical when script 10 is run twice on the same `results/` (checked). Byte-identity of a full
rerun of 01-09 was not checked as part of writing this file.
