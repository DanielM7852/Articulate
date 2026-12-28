# Rerun it

Run everything from `research/live-feedback/`. The work was done on an Apple M4 with 16 GB and Python 3.12. Times are for that
machine and rough. No audio, model weights or per-sound tables are in git.

## What works from a fresh clone

```sh
uv venv .venv --python 3.12
uv pip install --python .venv/bin/python -e ".[dev]"
.venv/bin/python -m pytest -q                       # feature, metric and published-number checks
.venv/bin/python -m pytest -q studies/kp_stops/tests
```

Tests that need the weights or a local cache skip themselves. `tests/test_published_numbers.py` compares the main figures in
[EVIDENCE.md](EVIDENCE.md) with the result files.

## What needs downloads

| Need | How | Size |
|---|---|---|
| CMU ARCTIC audio and labels | Commands below. Free for any use; see each speaker's `COPYING` | About 850 MB |
| Recognizer weights, [KoelLabs/xlsr-english-01](https://huggingface.co/KoelLabs/xlsr-english-01) | Accept the licence on that page (gated, AGPL-3.0), log in to Hugging Face, then install and run `services/phones/scripts/download_model.py` ([service README](../../services/phones/README.md)) | About 1.3 GB |

```sh
mkdir -p data/raw/arctic && cd data/raw/arctic
for s in bdl slt clb rms jmk awb ksp; do
  curl -sSfLO http://festvox.org/cmu_arctic/cmu_arctic/packed/cmu_us_${s}_arctic-0.95-release.tar.bz2
  tar xjf cmu_us_${s}_arctic-0.95-release.tar.bz2 --include="*/wav/*" --include="*/lab/*" --include="*/COPYING"
  rm cmu_us_${s}_arctic-0.95-release.tar.bz2
done
cd ../../..
```

Use the `-0.95-release` archives. The smaller ones have no sound labels. `--include` is for macOS `tar`; with GNU `tar`, use
`--wildcards '*/wav/*' '*/lab/*' '*/COPYING'` instead.

`ARTICULATE_PHONES_SRC` and `PHONES_MODELS_DIR` override where the recognizer code and weights are found. The defaults are
`services/phones/src` and `services/phones/models` in this repository.

## Order

Each step reads files the earlier ones wrote.

| # | Step | Time | Needs |
|---|---|---|---|
| 1 | `./run_all.sh`: S vs SH, and the recognizer's cached live decodes that later steps read | About 1 hour | GPU, weights, ARCTIC |
| 2 | [speaker_normalization](studies/speaker_normalization/README.md#reproduce) | 1–2 min | Step 1 |
| 3 | [phonetic_buckets](studies/phonetic_buckets/README.md#rerun) | About 2 min | Step 1 |
| 4 | [calibration](studies/calibration/APPENDIX.md#rerun) | About 2 min | Steps 1 and 2 |
| 5 | [kp_stops](studies/kp_stops/README.md#rerun) | About 40 min | Steps 1 and 3 |

Rerunning overwrites the tracked files in each `results/` folder. Use `git diff` to compare. Timings will differ, and a different
GPU or library version can change the recognizer's numbers slightly.

## Not checked

**Two S/SH files have no script here:** `uncertainty.json` (the confidence intervals behind S1 and S4) and
`s_context_breakdown.csv` (S7). They came from one-off analyses. The first file records its method: resample the seven speakers
2,000 times. After a rerun of step 1, treat both as stale until someone recomputes them from `segments.csv`.

The full chain was **not** rerun from this folder after the move. Paths were updated and the tests pass, but steps 1 to 5
themselves were last run in their original location. The nasal detector in [october_vowels](studies/october_vowels/README.md)
cannot be rerun from this branch.

To record your own voice for the held-sound and slide tests that ARCTIC cannot provide, see
[docs/RECORDING_GUIDE.md](docs/RECORDING_GUIDE.md). Recordings stay in the ignored `data/` folder.
