# Calibration analysis (Phase 1)

*What the enrolment calibration does, why it helps so much on CMU ARCTIC, what it hides, and how sure we can be.*

All numbers come from the scripts in [`scripts/`](scripts/) run on the existing caches (no training, no GPU).
They're labelled **measured** when they come from our data and **illustrative** when they're made up to explain an
idea. Terms in **bold** at first use are defined in place and in more depth in
[CONCEPTS.md](../../CONCEPTS.md).

---

## 0. Level 1 summary (plain English)

1. **The preliminary numbers are correct.** I reproduced every macro F1 value exactly from the cached frames.
2. **Calibration doesn't make /s/ and /ʃ/ more distinguishable. It moves the dividing line to where this speaker's
   line already is.** Within each speaker, the hiss measure separates S from SH almost perfectly before any calibration
   (segment-level ROC-AUC 0.94 to 0.999). Calibration can't change that ranking, and I checked that it doesn't. What fails
   without calibration is the *location* of the threshold. Speakers differ more from each other than /s/ differs
   from /ʃ/.
3. **The trained specialist (logistic regression) fails for the same reason.** For speaker rms it ranks segments
   almost perfectly (AUC 0.999) yet scores F1 0.35, because its boundary is in the wrong place for that speaker.
4. **Calibration can hide exactly the errors we want to show.** If a learner enrols with the sound they're
   learning, calibration treats their version as "correct". In a labelled synthetic test, moving /s/ 80% of the way
   toward /ʃ/ left the calibrated display almost unchanged.
5. **We can't tell apart anatomy, articulation, dialect and recording equipment with this data.** Each ARCTIC speaker
   was recorded once, in one setup. awb's recordings lose high frequencies across several sounds, which suggests the
   recording chain played a part, but it doesn't prove it.

---

## 1. How the calibration works

### 1.1 Intuition first

Think of a ruler. The raw measurement is the **spectral centroid**, the "centre of mass" of the hiss energy in Hz
(fig01 shows it on two real frames). For one speaker, /s/ might sit at 5,300 Hz and /ʃ/ at 4,100 Hz. For another
speaker, *both* might be 1,500 Hz lower. A single population threshold, say 4,700 Hz, then calls the second
speaker's every /s/ an /ʃ/.

The calibration gives each speaker their own ruler. It marks where *their* typical /s/ falls (0) and where *their*
typical /ʃ/ falls (1), and reads every later frame against those two marks.

![Two real frames and their centroids](figures/fig01_frame_spectra_centroid.png)

**How to read fig01:** each panel is the power spectrum of one 25 ms frame from speaker bdl (frequency on x, level in
dB on y). The grey band is the 1–8 kHz region used for the centroid. The dashed line is the centroid. **Notice** that
the /ʃ/ energy rises earlier (from ~2.5 kHz) while /s/ concentrates above ~4.5 kHz, so the centroid moves from ~5.7 kHz
to ~4.2 kHz. **Why it matters:** the whole S/SH display rests on this one number. It's a weighted mean, like an
expected value E[f] where the "probability" of each frequency is its share of the energy.

### 1.2 Physical interpretation

/s/ and /ʃ/ are both made by forcing air through a narrow channel and onto the teeth. The turbulence makes noise (a
hiss), and the air space *in front of* the narrowest point filters that noise. The tongue sits further forward for
/s/, so the front cavity is short and resonates high. For /ʃ/ the constriction is further back, and the lips are often
rounded, so the front cavity is longer and resonates lower. A bigger speaker (longer vocal tract and front cavity),
a different tongue habit, or a microphone that loses high frequencies can all lower *both* sounds' centroids
together. Calibration removes that shared shift.

### 1.3 Simple numerical example (measured anchors, illustrative frames)

Speaker awb's enrolment anchors (measured, `results/folds.json`): `c_s = 3,843 Hz`, `c_sh = 2,669 Hz`.

- A frame at 3,700 Hz: position = (3,843 − 3,700) / (3,843 − 2,669) = 143 / 1,174 = **0.12**, so it's near awb's own /s/.
- The same frame under the population anchors for awb's fold (`c_s = 5,361`, `c_sh = 4,077`): (5,361 − 3,700) / 1,284
  = 1.29, clipped to **1.0**. That reads as a full /ʃ/.

The frame is the same and the measurement is the same. Only the reference changes, and the verdict flips.

### 1.4 Mathematics

The pipeline (`fricatives/specialist.py:73-103`, `fricatives/acoustic.py:53-62`) computes, for speaker *k*, from known
(gated) S and SH frames in that speaker's enrolment clips only:

```
c_s(k)  = median centroid of enrolment S frames        [Hz]
c_sh(k) = median centroid of enrolment SH frames       [Hz]

position_cal(x) = clip( (c_s(k) − x) / (c_s(k) − c_sh(k)), 0, 1 )      0 = this speaker's S, 1 = this speaker's SH
centroid_cal(x) = ( x − (c_s(k) + c_sh(k)) / 2 ) / (c_s(k) − c_sh(k))  0 = midpoint, +0.5 ≈ S, −0.5 ≈ SH
```

- `x`: one frame's centroid in Hz.
- `c_s − c_sh`: the speaker's own S–SH gap in Hz (between 840 and 1,950 Hz in our data).
- The decision rule is "SH if the segment's median position > 0.5", which is the same as "SH if the median centroid is
  below this speaker's midpoint".
- `hf_frac` (high-frequency share) is calibrated the same way. `spread`, `fric_frac` and `level_db` are **z-scored**
  instead: (x − mean) / SD over the speaker's pooled enrolment S+SH frames. That's the same idea as `StandardScaler`,
  but fitted per speaker.

For each speaker, this is an **affine transform** (a shift plus a rescale, like `(x − μ)/σ`) of one feature.

### 1.5 Inputs, outputs, assumptions

| | |
|---|---|
| Inputs | The speaker's own enrolment audio, **with S and SH labels**. In the emulation these are the ARCTIC forced alignments of 20 read sentences (63–92 s per speaker, about 22 /s/ and 24 /ʃ/ tokens, ~2.5 s of /s/ and ~3.4 s of /ʃ/ audio, measured). |
| Outputs | Two anchors per speaker (plus a midpoint/gap per scaled feature and a mean/SD per z-scored feature). |
| Assumption A1 | The enrolment /s/ and /ʃ/ are **correct and representative** productions. |
| Assumption A2 | The speaker's sounds and recording setup **stay the same** after enrolment (same microphone, distance, room, day). |
| Assumption A3 | The difference between speakers is a **shift and a rescale** of one number. |
| Assumption A4 | The labels marking which enrolment frames are S and which are SH are correct. |

### 1.6 Weaknesses (each one checked in §6)

- **A1 fails for exactly the people the product is for.** A learner who can't yet make the contrast gives a
  reference that already contains the error.
- The emulated enrolment isn't the proposed product step. README.md:195 and `specialist.py:75` describe a
  "ten-second 'say sss, now shhh'" step, and `evaluate.py:7` says "10–20 s of setup audio". The code actually uses
  60–90 s of read connected speech labelled by forced alignment (`run.py:184` correctly says "about 60 s"). Sustained,
  isolated sounds aren't the same as coarticulated sounds in sentences.
- With little enrolment data the anchors are noisy. With a weak natural contrast, the noise is magnified (§6.3).
- A2 is violated even inside one ARCTIC session for rms (§5.6).

---

## 2. Methodology audit

| Check | Finding | Status |
|---|---|---|
| Train vs evaluation speaker separation | Leave-one-speaker-out (LOSO) in `specialist.loso`: the gate, population anchors and LR are fit on 5 training speakers + 1 tuning speaker. The test speaker contributes only its own enrolment anchors. | OK |
| Calibration vs evaluation recordings | Enrolment clips are excluded from evaluation for **all** systems (`specialist.py:137`, `te = ... & ~sub.enrol`). I verified this: all 2,857 evaluated clips are non-enrolment clips. | OK |
| Overlapping windows across splits | Windows never cross clip boundaries (`acoustic.extract` runs per clip), and every clip belongs to one speaker and one split. | OK |
| Leakage via tuning speaker | The tuning speaker's non-enrolment frames are used to pick C and are then **added to the final refit** (`specialist.py:144`). That isn't leakage into the test speaker, but it makes each fold's model depend on *which* speaker happened to be the tuner. In slt's fold the tuner was awb, the extreme low-centroid speaker. The refit intercept for slt (−1.74, the most negative of all folds) is consistent with this, and slt's LR F1 is 0.60 vs 0.90 for the plain rule. | Design sensitivity, not a bug |
| Feature extraction consistency | I recomputed centroids from the WAVs for 90,444 frames: the maximum difference from `acoustic.parquet` is 0.0 Hz. | OK |
| Class balance | S:SH segments are 2.2:1 (4,715 vs 2,108). LR uses `class_weight="balanced"`, the gate uses balanced accuracy, and the metric is macro F1. | OK |
| Speaker representation | 7 speakers: 5 male, 2 female; 4 US, 1 Canadian, 1 Scottish, 1 Indian English. All adult, typical hearing, experienced readers. No children, no deaf speakers, no atypical speech. | Major external-validity limit |
| Gate behaviour | 81–96% of clean S/SH frames are kept, depending on speaker. False passes on non-sibilant fricatives vary 10-fold by speaker: 4% (slt), 7% (bdl), 46% (ksp). Voiced sibilants pass 47–90% (rms highest). 0–2.7% of S/SH segments have no gated frame at all (`results/gate_by_label.csv`, `segments_with_no_known_frame.csv`). | Speaker-dependent, see §5.5 |
| Rejected segments | A segment with no gated frame scores "none" and counts as a miss in recall (`metrics.macro_f1`). That's 0.8% of segments for every acoustic system, so abstention can't hide errors. | OK |
| Labels | Forced-aligned dictionary pronunciations, not verified by hand. /s/ before /ʃ/, /tʃ/, /dʒ/ or /j/ (28 segments) has a 54% "error" rate under the calibrated rule, consistent with real assimilation to [ʃ] that the labels don't capture. Segments shorter than 60 ms have a 36–42% error rate, against about 6% for longer ones. | Label noise inflates error a little |

**Bugs and inconsistencies found.** Items 1 and 2 have since been fixed in the code and docs; the line numbers are from
before the fix. Neither affected the ARCTIC results.

1. **Documentation inconsistency about enrolment size.** `README.md:195` ("ten-second setup step") and
   `fricatives/specialist.py:75` ("emulates a 10-second setup step") disagree with `fricatives/evaluate.py:7` ("10–20 s
   of setup audio") and with what the code does: `fricatives/run.py:184` takes 20 read sentences, 63–92 s per speaker
   (measured). *Effect:* the calibrated results describe a longer and different kind of enrolment than the one
   described in the text. §6.1 shows the median result holds with less speech, but unlucky short enrolments degrade badly.
2. **Inconsistent selection in the gain shift for self-recordings.** At `fricatives/specialist.py:167-168`, the new
   speaker's hiss level median is taken over frames that pass only the hiss-share test. The ARCTIC median it's compared
   with uses frames that also passed the −40 dBFS level gate (`a_tgt`), which biases the ARCTIC median upward. So the
   computed `gain_shift_db` is biased negative, and the self-recording gate becomes more permissive than intended.
   *Effect:* it affects only `selftest` (not the ARCTIC results). The size depends on how many quiet frames the new
   speaker has.
3. *(Minor)* A frame whose centre falls exactly on a boundary between two abutting target segments counts toward both
   (`fricatives/evaluate.py:105`, inclusive on both ends). The effect is negligible.

I found no leakage that would inflate the reported numbers.

---

## 3. Distributions before and after calibration

![Per-speaker centroid distributions](figures/fig02_centroid_distributions_raw_vs_calibrated.png)

**How to read fig02:** one row per test speaker. The left column shows raw centroids in Hz: blue is /s/, orange is /ʃ/.
The dashed line is the population threshold used for that speaker (from the other speakers). The dotted line is that
speaker's own enrolment threshold. The right column shows the same frames after calibration, with the threshold at 0.

**What to notice:**

- Left column: the *pair* of distributions slides along the axis from speaker to speaker. awb's /s/ (blue) sits
  where most speakers' /ʃ/ sits. clb's and slt's /ʃ/ sits where awb's /s/ sits. The dashed population line falls inside
  the S hump for awb and inside the SH hump for clb and slt.
- Right column: every speaker is re-centred on 0 and stretched to a common gap. **The overlap doesn't change.** ksp and
  rms still overlap heavily, because calibration can't pull apart distributions that genuinely overlap.

**Why it matters:** this one picture is the core finding. Speaker differences are mostly *offsets* (and some
*scale*), and calibration fixes offsets.

---

## 4. Per-speaker statistics

Frame-level numbers use "clean" gated frames: the whole 25 ms window lies inside one labelled S or SH interval of a
test speaker's non-enrolment clip. Segment-level numbers use the median centroid of each segment's gated frames.
The full table is in `results/per_speaker_centroid_stats.csv`. All values are **measured**.

| Speaker | S frames / SH frames | S mean ± SD (Hz) | SH mean ± SD (Hz) | S median / SH median (Hz) | S IQR / SH IQR (Hz) | Cohen's d | Overlap (OVL) | Frame AUC | Segment AUC | Best segment balanced acc. (diagnostic) |
|---|---|---|---|---|---|---|---|---|---|---|
| awb | 5,840 / 2,840 | 3,923 ± 399 | 2,719 ± 258 | 3,934 / 2,714 | 489 / 304 | 3.36 | 0.07 | 0.991 | 0.995 | 0.987 |
| bdl | 5,045 / 2,521 | 5,290 ± 487 | 4,148 ± 471 | 5,331 / 4,141 | 568 / 665 | 2.37 | 0.21 | 0.950 | 0.973 | 0.942 |
| clb | 6,781 / 3,297 | 6,196 ± 421 | 4,369 ± 454 | 6,287 / 4,336 | 405 / 610 | 4.23 | 0.07 | 0.990 | 0.999 | 0.995 |
| jmk | 4,752 / 2,496 | 5,226 ± 518 | 3,528 ± 414 | 5,212 / 3,474 | 662 / 535 | 3.50 | 0.08 | 0.992 | 0.993 | 0.979 |
| ksp | 6,212 / 3,472 | 4,928 ± 565 | 4,110 ± 564 | 4,990 / 4,150 | 618 / 696 | 1.45 | 0.40 | 0.863 | 0.939 | 0.894 |
| rms | 7,201 / 3,584 | 4,657 ± 548 | 3,772 ± 594 | 4,659 / 3,757 | 718 / 844 | 1.57 | 0.44 | 0.862 | 0.966 | 0.906 |
| slt | 5,010 / 2,989 | 6,249 ± 472 | 4,426 ± 462 | 6,347 / 4,417 | 519 / 617 | 3.89 | 0.08 | 0.988 | 0.998 | 0.989 |

**What each column reveals:**

- **Mean/median ± SD/IQR**, the location and width of each sound's distribution. Medians differ by up to **2,400 Hz**
  between speakers for /s/ (awb 3,934 vs slt 6,347). Within a speaker, the S–SH gap is only 840–1,950 Hz.
- **Cohen's d** = (mean_S − mean_SH) / pooled SD, the gap measured in units of within-sound spread. It's 1.45–4.23,
  which is "very large" by convention, but it differs 3-fold between speakers.
- **Overlap coefficient (OVL)**, the shared area under the two normalised histograms (0 = disjoint, 1 = identical).
  ksp (0.40) and rms (0.44) have substantial overlap, so a single frame often looks ambiguous for them.
- **ROC-AUC** (receiver operating characteristic, area under the curve) is the probability that a random /s/ frame
  has a higher centroid than a random /ʃ/ frame. It depends only on *ranking*, not on any threshold.
  At segment level it's ≥ 0.94 for every speaker.
- **Best balanced accuracy (diagnostic only)** uses the best possible threshold chosen *on the evaluation labels
  themselves*. It's a ceiling for any single-threshold rule on this feature, **not** a deployable result.

Confusion matrices, precision and recall per system and speaker are in `results/f1_verification.json`. Here's the
pattern that matters, **measured** from the segment confusions:

| Speaker | Population rule errs mostly as… | Population LR errs mostly as… | Calibrated rule errs mostly as… |
|---|---|---|---|
| awb | S→SH (671 of 678 S) | S→SH (528) | S→SH (25) |
| bdl | SH→S (87) | SH→S (30), S→SH (20) | S→SH (69) |
| clb | SH→S (116) | SH→S (59) | S→SH (9) |
| jmk | S→SH (66) | small | S→SH (19) |
| ksp | S→SH (177) | S→SH (102) | S→SH (143) |
| rms | S→SH (229) | S→SH (592 = all S) | SH→S (94) |
| slt | SH→S (72) | SH→S (236) | S→SH (19) |

The population systems' errors run in **one direction per speaker**, and that direction is set by whether the
speaker's centroids are low (awb, jmk, ksp, rms) or high (bdl, clb, slt). That's what a threshold offset looks
like, not missing information.

**Verified segment-level macro F1** (6,823 segments, 2,857 clips; matches the preliminary table exactly):

| System | Pooled | awb | bdl | clb | jmk | ksp | rms | slt |
|---|---|---|---|---|---|---|---|---|
| rule (population) | 0.766 | 0.247 | 0.860 | 0.839 | 0.910 | 0.781 | 0.750 | 0.904 |
| rule_cal | 0.925 | 0.966 | 0.911 | 0.988 | 0.959 | 0.811 | 0.867 | 0.974 |
| lr | 0.749 | 0.446 | 0.938 | 0.923 | 0.976 | 0.875 | 0.347 | 0.600 |
| lr_bands | 0.818 | 0.758 | 0.972 | 0.960 | 0.983 | 0.917 | 0.425 | 0.658 |
| lr_cal | 0.924 | 0.865 | 0.921 | 0.989 | 0.948 | 0.860 | 0.906 | 0.977 |

---

## 5. Why awb, rms and slt do badly under some approaches

### 5.1 Threshold placement is the main mechanism (strong evidence)

I measured the error of each threshold **in units of the speaker's own S–SH gap**: 0 means exactly at the speaker's
midpoint, and ±0.5 means at the speaker's typical S or SH value.

| | awb | bdl | clb | jmk | ksp | rms | slt |
|---|---|---|---|---|---|---|---|
| Population threshold error | **+1.14** | −0.33 | −0.44 | +0.19 | +0.23 | +0.38 | −0.40 |
| Enrolment threshold error | −0.06 | +0.09 | +0.04 | −0.01 | +0.15 | **−0.27** | −0.02 |

awb's population threshold lies *above even its typical /s/*, so nearly every segment is called SH (F1 0.25). For
clb and slt it lies 0.4 gaps toward SH, so many /ʃ/ are called S.

![Separability vs decision boundary](figures/fig04_separability_vs_decision_boundary.png)

**How to read fig04:** the left panel shows rms's segments as scored by the population logistic regression. Blue is
/s/, orange is /ʃ/, and the dashed line is the 0.5 decision threshold. The two groups barely overlap, but *both* sit
above 0.5. The right panel plots each speaker × system, with separability (within-speaker AUC) on x and the F1
actually achieved on y. **Notice** that every point has AUC > 0.93, but F1 ranges from 0.25 to 0.99. **Why it
matters:** F1 at a fixed threshold mixes two questions, "is the information there?" and "is the line in the right
place?" Our failures are almost all the second kind.

### 5.2 Why the logistic regression is worse than the plain centroid for rms and slt (measured decomposition)

I used the saved LR weights and recomputed the standardisation statistics, which isn't retraining
(`scripts/02_lr_offset_decomposition.py`). That splits each test frame's log-odds into per-feature contributions. The
reconstruction is exact: the recovered intercept has SD ≤ 0.001 across frames.

- **rms** /s/ frames: centroid contributes +0.31 toward SH (its /s/ is 690 Hz lower than the training /s/), *spread*
  contributes **+1.26** (its /s/ spectrum is broad: 1,238 Hz vs 855 Hz in training), and level contributes +0.41.
  The total is +0.98 logit, so every /s/ is called SH. The LR learned "broad = SH" from the population, and rms's /s/
  is broad. **Each extra feature is one more dimension in which a speaker can be atypical.**
- **slt** /ʃ/ frames: the total is −0.92 logit, so they're called S. The intercept is −1.74, the most negative of any
  fold. That fold's model was refit with awb (the tuning speaker) included. A different tuning speaker would probably
  have given a different result. This is the design sensitivity noted in §2.
- **awb**: centroid alone contributes +2.3 toward SH for its /s/. It's the same offset problem as the rule's.

### 5.3 Overlap limits ksp and rms even after calibration (strong evidence)

With a perfect threshold, the best balanced accuracy for ksp is 0.894 and for rms 0.906 (diagnostic ceiling), and the
calibrated rule reaches F1 0.81 and 0.87. Their S and SH centroid distributions overlap (OVL 0.40 and 0.44), so this
feature carries less information for them. Plausible reasons we **can't separate**: a genuinely weaker /s/–/ʃ/
contrast in these talkers (Perkell et al. 2004 found that typical speakers differ in how distinct their contrast
is, and dialect may matter too, though I haven't verified a source for Indian English sibilants), more variable
productions, or alignment error. Recording noise is *not* an obvious cause: their approximate SNRs (37 and 42 dB)
are mid-range, and their silence isn't unusually hum-dominated (`results/recording_quality.csv`).

### 5.4 Recording characteristics (moderate evidence for awb, not separable from speaker)

![Long-term spectra](figures/fig03_ltas_by_speaker.png)

**How to read fig03:** the **long-term average spectrum (LTAS)** of /s/ (blue), /ʃ/ (orange) and /f/ (aqua) per
speaker, from 80 random clips, each normalised to its own 1–2 kHz level. **Notice:**

- Six speakers show a flat /f/ and a steep cliff at ~7.4–7.5 kHz. That cliff is the anti-aliasing filter from
  down-sampling the 32 kHz originals (Kominek & Black, CMU-LTI-03-177) to 16 kHz.
- awb has **no cliff** (`results/recording_quality.csv`: no 10 dB drop above 7 kHz in silence). Instead it rolls off
  gradually from ~4 kHz. Even awb's /f/ and /θ/, which are spectrally flat sounds in the other speakers, are
  8–11 dB weaker at 6–7.5 kHz than at 1–2 kHz, while the other speakers' are within about ±6 dB.
- awb's /s/ still *peaks* at ~3.6 kHz, well below the other speakers' peaks. A pure high-frequency roll-off would lower
  the centroid but wouldn't obviously move a spectral peak that sits below the roll-off region.

**Interpretation (not proof):** awb's audio may have gone through a different processing chain. It's a different
release (0.90 vs 0.95), and the missing cliff suggests a different down-sampling filter or recording rate. Neither the
ARCTIC paper nor the tech report documents per-speaker equipment, so this is inferred from the signal only. That explains *part* of its low centroid. Its /s/ may also
genuinely be produced further back. Equalising awb using its own /f/ and /θ/ only moved its threshold error from +1.14
to +0.93 gaps (§ NORMALIZATION_STRATEGIES), which is consistent with "channel is a minority of the effect", *if* /f/
and /θ/ are good probes of the channel. They may not be: /f/ and /θ/ have their own speaker-specific shapes.

Other quality measures (measured, 80 clips per speaker): no clipping for any speaker. The approximate signal-to-noise
ratio (vowel level minus pause level) ranges from 33 dB (awb, bdl) to 55 dB (clb). In awb, jmk and slt, silence is
dominated by energy below 100 Hz (88–94%), which is hum or rumble and doesn't affect the 1–8 kHz features much.

### 5.5 The gate (moderate evidence)

The gate (level ≥ −40 dBFS and hiss share ≥ 0.375–0.45, fit on training speakers) keeps 81–96% of S/SH frames. But
the share of /f, v, θ, ð, h/ frames it lets through ranges from 4% (slt) to 46% (ksp) and 32% (rms). It isn't a
major cause of S/SH *confusions*, since rejected segments are rare (≤ 2.7%). It matters for false activations in
continuous feedback, and that again depends on the speaker.

### 5.6 Within-session drift: a recording/time effect (new, measured)

Enrolment clips are the first 20 SH-containing clips, which come early in ARCTIC set A. The ARCTIC report says set A
is usually recorded in the morning and set B in the afternoon. Shift of the S/SH midpoint relative to the enrolment
midpoint, in units of the speaker's gap (`results/session_drift.csv`):

| | awb | bdl | clb | jmk | ksp | rms | slt |
|---|---|---|---|---|---|---|---|
| Other set A clips | +0.08 | +0.02 | −0.03 | +0.01 | −0.14 | +0.11 | +0.01 |
| Set B clips | +0.06 | −0.12 | −0.00 | +0.00 | −0.18 | **+0.29** | +0.03 |

rms's /ʃ/ rises ~430 Hz between enrolment and set B, which explains why the calibrated rule calls 31% of rms's /ʃ/
segments "S". *Caveat:* set A and set B also contain different sentences, so phonetic content and time of day are
confounded.

### 5.7 Phonetic context (measured, small but consistent)

Variance decomposition of segment-median centroid (`results/variance_decomposition.json`, sequential sums of squares):

![Variance decomposition](figures/fig10_variance_decomposition.png)

**How to read fig10:** each bar is the share of total variation in the centroid explained by each factor, added in
order. **Notice** that "speaker" explains more (50%) than the S/SH contrast itself (38%). Coarse context explains
1.4%, and 11% is token-to-token residual. Within /s/ alone, the speaker means have an SD of 840 Hz against a median
within-speaker SD of 396 Hz.

Context effects (`results/context_effects.csv`): a rounded neighbour (/u, o, w, r/…) lowers /s/ by ~156 Hz (in 6 of
7 speakers). A front-high vowel (/i, ɪ, j, e/) raises /s/ by ~147 Hz (7 of 7). /s/ before a postalveolar lowers it by
~614 Hz, which is assimilation. In gap units these shifts are about ±0.1. That's real, but small compared with speaker
offsets of up to ±1.1.

### 5.8 What can't be separated with this data

**Speaker ≡ session ≡ microphone chain ≡ dialect.** Every ARCTIC speaker was recorded once, in one setup, and has one
accent. A low centroid could come from a longer front cavity (anatomy), a more retracted tongue (habit or dialect,
e.g. Scottish or Indian English), a high-frequency roll-off (equipment), or a different down-sampling filter
(processing). To separate them we'd need the **same speaker on several devices** and **several speakers on the same
device**, ideally recorded simultaneously (see NEXT_EXPERIMENT.md).

---

## 6. What calibration does and does not do

### 6.1 Offset or scale? Both, but offset matters most (measured)

![Calibration transform and noise](figures/fig05_calibration_transform_and_noise.png)

**How to read fig05, left:** each line maps raw centroid (x) to calibrated value (y) for one speaker. The x-intercept
is the speaker's midpoint, which shows the *offset* (awb 3,256 Hz vs clb 5,381 Hz). The slope is 1 / gap, which shows
the *scale* (awb 1/1,174 Hz vs clb 1/1,880 Hz). **Right:** after calibration, a sound's within-segment spread becomes
0.13–0.48 of the full S–SH range, and it's largest for the speakers with the smallest natural gap.

The offset correction accounts for nearly all of the F1 gain: the population threshold errors of ±0.2–1.1 gaps
shrink to ±0.06 for five speakers.

### 6.2 Can calibration change class separation? No, and here is the check

An affine transform with a positive slope, applied to every frame of one speaker, preserves the *order* of that
speaker's frames. ROC-AUC depends only on order, so **within-speaker AUC must be identical before and after**.
Measured: `max |AUC(centroid) − AUC(centroid_cal)| = 0.0` (frames, all 7 speakers). The segment-level AUCs are
identical too.

Two subtleties:

- The *clipped* 0–1 position creates ties at 0 and 1, which can slightly change AUC (for example rms 0.966 → 0.961).
  The S/SH decision doesn't change, because clipping is monotone.
- The **multi-feature** `lr_cal` *does* change within-speaker separability. Calibration rescales each feature by a
  *different* speaker-specific amount, so with fixed weights it changes the relative weighting of features for each
  speaker. Measured: awb's segment AUC is 0.989 under `lr` but 0.954 under `lr_cal`, while rms's goes 0.999 → 0.982.

**Pooled** AUC (across speakers) *does* rise with calibration, because it lines speakers up. That pooled gain is
alignment, not new information.

### 6.3 Does it amplify noise? Yes, on the display (measured)

Calibration doesn't add noise. It displays the same noise on a ruler whose length is the speaker's own gap. Median
within-segment SD of the centroid (`results/continuous_trace.csv`):

| | awb | bdl | clb | jmk | ksp | rms | slt |
|---|---|---|---|---|---|---|---|
| SD in Hz (S) | 205 | 259 | 279 | 317 | 403 | 443 | 287 |
| SD as a share of own gap (S) | 0.17 | 0.23 | 0.15 | 0.17 | **0.46** | **0.39** | 0.13 |
| Frame-to-frame jitter (share of gap), raw → after EMA α = 0.3 | 0.15 → 0.05 | 0.20 → 0.06 | 0.12 → 0.04 | 0.15 → 0.05 | 0.36 → 0.14 | 0.31 → 0.12 | 0.10 → 0.04 |
| /s/ frames on wrong side of own midpoint | 8% | 16% | 7% | 6% | 31% | 14% | 8% |

For ksp, a steady /s/ wanders across almost half of the display's range. Smoothing (the pipeline's exponential
moving average, EMA, with α = 0.3) cuts the jitter about threefold at a cost of about 23 ms of delay.

### 6.4 Does it exaggerate weak contrasts or conceal production differences? Yes, by construction

Calibration maps *every* speaker's gap onto the same 0–1 range. A speaker with a 840 Hz gap (ksp) and one with a
1,950 Hz gap (clb) both show their sounds at about 0 and about 1. The display can no longer show that one speaker's
contrast is weaker. In this sense it **exaggerates weak contrasts and erases a real, measurable difference between
talkers**. Perkell et al. (2004) and Holliday et al. (2015) show such differences relate to auditory discrimination
and to listener goodness ratings, so they may be clinically meaningful.

**Stress test (SYNTHETIC, illustrative: not evidence about any real learner).** I moved each speaker's /s/ frames
(enrolment *and* evaluation) toward their /ʃ/ by a fraction λ of their own gap (`scripts/05_calibration_stress.py`).

![Stress test](figures/fig06_stress_test_concealment.png)

**How to read fig06, left:** x is how far the simulated learner's /s/ has drifted toward /ʃ/. y is where the display
puts that /s/ (median over speakers; 0 = S, 1 = SH). **Notice:**

- With a **population reference** (blue), /s/ moves steadily toward SH. The display shows the problem.
- With **personal calibration enrolled on correct sounds** (aqua), it moves too, even more faithfully. Calibration
  isn't the problem in itself.
- With **personal calibration enrolled with the shifted /s/** (orange), /s/ stays near 0 until λ ≈ 0.8. At λ = 0.8
  the true S–SH gap has collapsed from 1,175 Hz to 233 Hz (median), yet the calibrated display still shows a gap of
  0.85 of full scale (0.97 at λ = 0).

**Right panel:** label-free normalisations that use the speaker's own hiss frames are covered in
NORMALIZATION_STRATEGIES.md.

**Why it matters:** this is the most important product risk found. An app that calibrates on a learner's current
productions will tell a learner with a weak or absent contrast that their contrast is fine.

### 6.5 Decision boundary vs separability (the key concept)

- **Separability** asks whether the two classes occupy different regions of the measurement. It's measured by AUC,
  d or OVL, and it's a property of the *data*.
- **The decision boundary** is where we draw the line. It's a property of the *system*.
- A good boundary can't create separability that isn't there. A bad boundary can waste separability that is there.
- On ARCTIC, calibration improves the *boundary* and leaves separability unchanged. The "huge calibration gain" (F1
  0.77 → 0.93) is therefore a measure of **how misplaced a single population boundary is across speakers**. It isn't a
  measure of acoustic information gained.

### 6.6 How much enrolment is needed? (measured)

![Enrolment size](figures/fig07_enrolment_size.png)

**How to read fig07:** x is the number of enrolment sentences, re-drawn at random 300 times from the speaker's 20
enrolment clips. Left: median F1 of the calibrated rule. Right: the 5th percentile, an "unlucky enrolment". **Notice:**

- The median is flat from 1 clip onward. But with 1 clip, 23–29% of draws contained *no* gated frame of one of the two
  sounds, so they couldn't calibrate at all (excluded from the median). With 2 clips it's 4–6% of draws.
- Unlucky enrolments matter: ksp's 5th-percentile F1 is 0.11 with 1 clip and 0.74 with 5. The midpoint's SD falls from
  120–230 Hz (1 clip) to 30–75 Hz (10 clips).

---

## 7. Uncertainty

There are only **7 independent speakers**. Segments within a clip, and clips within a speaker, are correlated, so
treating 6,823 segments as independent would make the intervals far too narrow.

**Methods** (`scripts/01_verify_and_describe.py`, `results/bootstrap_f1.json`):

- **Per speaker:** a clip-cluster bootstrap resamples whole clips with replacement (2,000 resamples). It captures
  clip-to-clip variation within that one speaker.
- **Pooled:** a two-stage bootstrap resamples the 7 speakers with replacement, then clips within each. It's still
  optimistic, since it can't represent speakers unlike any of these 7.
- **Paired comparisons:** the same resamples are used for both systems, together with an exact sign test across the 7
  speakers.

| System | Pooled F1 | 95% CI (two-stage) |
|---|---|---|
| rule | 0.766 | 0.62 – 0.88 |
| rule_cal | 0.925 | 0.88 – 0.97 |
| lr | 0.749 | 0.60 – 0.91 |
| lr_bands | 0.818 | 0.68 – 0.94 |
| lr_cal | 0.924 | 0.89 – 0.96 |

| Comparison | Δ pooled F1 | 95% CI | Speakers better | Sign test p (two-sided) |
|---|---|---|---|---|
| rule_cal − rule | +0.159 | +0.054 – +0.322 | 7/7 | 0.016 |
| lr_cal − lr | +0.175 | +0.028 – +0.319 | 4/7 | 1.0 |
| lr − rule | −0.017 | −0.155 – +0.093 | 5/7 | 0.45 |
| lr_cal − rule_cal | −0.002 | −0.038 – +0.028 | 5/7 | 0.45 |
| lr_bands − lr | +0.070 | +0.026 – +0.145 | 7/7 | 0.016 |

**Reading:** the evidence that per-speaker anchoring beats a population threshold is consistent, at 7/7 speakers. The
size of the gain is very uncertain (+0.05 to +0.32), because it depends on how unusual the speakers are, and awb alone
contributes most of it. There's **no evidence** that the trained LR adds anything over the calibrated one-feature rule
(Δ −0.002, CI ±0.03). Per-speaker clip-bootstrap CIs are narrow (about ±0.02–0.04). Speaker-to-speaker differences
dominate the uncertainty.

---

## 8. Answers to the secondary questions (from Phase 1 evidence)

1. **Why does calibration help so much?** Because between-speaker offsets in centroid (SD of speaker means is 840 Hz
   for /s/) are as large as or larger than the S–SH gap (840–1,950 Hz). Within-speaker separability is already high. The
   population threshold is misplaced by 0.2–1.1 gaps, and calibration re-places it.
2. **How much variability comes from each source?** Speaker as a bundle (anatomy + habit + dialect + recording) is about
   50% of segment-centroid variance. Coarse phonetic context is about 1.4%. Token-level residual is about 11%. Within-session
   drift moves rms's midpoint by 0.29 gaps. Recording chain: suggestive for awb only. **Anatomy vs articulation vs
   equipment can't be separated** with one session per speaker.
3. **Can direct measurements give useful continuous feedback?** Within a speaker, the centroid ranks S vs SH almost
   perfectly at segment level. Frame to frame, it jitters by 0.10–0.36 of the speaker's gap (0.04–0.14 after
   smoothing). That's usable for a smoothed trace for most speakers, and noisy for weak-contrast speakers (ksp, rms).
   ARCTIC has no glides, so we **can't** yet show that the trace moves continuously with the tongue (Phase 4).
4. **Natural variability vs meaningful differences?** Not with this data. Every speaker here is a typical adult whose
   productions are "correct" by label. §6.4 shows calibration *erases* one candidate marker of meaningful difference
   (gap size relative to noise).
5. **Generalisation to unseen speakers?** Population thresholds don't generalise (errors up to 1.1 gaps). Calibration
   generalises only if the enrolment is correct and the conditions are stable. See NORMALIZATION_STRATEGIES.md for
   label-free options.
6. **What would a trained specialist add?** On this data, nothing measurable over the calibrated centroid. Without
   calibration it's *worse* for 3 of 7 speakers, because extra features add more ways to be atypical.
