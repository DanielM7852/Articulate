# Three research pilots · 28 December 2026

[Prespecified comparisons](Parallel-protocol.md) · [Previous results](Articulate-Progress.md)

All runs used the laptop CPU. No NRP pods were submitted or data uploaded. The configured namespace denied listing resource quotas and limit ranges. The results use familiar evaluation speakers and support engineering decisions only. We did not measure human learning.

## 1. Keep ridge as the detector baseline

We used 11,316 rated training sounds from 67 adults and 10,401 evaluation sounds from 61 other adults in SpeechOcean762. We held out speakers within five training folds for threshold selection. The fixed upstream mixed recognizer had seen other transcribed clips from some training speakers. Each method used expected sound, recognition confidence and raw template similarities. Grade zero is the primary outcome. An intermediate grade can reflect accent.

At the 5% training target, the evaluation results were as follows.

| Method | Zero recall | Perfect false alarm | Zeros among flags | Recall difference vs ridge, 95% interval (points) |
|---|---:|---:|---:|---:|
| ridge | 70.8% | 5.25% | 18.7% | +0.0 to +0.0 |
| weighted ridge | 70.1% | 4.85% | 20.1% | -3.5 to +2.1 |
| balanced | 66.2% | 4.92% | 19.4% | -8.1 to -0.9 |
| focal | 66.6% | 4.89% | 19.5% | -7.9 to -0.4 |
| ordinal | 70.1% | 5.01% | 19.3% | -3.7 to +1.4 |
| ranking | 65.3% | 4.11% | 20.8% | -10.3 to -1.0 |
| acceptable | 3.6% | 5.65% | 1.8% | -71.5 to -62.8 |
| two stage | 70.5% | 4.92% | 20.1% | -3.0 to +2.3 |
| transfer raw | 72.4% | 5.17% | 19.0% | -1.9 to +5.0 |

At the 5% training target, standardized ridge caught 218 of 308 zero-rated sounds. It also flagged 433 of 8,246 perfect sounds. Only 218 of 1,167 total flags corresponded to zeros. Two-stage detection caught 217 and flagged 406 perfect sounds. Its paired recall difference interval spans −3.0 to +2.3 percentage points. No prespecified alternative passed the advancement rule. A stricter 1% target cut ridge recall to 38.6%. At 10% it reached 80.2%.

The primary ridge scales all columns. The historical raw-template control, added during review, uses the original selective scaling. Neither is the learned shared projection. The paired 95% intervals resample evaluation speakers 2,000 times at fixed thresholds. They exclude fitting uncertainty. The [aggregate results](Error-pilot.json) include grade ≤1, family counts, intermediate flags and a supplementary probability check using logistic calibration fitted on out-of-fold training scores. Forced alignment can conceal omissions. An independent event-level evaluation is the next check before using any rule for feedback.

## 2. Masking did not consistently increase position sensitivity

We moved the same 160 ms high-energy speech excerpt from 200 to 400 ms within an 800 ms canvas. The sample was one FSDD v1.0.10 zero per speaker, six speakers, seed 11. Four interior frames per excerpt were compared. The probe trained on the other five voices in the same coordinate system.

| Representation | Shift RMS | Changed background RMS | Position probe R² |
|---|---:|---:|---:|
| WavLM layer 9 | 0.286 | 1.130 | 0.979 |
| Ranking | 0.143 | 0.494 | 0.351 |
| Ranking + masking | 0.135 | 0.374 | 0.208 |
| Ranking display | 0.282 | 0.749 | 0.332 |
| Masked display | 0.266 | 0.719 | 0.108 |

RMS is in training standard deviations per coordinate. Masking raised shift sensitivity for three voices and lowered it for three, in both comparisons. WavLM carries a strong position cue in this setup. Silence boundaries, elapsed time and relative position are confounded. The background control uses noise. The excerpts are not verified sustained vowels. [Motion and probe results](Position-pilot.json) do not establish why a live cursor drifts. Repeat with multiple durations and annotated holds before changing the loss.

## 3. Test a stateful encoder before deploying a live cursor

The UCLA task matched the fourth take to the other voice at the same speed using Euclidean dynamic time warping. Each query had 36 choices across 144 clips. The onset test restricted candidates to matching rimes for 108 eligible queries. It measures multiclass consonant choice, not boundary localization. We used native feature sequences without training a display projection.

| Encoder | 36-way identification | Same-rime onset | Four-way correct out of 8 |
|---|---:|---:|---:|
| Offline WavLM | 81.9% | 87.0% | 6 |
| Recomputed WavLM prefix | — | — | 8 |
| Isolated 20 ms + 5 ms zeros | 70.1% | 83.3% | 8 |
| Isolated 25 ms, 20 ms stride | 74.3% | 87.0% | 7 |
| WakeHuBERT Tiny | 63.2% | 74.1% | 6 |
| EnCodec 24 kHz | 32.6% | 68.5% | 4 |

The [four-way test](WavLM-four.json) used only fast kal, tal, puk and tuk. The [larger comparison](WavLM-pilot.json) shows why eight perfect answers cannot establish generalization. The isolated 25 ms arm matched the aggregate offline onset accuracy. It lost 11 of 144 correct syllable identifications on net.

WavLM batch-one timing used four CPU threads on the eight fast clips. Across two runs, processing one second took 3.01–3.89 seconds for a growing prefix, 2.56–2.98 seconds for isolated 20 ms and 2.64–3.11 seconds for isolated 25 ms. Concurrent work varied. Each exceeded the real-time budget. [WakeHuBERT and EnCodec results](Extra-pilot.json) include single-thread cached WakeHuBERT timing across all clips. It used 0.016 seconds per second of audio, with 0.42 ms p95 compute per update. The speed makes it a candidate for a display test despite its lower accuracy.

WakeHuBERT used the floating-point ONNX streaming graph, zero initial states and 320-sample updates with five frames of flushing. Its [model card](https://huggingface.co/TigreGotico/wakehubert-tiny) reports roughly 100 ms of target lag. EnCodec used the continuous encoder before quantization on whole clips resampled to 24 kHz. No streaming latency is claimed for EnCodec. CPU compute excludes microphone, queue, projection, alignment and rendering. All timings are exploratory. Verify matched display quality, jitter, transition preservation and microphone-to-screen latency on-device before adoption. FastConformer, Mimi and Emformer remain untested.

## Reproduction

From research/trajectory with the existing local caches, use the project virtual environment. The extra comparison requires ONNX Runtime 1.23.2 in the Python path. Under .data/trajectory/model, use [EnCodec revision c1dbe2a](https://huggingface.co/facebook/encodec_24khz/tree/c1dbe2ae3f1de713481a3b3e7c47f357092ee040) config.json and model.safetensors in encodec24/ and [WakeHuBERT revision 343b26e](https://huggingface.co/TigreGotico/wakehubert-tiny/tree/343b26ea8881b5a01447a1659555941b25220d22) wakehubert_stream.onnx in wake/.

```sh
export OPENBLAS_NUM_THREADS=1 HF_HUB_OFFLINE=1
export OMP_NUM_THREADS=1 MKL_NUM_THREADS=1
.venv/bin/python -B errors.py
OMP_NUM_THREADS=3 MKL_NUM_THREADS=3 .venv/bin/python -B leakage.py
OMP_NUM_THREADS=4 MKL_NUM_THREADS=4 .venv/bin/python -B streambench.py --threads 4 --full
OMP_NUM_THREADS=4 MKL_NUM_THREADS=4 .venv/bin/python -B streambench.py --threads 4
PYTHONPATH=/tmp/art-onnx .venv/bin/python -B stream_extra.py
```

The temporary ONNX dependency directory can be recreated with `uv pip install --python .venv/bin/python --target /tmp/art-onnx --no-deps onnxruntime==1.23.2 flatbuffers packaging protobuf`.
