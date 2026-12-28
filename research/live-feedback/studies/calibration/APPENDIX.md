# Appendix: detail behind IDEAS.md

A **gap** is the distance between one speaker's own typical S and SH. An error of 0.5 gap puts the line on top of one of
the two sounds. Tags are as in IDEAS.md.

## 1. "Calibration" is six problems

| Problem | How much it varies | If ignored | What can correct it without containing the learner's error |
|---|---|---|---|
| Microphone and room | Simulated curves moved S by a median 0.18–0.46 gap and changed the contrast to 0.58–1.41 of its size [M: A] | A new phone looks like progress or relapse | Settings and device record; same reference sounds on both devices |
| Body size | Typical S medians run from 3,894 to 6,308 Hz [M: summary.json]; body size is one of several causes | Small and large voices are misjudged | Vowels, or a man/woman/child pick |
| Dialect and target choice | Not measured here | A valid accent is called an error | A listener, or the learner's choice of model |
| Learner's current range | Unknown for deaf learners in our data | The target is out of reach, or too easy | Recent tries may set the *step*, never the *goal* |
| Display scale | A design choice | Zooming to fit the learner makes a tiny gap look big | A fixed scale, the same for everyone |
| Drift over a day | Up to 0.29 gap (earlier project result, rms) | Wobble looks like learning | More tries; a minimum change before reporting |

## 2. Stress test

"Hides" means the learner is told nothing or "fine" about a real error. "Invents" means a good sound is called wrong.

| Situation | 1. Pair | 2. Sized range | 3. Listener | 4. F/TH mic correction | 5. Next step | 6. Slide |
|---|---|---|---|---|---|---|
| Same sound for both | Called alike 76–87% of the time after up to 10 pairs, different at most 7% [M: J] | Caught 5/7 | Caught | No effect | Needs a goal | Flat trace |
| Sounds swapped | Caught at least 99% after up to 10 pairs [M: J] | Caught 7/7 | Caught | No effect | Could reward the wrong way | Runs backward |
| Compressed vowels | No effect | Small in simulation (≤0.06 gap) [M: E]; unknown in deaf speech | No effect | No effect | As 2 | No effect |
| No usable F or "uh" | No effect | Use several vowels, or the pick | No effect | **Fails** | No effect | No effect |
| Can a deaf user see they did it right? | Yes | Partly: the app can check that vowels differ | The listener tells them | Hard for F and TH | Yes | Yes, that it moved |
| New phone | Order holds; size changes | Range is off by the mic change | Redo or relink | Its purpose | Restart | Redo |
| A cold | Probably small: S is made at the front of the mouth [R] | Vowels may shift [R] | Recheck if needed | Unknown | Looks like relapse | Unknown |
| Child | Needs audio above 8 kHz | Needs child norms; none here | Works | Same bandwidth issue | Works | Works |
| No therapist | Works | Works | **Unavailable** | Works | Works | Works |
| Worse failure | Hides a joint shift | Both | Inherits bias | Invents a shift | Rewards noise | Unknown |

## 3. The checks

All are **exploratory**: 7 typical adults reading in quiet, whose results were already known. Checks A–F had their rules
written into the script before the first run. The first run crashed on a naming clash after printing part A; the rules did
not change. **G, H and I were added after I saw A–F.** No model was trained and nothing was tuned.

| Check | Question | Result | Changed the ranking? |
|---|---|---|---|
| A | Does a new microphone move position and contrast? | Both. The sign of the contrast survived every uncorrected curve | **Yes.** I had expected contrast size to be the safe measure |
| B | How much change is just noise? | 5 tries each: S position 0.35 gap, contrast 0.45. 20 tries: 0.16 and 0.25 (95th percentile, median speaker; worst speaker 0.89 for contrast with 5) | Yes: contrast is *noisier* than position |
| C | Does sizing help? | Average F1: none 0.750, man/woman 0.795, vowels 0.833. Sizing made bdl and ksp worse | Kept as a background only |
| D | Does abstaining make verdicts safe? | For six speakers, 0–7% of verdicts wrong. For awb, 63–65% | **Yes.** Abstaining doesn't protect unusual voices |
| E | Do wrong vowels break sizing? | Line moved 0.11–0.21 gap (F2 15% low), at most 0.06 (50% squeeze) | Less worrying than expected, partly by construction |
| F | What does each rule hide or invent? | Table below | **Yes** |
| G | Does the F/TH correction do harm when nothing changed? | Yes: 0.26 / 0.20 / 0.16 gap with 5 / 10 / 20 tokens (90th percentile) | **Yes.** Demoted to optional |
| H | How many pairs are enough? | Order: 3 pairs, at least 99% for every speaker. Size: ksp's normal gap is still flagged 77% of the time at 20 pairs | **Yes.** Judge order, not size |
| I | Would a microphone alone trigger the contrast rule? | The bright tilt flags bdl, ksp and rms (3 of 7); the other three curves flag nobody | Yes |

**Check F: flags out of 7 synthetic learners.** For "typical" and "dull mic", every flag is a false alarm.

| Learner | Range, unsized | Range, vowel-sized | Contrast size | Contrast + sized range | Own tries as marks |
|---|---|---|---|---|---|
| Typical | 1 | 1 | 1 | 2 | 0 |
| Same sound for both | 2 | 5 | 7 | 7 | 7 |
| Swapped | 4 | 7 | 7 | 7 | **0** |
| Half-sized contrast | 1 | 1 | 6 | 6 | **0** |
| Both half a gap low | 1 | 1 | 1 | 2 | **0** |
| Both one gap low | 2 | 5 | 1 | 6 | **0** |
| Typical speech, dull microphone | 1 | 2 | 0 | 2 | 0 |

Read the "half-sized contrast" row with care. The rule compares against the smallest gap among the others, usually
ksp's 0.269 octave. Half of awb's, clb's and slt's gaps is about 0.26, so they are caught by a hair. With realistic
numbers of tries, catches for those three fall to about 53–60% [M: H]. This is why the recommendation doesn't score size.

The "own tries as marks" column is close to true by definition: a learner who sets the marks always matches them. It shows
what the design can't see, not a surprising measurement.

**Limits.** Synthetic learners are shifted typical speakers, not deaf speech. Microphone curves are simulated and don't
include automatic volume or noise suppression. The correction result depends on my choices of smoothing, noise floor and
a 12 dB cap. Token draws ignore word context. The vowel measures use many read words, not a two-minute sample.

**Baseline check.** These medians and scores reproduce earlier project values closely, not exactly: awb's line error is
1.00 gap here, 1.14 and 1.20 in the two earlier analyses, which define the line differently.

### Rerun

From `research/live-feedback/` (about two minutes, one thread). Needs `formants_raw.csv`, which
`studies/speaker_normalization/scripts/03_recording_and_anatomy_probes.py` writes. `CACHE_DIR` is any empty folder outside the repo.

```
export OMP_NUM_THREADS=1 OPENBLAS_NUM_THREADS=1 VECLIB_MAXIMUM_THREADS=1 PYTHONDONTWRITEBYTECODE=1
.venv/bin/python studies/calibration/scripts/01_design_checks.py CACHE_DIR
.venv/bin/python studies/calibration/scripts/02_followup.py CACHE_DIR
.venv/bin/python studies/calibration/scripts/03_alike_rule.py CACHE_DIR
.venv/bin/python studies/calibration/scripts/04_alike_rule_details.py CACHE_DIR
```

| File in `results/` | Check |
|---|---|
| `A_new_microphone.csv`, `A_summary.csv` | A |
| `B_progress_noise.csv` | B |
| `C_voice_size.csv` | C |
| `D_verdict_zones.csv` | D |
| `E_wrong_vowels.csv` | E |
| `F_hide_or_invent.csv` | F |
| `G_no_change_control.csv` | G |
| `H_pairs_needed.csv` | H |
| `I_mic_false_flags_and_band_width.csv` | I |
| `J_cuts.csv`, `J_alike_rule.csv`, `J_goals.csv` | J: settings, every outcome by speaker, scores against the goals |
| `K_rank_rule_summary.csv` | J: the chosen rule, summarized |
| `summary.json` | Baselines and A–F |

Earlier project numbers quoted in IDEAS.md (0.77, 0.90, 0.93, 3–5 clips, 0.29 gap drift) come from
`studies/speaker_normalization/NORMALIZATION_STRATEGIES.md` and `CALIBRATION_ANALYSIS.md`.

## 4. Where the literature changes earlier project conclusions

- **"Tools set targets from norms, not from the learner"** (Articulate voice-calibration memo, finding 2) is half the
  story. Several clinical methods then move to the learner's own best production, after a clinician accepts it [L1–L3, L7].
- **"No established method" for sizing sibilants without S and SH** is out of date. Precedents exist [L5, L6, L18],
  though none sets an S target for deaf learners.
- **The contrast isn't immune to the microphone** [L9; M: A].
- **The "guidance hypothesis"** (frequent feedback harms retention), which the phonetic-buckets report leans on, wasn't
  supported by a 2022 meta-analysis of 61 papers, whose authors also call the studies underpowered [L19].
- **Visual feedback for speech now has a 108-child randomized trial** [L20]: hearing children, R, and faster progress than
  the same therapy without it. Earlier reviews here don't mention it.

## 5. Check J: a rule for "came out alike" (added in the revision)

**Why it was needed.** The first version of IDEAS.md relied on "alike" versus "clearly apart" with no tested rule. Check F's
7/7 catch came from the contrast-size rule, which the recommendation rejects because it flags ksp's normal speech. Order
alone can't do it either: someone making one sound for both prompts lands in the "right" order about half the time.

**Answer.** No rule met all six goals at 5 pairs. The **rank rule** met them at 10 pairs, on all five random seeds.
Asking for 5 pairs, then 5 more if unsure, also met them, but goal G6 sits on its limit (0.185–0.208 across five seeds,
limit 0.20), so treat that one as a tie.

Rules, settings and goals were written into `scripts/03_alike_rule.py` before any result was seen. I changed how the
permutation shuffles are computed, for speed, after an unfinished run had printed only scatter figures. Settings for
each speaker came from the other six. `04_alike_rule_details.py` was added afterwards.

| Rule | What it compares | Goals met at 5 pairs | At 10 | 5, then 10 if unsure |
|---|---|---|---|---|
| **rank** | How often S is higher, over all S–SH comparisons | 4 of 6 | **6** | **6** (G6 borderline) |
| own | Difference in means / own scatter | 5 | 5 | 5 |
| blended | Same, with scatter steadied by other speakers' | 4 | 5 | 5 |
| perm | Shuffle test at textbook settings | 5 | **6** | 5 |

At 3 pairs the rank rule can never say anything but "not sure". The shuffle test also passed at 10; I prefer rank because
it is a count anyone can check and it also passed with the 5-then-10 plan. That preference came after seeing the results.

**Rank rule, worst held-out speaker**

| Goal | Limit | 5 pairs | 10 pairs | 5, then 10 if unsure |
|---|---|---|---|---|
| G1 typical called alike | ≤ 5% | 0.4% | 0% | 0.5% |
| G2 same sound called different (S, SH or mix) | ≤ 10% | 4.4% | 4.4% | 7.2% |
| G3 typical called swapped | ≤ 1% | 0% | 0% | 0% |
| G4 typical called different | ≥ 80% | **74.4%** (ksp) | 99.2% | 99.0% |
| G5 same sound called alike | ≥ 50% | **28.9%** | 73.0% | 76.2% |
| G6 half-sized contrast called alike | ≤ 20% | 13.0% | 13.5% | 19.3% (ksp) |

"Not sure" at 5 pairs: typical 8% on average, 25% worst; same sound 64% and 68%. After 10: typical under 1%, same sound 15%
and 18%. For a same-sound learner, false "different" results split about evenly between the right order and swapped: about
3% each, 4% at worst.

**Harder cases, 5 then 10 pairs (average / worst speaker)**

| Case | Called different | Called alike |
|---|---|---|
| Contrast at 75% | 98% / lowest 91% | 1% / 4% |
| Contrast at 50% | 88% / lowest 62% | 5% / 19% |
| Contrast at 25% | 49% / lowest 20% | 27% / 61% |
| Typical, scatter ×2 | 89% / lowest 64% | 4% / 18% |
| Typical, bright microphone | 83% / lowest 37% | 9% / 31% |
| Typical, other three microphone curves | 100% | 0% |
| Quarter contrast, half the scatter | 88% / lowest 64% | 5% / 20% |

**Sources of false confidence**

| Source | Direction of the bias | What the data show |
|---|---|---|
| Repeated words (sip, ship) instead of varied sentences | Tighter tries make real differences easier to find, and make tiny ones count as "different". New learners may instead be *more* scattered | Tries before the same next sound are only 3–19% tighter for S and 2–9% for SH. ARCTIC can't show the effect of repeating one word. Halving and doubling scatter are in the table above |
| Unmatched vowels in a pair | False "different", and more tries make it *worse* | Same sound before front versus rounded vowels: 14% different at 5 pairs, 32% after 5-then-10, worst 74% (awb, whose S moves 0.16 octave with the vowel) |
| Drift, if S and SH are recorded in separate blocks | False "different" or "swapped" | First half versus second half of a session: 9% different on average; worst speaker 23% "swapped" |
| Several tries from one clip aren't independent | False "different" | Whole clips at a time: about 9% different instead of 6% on average, worst 11%. Up to 24% of S variance is shared within a clip |
| Two looks at the data | Errors add up | Included in the 5-then-10 figures |
| Simulated learners | Unknown | "Same sound" is a typical speaker's S or SH drawn twice, not a deaf learner's tries |

**What this can't show:** how scattered deaf learners' tries are, whether the hiss detector accepts them, and how the
rule behaves on real repeated prompts. A useful first test needs no deaf participants: a few hearing adults say sip/ship
pairs normally, then say "ship" for both.
