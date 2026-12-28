# What does WavLM track in ordinary speech?

**Relative level gave the clearest signal.** As a voiced segment got louder relative to its recording, feature 510 tended to fall and 35 tended to rise. These were the only two features that passed the multiple-testing check both within recordings and across repeated takes. Pitch had a promising candidate in feature 713, with considerable variation between speakers.

[All 4,096 tests](Natural-correlations.csv) · [Speaker counts and scaling](Natural-speakers.csv) · [Matching results](Natural-matching.csv) · [Earlier controlled edits](../trajectory/COMPONENTS.md)

## Comparing the candidates

The table shows the average of six speaker-specific partial correlations. Each level result controls for pitch. Each pitch result controls for level. Indices start at zero. A negative correlation means the feature falls as the measured quantity rises.

| Cue | Feature | Within a recording | Across takes of the same digit | Adjusted p, within / across |
| --- | ---: | ---: | ---: | ---: |
| Relative level | 510 | −0.781 | −0.717 | 0.03125 / 0.03125 |
| Relative level | 35 | +0.677 | +0.584 | 0.03125 / 0.03125 |
| Relative level | 60 | +0.082 | +0.234 | 1.000 / 0.938 |
| Relative level | 678 | −0.065 | −0.087 | 1.000 / 1.000 |
| Relative level | 945 | +0.035 | +0.115 | 1.000 / 1.000 |
| Pitch | 713 | −0.435 | −0.443 | 0.219 / 0.219 |
| Pitch | 739 | −0.147 | −0.115 | 1.000 / 1.000 |

**How consistent was the result?** Within recordings, the six correlations for 510 ranged from −0.851 to −0.610. Feature 35 ranged from +0.511 to +0.775. For pitch, 713 ranged from −0.746 to −0.071. It led both pitch comparisons and had the same sign for every speaker, yet no pitch association cleared the corrected 0.05 threshold. A distributed or nonlinear pitch signal could still be present.

**How does this compare with editing audio?** In the [earlier sweep](Component-sweep.csv), 510 and 35 also responded to local gain on the three check speakers, with mean r of −0.984 and +0.895. Features 60, 678 and 945 responded strongly to those edits but showed weaker associations in unedited recordings. The edited and natural analyses answer different questions. An artificial gain change holds most other properties fixed. In ordinary speech the phone, articulation, timing, pitch and level can all change at once.

## What this means for the model

1. **Keep training-set standardization as the baseline.** Across speakers, features 35 and 510 together accounted for an average 6.07% of the squared variation of raw voiced frames around each clip's mean. Scaling each feature by its standard deviation on the other five speakers reduced that share to 0.19%. This diagnostic describes variation before any learned projection.
2. **Use 35 and 510 to check sensitivity to level.** Track their relationship with cursor movement and scoring on new voices. Check whether a learner could match the path by changing emphasis while saying the wrong sound. Preserve useful contrasts such as stress when deciding how much level information to keep.
3. **Evaluate pitch separately.** Compare the full embedding and the learned code against directly measured F0 on held-out speakers. Use the direct measurement as the reference and check whether the code retains pitch contours while preserving consonant contrasts. Keep 713 as an exploratory comparison.
4. **Look for incremental value before assigning a cursor channel.** A feature can be easy to interpret yet contribute little to matching. Test whether a proposed channel improves discrimination of substitutions or omissions across speakers at different speaking levels.

### Removing both level features

We repeated the existing ten-digit comparison with all 1,024 standardized values and with 35 and 510 jointly set to zero. The direct dynamic time warping matcher scored **66.80% and 66.87%**, respectively. Only **6 of 1,500 decisions** changed, a net gain of one correct decision. All six original speaker baselines reproduced. This is a sensitivity check on the direct matcher. It says little about a trained encoder, and other features can carry similar information.

Each fold fits the standardizer on takes 5–9 from five speakers. Each other-speaker query (takes 0–4) is matched against each of the five reference voices separately using take 10. The six folds reuse 300 unique queries. The probe used all ten digits and all frames, separate from the exclusions in the correlation analysis. The feature pair was selected after looking at these speakers. The small accuracy difference is descriptive.

## Method and limitations

- **Input.** [Free Spoken Digit Dataset v1.0.10](https://github.com/Jakobovski/free-spoken-digit-dataset/tree/v1.0.10) by Jakobovski and contributors, [CC BY-SA 4.0](https://creativecommons.org/licenses/by-sa/4.0/). Use unedited recordings of 0 and 3–9, takes 0–10. These eight words were absent from the edited sweep. All six speakers had been studied previously. Frozen WavLM Large layer 9 processed each full clip at 16 kHz.
- **Coverage.** Of 528 recordings, 501 had at least five voiced frames and enough pitch measurements for the central window. All 27 exclusions had fewer than five voiced frames. There were 7,019 usable frames. Filtering was uneven, particularly for the digit six. One speaker had only one usable take of that digit, which contributes no variation across takes.
- **Within a recording.** Sample Praat pitch at the nearest 5 ms time point to each voiced WavLM frame centre, using 70–420 Hz limits. Convert F0 to semitones. Measure 25 ms RMS relative to the whole recording in dB. Subtract each recording's mean from the acoustic and embedding values, then pool these residuals within a speaker. Longer voiced clips have more weight in this calculation.
- **Across takes.** Select four successive WavLM frames near the midpoint of the longest voiced stretch. Use their mean, median voiced pitch and relative RMS in the corresponding 80 ms window. Require at least ten voiced pitch samples. Centre values within each speaker and digit before pooling across takes. No manual phonetic alignment was available.
- **Tests.** The CSV gives Pearson r, correlations of ranks computed within each group, and partial Pearson r after regressing out the other acoustic variable. Average each coefficient equally across speakers. The final six columns are per-speaker partial correlations. Only the partial correlations received hypothesis tests.
- **Multiple comparisons.** Enumerate all 64 ways to reverse the signs of the six speaker rows, preserving the relationships among statistics from the same speaker. Compare each observed absolute mean with the largest absolute mean in each permutation across 1,024 features × two acoustic variables × two comparisons. Eight within-recording level tests passed at adjusted p ≤ 0.05 (510, 35, 824, 985, 847, 54, 302, 903). Two across-take level tests passed (510, 35). None passed for pitch. The test assumes independent speakers and jointly sign-symmetric null effects. At six speakers the smallest possible two-sided p is 0.03125. Results are exploratory, especially given the small sample, shared recordings, possible pitch-tracking errors and phonetic confounds.

## Reproduce

Use the [trajectory environment](../trajectory/README.md#reproduce-the-speaker-checks) with the prepared digit manifest, archive and frame cache, plus `praat-parselmouth==0.4.6`. From `research/trajectory` run the following commands.

```sh
export OMP_NUM_THREADS=1 OPENBLAS_NUM_THREADS=1 MKL_NUM_THREADS=1
python natural_correlations.py --output ../Articulate_Progress
python correlation_matching.py --output ../Articulate_Progress
python -m pytest -q -p no:cacheprovider test_correlation_stats.py test_natural_correlations.py
```

The scripts export the three linked CSVs. This report summarizes the run on 20 December 2026. The ignored `../../.data/trajectory/natural-correlations/` folder holds the selected observations and exclusion reasons.
