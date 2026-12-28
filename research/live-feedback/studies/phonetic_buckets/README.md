# Phonetic buckets study

How the S/SH findings extend to six sound categories, and what each category's part of a
feedback ribbon for deaf learners should show. Research only; no product code.

## Documents

| File | What it holds |
|---|---|
| [REPORT.md](REPORT.md) | Level 1 (one page), Level 2 (six cards and cross-category answers), Level 3 (methods, caveats), established vs not |
| [LITERATURE_REVIEW.md](LITERATURE_REVIEW.md) | 49 references, every DOI verified against Crossref |
| [NEXT_EXPERIMENTS.md](NEXT_EXPERIMENTS.md) | Ten experiments, smallest first, marked by what they need |
| [CONCEPTS.md](../../CONCEPTS.md) section 20 | The concepts this study added |

## Rerun

Run from `research/live-feedback/`, CPU only. Scripts 01–06 take about 2 minutes in total. They
need the existing caches in `data/cache/` and the ARCTIC WAVs and labels in `data/raw/arctic/`. Run them in order,
because each reads the previous one's outputs. The generalist is never run.

```sh
PY=.venv/bin/python; S=studies/phonetic_buckets/scripts
$PY $S/01_inventory.py              # segment table + counts per phone/bucket/speaker, selection bias
$PY $S/02_generalist_by_bucket.py   # router recall, confusions, false activations, display delay per bucket/phone
$PY $S/03_segment_cues.py           # cheap acoustic cues + LPC formants for every segment (8 processes, ~10 s)
$PY $S/04_separability.py           # within vs pooled vs LOSO separability, stop releases, vowel normalization
$PY $S/05_ribbon_load.py            # speaking rate, bucket switches/s, router answer time vs sound end
$PY $S/06_figures.py                # all figures (run last)
# optional, needs network (bibliographic metadata only, no audio):
$PY $S/verify_citations.py          # Crossref check of scripts/dois.txt
```

## Outputs

`results/`:

| File | From | Contents |
|---|---|---|
| `segments.parquet`, `inventory_by_phone.csv`, `inventory_by_bucket.csv` | 01 | labeled segments; counts; selection-bias ratio |
| `generalist_segments.parquet`, `generalist_by_bucket.csv`, `generalist_by_phone.csv` | 02 | per-segment router outcome; summaries |
| `generalist_bucket_confusion_{live,offline}.csv`, `generalist_voicing.csv` | 02 | bucket confusion; voicing-partner errors |
| `generalist_false_activations.parquet`, `generalist_false_activation_symbols.csv`, `generalist_false_activation_landing.csv` | 02 | false activations by symbol and where they land |
| `segment_cues.parquet` | 03 | per-segment cues and formants |
| `contrasts.csv` | 04 | one row per contrast × cue: within / pooled / LOSO / transfer index |
| `stop_release.csv`, `t_variants_by_context.csv` | 04 | burst detection by stop and context; router's t variants |
| `vowel_normalization.csv`, `vowel_normalization_stress.csv`, `vowel_dynamics.csv`, `durations.csv` | 04 | vowel results; durations |
| `ribbon_load.json`, `route_lag_vs_end.csv` | 05 | speaking rate; router answer vs sound end |
| `citation_verification.json` | verify | literature checks |

The `.parquet` tables are one row per sound. They are not in git; the scripts write them.

`figures/`:

| Figure | Shows |
|---|---|
| fig01 | router answer time vs sound duration, per bucket |
| fig02 | within-speaker vs pooled separability for 17 contrasts |
| fig03 | router bucket confusion (live) |
| fig04 | vowel maps and diphthong paths per speaker |
| fig05 | stop release detection by stop and context |
| fig06 | **SKETCH**: the proposed glyphs on a real sentence, with the router's lag |

Each figure carries a two-line "how to read this" note.

## Constraints honoured

- Writes only inside this directory.
- No GPU, no generalist rerun, no model training. The only fitted quantities are 1-D thresholds and class means, fitted
  on the other speakers.
- Nothing tuned on held-out speakers.
- No audio uploaded. The only network traffic was DOI metadata lookups.

