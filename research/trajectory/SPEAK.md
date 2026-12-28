# Speak replay

Open [Speak.html](../Articulate_Progress/Speak.html) in a browser. All audio and trace data are embedded. Choose **Slower reading**, switch from **Time** to **Progress**, then select **Without /p/**. The selected recording, playback time and acoustic cues stay the same when the axis changes. Use **Overlay all four** to see both examples and both references together. The checkpoint labels above the chart belong to reference A.

## Reproduce locally

From this directory, use the [pilot environment](README.md#reproduce-from-this-directory) with FFmpeg on PATH. The initial export used FFmpeg 6.1.1 and four CPU threads. Network access is only needed for missing assets. Add `--prepare` for the first model download if the existing pilot model is absent. Omit `--fetch` once the recordings are cached.

```sh
export OMP_NUM_THREADS=4 MKL_NUM_THREADS=4 OPENBLAS_NUM_THREADS=1
python speak_replay.py --fetch --output ../Articulate_Progress/Speak.html
python -m pytest -q -p no:cacheprovider test_speak_alignment.py test_speak_replay.py
```

For the optional browser regression test, use Node.js and Playwright with Chromium installed. The check uses `playwright-core`, included with the root Playwright development dependency. Set `CHROMIUM_PATH` for a custom browser executable. Run `node check_speak.cjs ../Articulate_Progress/Speak.html` to check the four recordings, cue labels, mode changes, reference band bounds, repeated-position marker selection, playback and mobile width.

Raw files, whole-clip frames and the last export are under ignored `../../.data/trajectory/speak/`. To update just the HTML after editing the template, pass `--render-only` with the same output path. Rerun the full command for changes to the audio or analysis. The default output is inside the cache. Only the three pinned public recordings are used.

## What this example shows

| Clip | Duration | Quiet interval after /s/ | Noisy release cue |
| --- | ---: | ---: | ---: |
| A, US | 540 ms | 60 ms | 420 ms |
| B, UK | 570 ms | 100 ms | 440 ms |
| A slowed with FFmpeg | 752 ms | 90 ms | 580 ms |
| US “seek” | 500 ms | 0 ms | 400 ms |

The two dictionary readings are provisional examples. Neither was independently rated. “Seek” illustrates the contrast with a different word. The slower version reuses A. This is a demonstration on four clips, with no learner data.

For the slowed clip, mean absolute differences from A in height, size and colour fell from 0.147 / 0.308 / 0.297 in Time to 0.049 / 0.043 / 0.047 in Progress. Both views use its first 26 frames for this comparison, where the two clips overlap in elapsed time. The full plot and timer retain the extra 212 ms. Alignment also reduces some differences for “seek”. Its missing closure cue remains visible because the checkpoint is evaluated independently of the path.

## Implementation and limits

- Frozen WavLM Large, hidden state 9, produces 1,024 values at a 20 ms hop. Both references and both examples use growing audio prefixes, emitting four frames per update with up to four more frames of lookahead. The last prefix is flushed at the end. Every build checks final-prefix output against the full model. Peak normalization and cropping are offline. A real stream would also need endpoint detection and a strategy for sustained compute load.
- The measurements panel compares prefix features with whole-clip features and shows per-frame buffering and per-batch CPU times separately. The replay reruns the prefix encoder without simulating a real-time queue. It measures neither microphone-to-display latency nor user responsiveness. A model call can take longer than the 80 ms batch period.
- Three PCA components fitted only on A and B are scaled to their reference extrema and clipped to [0, 1]. The height band shows observed variation. A trained projection and validated acceptance band remain future work.
- Full-width Euclidean distances drive online dynamic time warping. Each update allows 0–3 reference frames of movement and penalizes skipped frames. The offline comparison is endpoint-constrained DTW on the same features. Neither path supplies a calibrated tracking confidence. Do not use these traces to grade speech.
- The cue heuristic uses 10 ms bins, relative level and zero crossings. It looks for /s/-like noise, a 30–160 ms quiet gap and a vowel-like segment. A near-immediate transition with at most 10 ms of quiet triggers the possible omission cue. A separate test looks for at least 20 ms of noise after the vowel. Thresholds were chosen on these clips. Silence, substitutions and other stops can confound this rule. Absence of an audible final release is inconclusive. A trained phone detector needs annotated examples and evaluation on unseen speakers.

## Recording credits

Source hashes and crop boundaries are in `speak_replay.py`. All audio was cropped, high-pass filtered, resampled to mono 16 kHz, level normalized and faded at both ends. A was also processed with `atempo=0.68`.

- [US speak](https://commons.wikimedia.org/wiki/File:En-us-speak.ogg), Dvortygirl, public domain.
- [UK to speak](https://commons.wikimedia.org/wiki/File:En-uk-to_speak.ogg), Judith Franck and Association Shtooka, © 2009 Association Shtooka, [CC BY 3.0 US](https://creativecommons.org/licenses/by/3.0/us/). Only “speak” was retained.
- [US seek](https://commons.wikimedia.org/wiki/File:En-us-seek.ogg), Dvortygirl. The adapted recording remains under [CC BY-SA 3.0](https://creativecommons.org/licenses/by-sa/3.0/).
