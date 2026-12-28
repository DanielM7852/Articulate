# Which WavLM components move with pitch and level?

Open the [interactive explorer](../Articulate_Progress/Components.html) locally. [All 3,072 feature and factor combinations](../Articulate_Progress/Component-sweep.csv) are also available as a CSV. Feature indices start at zero.

## Start with the same word

Select **Speak A · US** and feature **60**. Click a setting and then **Listen**. The charts use the raw layer 9 output before projection. The seven points above the recording controls are four-frame averages. The timeline below them shows how these same frames sit inside the word.

| Change to “speak” A | −9 dB | Original | +9 dB |
| --- | ---: | ---: | ---: |
| Feature 60, local gain | 4.00607 | 4.59260 | 5.47108 |
| Feature 60, whole-clip gain | 4.59251 | 4.59260 | 4.59262 |
| Feature 678, local gain | 0.63171 | −0.54183 | −0.85609 |

**Local level has the clearest repeatable effect here.** Try 60 and 678 on Speak B. They responded in opposite directions on both examples. Another candidate, 945, had the highest discovery rank and a strong mean result on the other digit speakers, yet gave a much less consistent response on Speak A. Feature 60 is the opening example because it illustrates this contrast well. It was chosen for display after seeing the results.

Switch to **Pitch**, select **Top candidate**, and change recordings. Feature 739 tended to decrease as pitch rose on the digits. On Speak A and B its correlations were −0.12 and +0.37. It also responded to local gain. This experiment gives no reliable single-feature pitch meter.

## Speaker check

We ranked components using three speakers and checked them on the other three. Each contributed four digit recordings. The numbers below are descriptive. Each correlation uses seven settings of one recording. The table averages those correlations over the 12 check recordings. Change is the mean high-minus-low difference in units of the component's standard deviation across original discovery frames. Agreement counts slopes with the same sign as the mean discovery slope.

| Change | Component | Mean r | Mean change (SD) | Agreement |
| --- | ---: | ---: | ---: | ---: |
| Local gain | 945 | +0.980 | +1.370 | 12/12 |
| Local gain | 60 | +0.935 | +1.281 | 12/12 |
| Local gain | 678 | −0.963 | −1.798 | 12/12 |
| Pitch | 739 | −0.674 | −0.519 | 11/12 |
| Pitch with local level matched | 739 | −0.667 | −0.515 | Same candidate, separate control |
| Whole-clip gain | 150 | −0.772 | −0.000068 | 12/12 |

The last row illustrates why we need both size and correlation. The cached input processor normalizes each waveform using its own mean and variance plus a small stabilizer. With an 18 dB gain difference the median full-vector displacement on the 12 check recordings was only **0.0020%** of baseline vector length. It was **44.8%** for local gain and **20.4%** for the six-semitone pitch span. These are relative Euclidean distances between the two extreme four-frame mean vectors, divided by the middle vector's norm. They are specific to the chosen ranges and do not measure explained variance or pronunciation quality.

## Controls and limitations

- [FSDD v1.0.10](https://github.com/Jakobovski/free-spoken-digit-dataset/tree/v1.0.10) by Jakobovski and contributors, [CC BY-SA 4.0](https://creativecommons.org/licenses/by-sa/4.0/). Digits 1 and 2, takes 0 and 1. Discovery uses george, lucas and theo. The check uses jackson, nicolas and yweweler. The [two “speak” recordings and credits](SPEAK.md#recording-credits) are separate examples. All clips are mono at 16 kHz, peak-scaled to 0.28 before editing. This is a fresh split for this analysis of previously studied speakers.
- The longest voiced region of the original determines a fixed 80 ms window containing four WavLM frame centres. We measured median voiced F0 and RMS in that window after editing. Frozen WavLM Large layer 9 processes each full clip. Its attention can use surrounding audio. A local response can extend beyond the window.
- Gain sweeps use −9 through +9 dB in 3 dB increments. Local gain has 20 ms cosine fades. The largest measured pitch drift under local gain was below 0.006 semitones. These edits test digital amplitude. Natural vocal effort changes other acoustic properties too.
- The Praat overlap-add sweep shifts voiced pitch by −3 through +3 semitones in steps of one with fixed duration and matched whole-clip RMS. The zero-shift baseline also goes through resynthesis. Median absolute pitch error was 0.027 semitones, with a 95th percentile of 0.220 across the 182 settings. The second pass held the window-to-clip RMS ratio at its zero-shift value to within 0.0001 dB. It did not eliminate other resynthesis artifacts. On the digit check set, even zero-shift resynthesis moved the vector by a median 10.2% relative to the original. Interpret pitch associations cautiously.
- Pearson correlations and slopes use measured pitch in semitones relative to zero shift or measured gain in dB. Ranking uses the absolute product of mean correlation and mean slope divided by the reference SD, weighting speakers equally. Undefined correlations count as zero in averages. Searching 1,024 coordinates on so few voices can yield chance patterns. These are candidates to probe on more speakers and naturally varying speech. No learned weights or live application changes were made.

## Reproduce

Use the [pilot environment and digit data](README.md#reproduce-the-speaker-checks), [Speak audio and FFmpeg](SPEAK.md#reproduce-locally), and the pinned WavLM assets. Install the optional pitch package in that environment. Run from this directory.

```sh
uv pip install praat-parselmouth==0.4.6
export OMP_NUM_THREADS=4 MKL_NUM_THREADS=4 OPENBLAS_NUM_THREADS=1
python feature_probe.py --output ../Articulate_Progress
python -m pytest -q -p no:cacheprovider test_feature_probe.py test_probe_stats.py
```

The ignored `../../.data/trajectory/component-probe/` folder contains `frames/`, `probe.npz`, `meta.json` and `matched.npz`. Use `--render-only` to re-export with those results and the same audio inputs. The HTML embeds the example audio, per-recording sweep means and the two reference timelines. Digit audio stays local. The CSV includes the discovery ranking and the check statistics. The two matched columns report the second pitch pass on the check speakers.
