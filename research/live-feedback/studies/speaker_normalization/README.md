# Speaker and recording normalization for S/SH feedback: independent research investigation

**Question.** Can Articulate account for speaker-specific and recording-specific acoustic differences without
requiring correct reference pronunciations of /s/ and /ʃ/, while preserving meaningful pronunciation differences?

**Scope and constraints.** This is analysis only, on the existing caches:

- no training of new models
- no GPU, and no use of the KoelLabs recognizer
- no change to the benchmark pipeline, `results/` or `data/`
- nothing uploaded; the only network traffic was citation metadata lookups (Crossref, PubMed)
- every file lives in this directory

## Documents

| File | What it contains |
|---|---|
| [CALIBRATION_ANALYSIS.md](CALIBRATION_ANALYSIS.md) | Phase 1: how the calibration works, the methodology audit (including bugs and inconsistencies), per-speaker statistics, why awb, rms and slt fail, what calibration does and hides, and speaker- and clip-aware uncertainty |
| [LITERATURE_REVIEW.md](LITERATURE_REVIEW.md) | Phase 2: 48 verified references with population tags, and what they imply for target-free normalization |
| [NORMALIZATION_STRATEGIES.md](NORMALIZATION_STRATEGIES.md) | Phase 3: 4 ranked proposals, 6 rejected ones, and an exploratory leave-one-speaker-out comparison of 9 methods |
| [NEXT_EXPERIMENT.md](NEXT_EXPERIMENT.md) | Phase 4: the smallest next experiment (synthetic device and contrast tests, plus simultaneous multi-device self-recordings), with success and failure criteria fixed in advance |
| [CONCEPTS.md](../../CONCEPTS.md) | The shared concept notes for every study |

## Headline findings

1. **The preliminary results reproduce exactly**: pooled segment macro F1 is rule 0.766, rule_cal 0.925, lr 0.749,
   lr_bands 0.818, lr_cal 0.924 (6,823 segments, 2,857 clips).
2. **Calibration improves the decision boundary, not separability.** Within-speaker ranking (segment AUC 0.94–0.999)
   is identical before and after calibration (max |ΔAUC| = 0.0). Population thresholds are misplaced by up to 1.1 times
   a speaker's own S–SH gap.
3. **Speaker differences are larger than the contrast.** Speaker accounts for about 50% of segment-centroid variance,
   S vs SH for about 38%, and coarse phonetic context for about 1.4%.
4. **Calibration from a learner's own productions can conceal their errors** (synthetic stress test). It also erases
   contrast size, which is the quantity the deaf, CI and child literature links to intelligibility and listener
   ratings.
5. **Target-free normalization helps but isn't sufficient.** /f θ/-based channel EQ plus vowel-formant scaling (pooled
   F1 0.86, better than none for 7/7 speakers) is exploratory. Self-referenced label-free methods either conceal errors
   (own-hiss median, 0.90) or fail outright (2-cluster split, 0.64).
6. **Anatomy, articulation, dialect and recording chain can't be separated on ARCTIC.** There's one session per
   speaker. awb shows signs of a different high-frequency chain, and rms drifts within the recording day.

## Methodology in one paragraph

All analyses use `data/cache/acoustic.parquet` and `data/cache/specialist.parquet`, together with the existing fold
records in `../s_vs_sh/results/folds.json`. Where audio was needed (spectra, formants, equalization), I recomputed features from
the ARCTIC WAVs with the pipeline's exact framing. The recomputed centroids match the cache to 0.0 Hz. Segment
decisions follow `fricatives/evaluate.py` exactly: the median over frames whose window centre lies in the labelled
interval. Uncertainty comes from clip-cluster bootstraps within a speaker and from a two-stage (speaker, then clip)
bootstrap for pooled values, plus exact sign tests across the 7 speakers. Every normalization comparison is
leave-one-speaker-out. Parameters for the test speaker come only from that speaker's enrolment clips and only from
non-target material, except for the clearly marked self-referenced methods. "Optimal" thresholds are computed on
evaluation labels and are reported as diagnostic ceilings only. Synthetic stress tests are labelled as such and are
not evidence about any real learner.

## Reproduce

From `research/live-feedback/`, CPU only. The whole run takes about 1–2 minutes and needs the
existing caches and ARCTIC WAVs:

```sh
PY=.venv/bin/python
S=studies/speaker_normalization/scripts
$PY $S/01_verify_and_describe.py        # F1 verification, per-speaker stats, AUC invariance, gate, bootstraps
$PY $S/02_lr_offset_decomposition.py    # why population LR fails (per-feature logit contributions; no refit)
$PY $S/03_recording_and_anatomy_probes.py  # LTAS per sound class, recording quality, LPC formants / apparent VTL
$PY $S/04_context_and_variance.py       # variance decomposition, phonetic-context effects, error by context
$PY $S/05_calibration_stress.py         # enrolment size, noise amplification, SYNTHETIC concealment test
$PY $S/06_normalization_candidates.py   # EXPLORATORY LOSO comparison of 9 normalizations + stress test
$PY $S/08_continuous_trace.py           # within-sound SD, jitter, EMA, frame vs segment errors
$PY $S/09_session_drift.py              # enrolment vs set A vs set B drift
$PY $S/07_figures.py                    # all figures (run last)
# optional, needs network (metadata only):
$PY $S/verify_citations.py
```

Scripts 01 → 07 depend on earlier outputs in `results/` (07 reads everything, and 05 and 06 read
`segments_verified.csv` from 01).

## Outputs

`results/`:

- `f1_verification.json`, `bootstrap_f1.json`
- `per_speaker_centroid_stats.csv`, `segment_auc_by_system.csv`
- `gate_by_label.csv`, `segments_with_no_known_frame.csv`, `segments_verified.csv`, `segments_with_context.csv`
- `lr_contributions.csv`
- `ltas_by_speaker.npz`, `recording_quality.csv`, `formants_by_speaker.csv`, `formants_raw.csv`
- `variance_decomposition.json`, `context_effects.csv`, `rule_cal_errors_by_context.csv`
- `enrolment_size*.csv`, `noise_amplification.csv`, `stress_shifted_s.csv`
- `normalization_*.csv/json`, `continuous_trace.csv`, `session_drift.csv`
- `citation_verification.json`

Not in git, because they hold one row per sound or per draw: `segments_verified.csv`, `segments_with_context.csv`,
`formants_raw.csv`, `enrolment_size_draws.csv`, `ltas_by_speaker.npz`. The scripts write them.

`figures/`:

- fig01: frame spectra and centroid
- fig02: distributions before and after calibration
- fig03: LTAS by speaker
- fig04: separability vs boundary
- fig05: calibration transform and noise
- fig06: stress test
- fig07: enrolment size
- fig08: normalization comparison
- fig09: scale proxies
- fig10: variance decomposition

## Limitations that apply to everything here

- **Seven typical-hearing adult speakers** reading aloud, with labels from forced alignment rather than verification.
- **Nothing here is evidence about deaf or hard-of-hearing speakers, CI users or children.**
- **Classification agreement with dictionary labels isn't pronunciation quality.**
- **16 kHz audio hides /s/ energy above 8 kHz.**
- **The normalization comparison was designed after seeing the data**, so it needs replication.
