# Normalization strategies (Phase 3)

> **Partly superseded by the [calibration study](../calibration/IDEAS.md).** Proposal 1 scores the *size* of a learner's
> S–SH contrast, and that turned out to be sensitive to the microphone and to ordinary scatter. The current recommendation
> judges only whether S and SH differ and which is higher. Proposal 2's /f θ/ microphone correction moved S even when the
> microphone had not changed, so it is now optional. The measurements below still stand.

*Can we account for speaker and recording differences **without** asking the learner for correct /s/ and /ʃ/ —
and without hiding real pronunciation differences?*

Status labels used below: **Established** (published, validated method, though maybe for another sound class),
**Adapted** (established idea applied to sibilants by us, untested in the literature), **Novel hypothesis**
(our proposal; no evidence beyond the exploratory check here). Exploratory results come from
`scripts/06_normalization_candidates.py` (leave-one-speaker-out; methods designed after seeing Phase 1, so they are
**hypothesis-generating, not confirmatory**; 7 typical adult speakers only).

---

## Level 1 summary

- The core tension: **anything computed from the learner's own attempts at /s/ and /ʃ/ can absorb their error.**
  Anything computed from *other* information (vowels, /f/, the microphone) cannot absorb that error — but also can
  only correct what those other sources share with sibilants (vocal-tract size, channel), not personal articulation
  habits.
- In an exploratory leave-one-speaker-out check, the best **target-free** combination (equalize the recording using the
  speaker's /f/ and /θ/, then rescale frequency by a vowel-formant estimate of vocal-tract size) improved pooled F1 from
  0.77 to 0.86 and was better than no normalization for 7/7 speakers, but did **not** match personal calibration (0.93)
  and still failed for awb (0.59).
- A label-free statistic of the speaker's own hiss nearly matched calibration (0.90) — and the synthetic stress test
  showed it hides about half of a learner's error. Fitting two clusters to the speaker's hiss (the "unsupervised" route)
  both performed worst (0.64) and hid essentially all of the error.
- **Recommendation:** stop trying to make a per-speaker *threshold* do everything. Keep one physical scale
  (target-free-normalized), show where typical speakers fall as a band, show the learner's own attempts on the
  same scale, and report the *size* of their contrast. Use personal anchors only when the anchor productions are
  independently verified.

![Normalization comparison](figures/fig08_normalization_comparison.png)

**How to read fig08:** each row is a normalization method. Left: segment macro F1 for each held-out speaker (grey dots)
and pooled (blue diamond). Right: where the method put the S/SH threshold relative to that speaker's own boundary,
in units of the speaker's S–SH gap (0 = perfect; grey band = within ±0.25). ⚠ marks methods that use the speaker's own
sibilants. **Notice** that only methods using the speaker's own hiss (N1, N6) pull every speaker into the grey band;
the target-free hybrid (N4+N2) gets 5 of 7 there. **Why it matters:** the gap between N4+N2 and N1 is roughly "what
calibration knows that anatomy and channel cannot explain" — personal articulation, dialect and session drift — which
is precisely the part a learner's errors live in.

### Exploratory results (measured, LOSO; pooled F1 with two-stage speaker+clip bootstrap 95% CI)

| Method | Uses learner's sibilants? | Pooled F1 | 95% CI | Δ vs none, 95% CI | Better than none | Worst speaker | Median / max \|threshold error\| (gaps) |
|---|---|---|---|---|---|---|---|
| N0 none (population threshold) | no | 0.766 | 0.61–0.87 | — | — | 0.25 (awb) | 0.38 / 1.20 |
| N3 sonorant-centroid scale (label-free) | no | 0.665 | 0.55–0.75 | −0.19 – −0.03 | 1/7 | 0.26 | 0.59 / 1.03 |
| N5 EQ from label-free non-hiss speech | no | 0.709 | 0.60–0.82 | −0.20 – +0.08 | 3/7 | 0.42 | 0.53 / 2.31 |
| N4 EQ from /f/, /θ/ | no (needs labels of /f θ/) | 0.810 | 0.66–0.91 | +0.02 – +0.07 | 6/7 | 0.31 (awb) | 0.20 / 0.93 |
| N2 vowel-formant (VTL) scale | no (needs vowel frames) | 0.830 | 0.67–0.95 | +0.03 – +0.11 | 6/7 | 0.32 (awb) | 0.09 / 0.88 |
| **N4+N2** EQ /f θ/ + VTL | no | **0.861** | 0.76–0.95 | +0.05 – +0.16 | **7/7** | 0.59 (awb) | 0.07 / 0.60 |
| N6 own hiss-median scale (label-free) ⚠ | **yes, unlabeled** | 0.902 | 0.84–0.96 | +0.01 – +0.32 | 5/7 | 0.74 (ksp) | 0.12 / 0.33 |
| N7 own 2-cluster (Otsu) split ⚠ | **yes, unlabeled** | 0.645 | 0.42–0.82 | −0.42 – +0.19 | 2/7 | 0.41 | 1.02 / 1.38 |
| N1 enrolment calibration ⚠ | **yes, labeled correct** | 0.925 | 0.88–0.97 | +0.05 – +0.33 | 7/7 | 0.81 (ksp) | 0.05 / 0.29 |

Per-speaker values: `results/normalization_loso.csv`; summary: `results/normalization_summary.json`.

![Scale proxies](figures/fig09_scale_proxies.png)

**How to read fig09:** each dot is a speaker; y is that speaker's true S/SH midpoint (diagnostic, from evaluation
labels); x is a quantity that needs no correct /s/ or /ʃ/. **Notice:** vowel formant spacing (left; larger = shorter
vocal tract) tracks the midpoint for 6 speakers (r = 0.81) but awb is far below the line; the label-free vowel-region
centroid (middle) carries no information (r = 0.07) — it measures voice quality and vowel mix, not sibilant
resonances; the speaker's own hiss median (right) tracks almost perfectly (r = 0.94) because it *is* mostly /s/ and
/ʃ/. **Why it matters:** the more a reference predicts a speaker's sibilant boundary, the more of the speaker's
sibilant behaviour it contains — and the more it would absorb a learner's error. With n = 7 these correlations are
illustrative only.

![Stress test](figures/fig06_stress_test_concealment.png)

Right panel (SYNTHETIC): as a simulated /s/ drifts towards /ʃ/, the share of /s/ shown as SH rises fastest with no
normalization (blue), more slowly with the own-hiss-median scale (aqua: at a drift of half the gap it shows 47% vs 73%),
and almost never with the own two-cluster split (orange). Target-free methods (N2, N4) are unaffected by construction
— their parameters never see the sibilants.

---

## Ranked proposals

### Rating summary

Scale: ●●● good / ●● moderate / ● poor (for "risk of misleading feedback" and "complexity", ●●● = low risk / low
complexity).

| Criterion | 1. Contrast-centred display on a fixed physical scale | 2. Target-free physical normalization (VTL + channel) | 3. Verified personal anchors | 4. Learned reference estimation |
|---|---|---|---|---|
| Generalization to unseen speakers | ●●● (no fitted boundary) | ●● (7/7 better than none; awb fails) | ●●● if enrolment is valid | ? (needs data) |
| Preserves genuine differences | ●●● (contrast size shown as is) | ●●● (never sees sibilants) | ● (stretches every gap to 1) | ●● (depends on inputs) |
| Risk of misleading feedback | ●●● | ●● (absolute bands can be wrong for unusual anatomy/dialect) | ● if unverified / ●● if verified | ● (opaque) |
| Real-time compute | ●●● (centroid + medians) | ●●● (one per-frame EQ multiply + a scale) | ●●● | ●●● at run time |
| Calibration data needed | none beyond prompted attempts | ~30–60 s of any speech (vowels, /f/) + optional device check | verified S and SH productions | as 2 |
| Applicability to deaf speakers | ●●● (Monsen; Todd; Reidy: contrast is the clinically relevant quantity) | ●● (vowels may themselves be atypical; untested) | ● unless clinician-verified | ● (training data would be typical speakers) |
| Implementation complexity | ●●● | ●● (formant tracking, EQ, sex/age-matched norms) | ●●● (exists) | ● |
| Strength of evidence | ●● (literature on contrast measures; none on this display) | ● (vowel/ASR precedent; our exploratory n=7) | ●● for typical adults (this repo) | ● |
| Continuous visual feedback | ●●● | ●●● | ●●● | ●● |
| Scales to other families | ●●● (any contrast) | ●● (channel part general; VTL part vowel/sibilant-specific) | ●●● | ●● |
| Status | Adapted (Haley 2010; Holliday 2015) + Novel display | Adapted (VTLN, CMN) | Established (this repo) | Novel hypothesis |

### 1. Contrast-centred display on a fixed physical scale (recommended primary design)

- **Reasoning.** The question a learner needs answered is "are my /s/ and /ʃ/ different, and is my /s/ moving the right
  way?" — not "does this frame cross a threshold that was fit to someone else?". Phase 1 showed within-speaker ranking
  is excellent (AUC ≥ 0.94) while thresholds transfer poorly; the literature shows contrast size (Monsen 1978; Todd et
  al. 2011; Reidy et al. 2017) and within-speaker overlap (Haley et al. 2010; Holliday et al. 2015) are the clinically
  meaningful quantities.
- **Physical intuition.** A /s/–/ʃ/ difference is a difference in front-cavity length. Showing it on an un-stretched
  frequency axis keeps "small difference" looking small.
- **Mathematics.** Work in log-frequency so that a vocal-tract scale factor becomes a shift:
  `ℓ = log2(centroid / 1 kHz)` (octaves above 1 kHz). For prompted attempts in the current session (the prompt, not
  the system, provides the intended label), keep robust summaries `m_S = median ℓ over recent S attempts`,
  `m_SH = median ℓ over recent SH attempts`, `s = pooled median absolute deviation`.
  Report **contrast** `Δ = m_S − m_SH` (octaves; illustrative: clb ≈ log2(6287/4336) = 0.54 octave, ksp ≈
  log2(4990/4150) = 0.27 octave — measured medians) and **separation** `d_r = Δ / s` (a robust Cohen's d), plus
  within-speaker **overlap** (share of attempts closer to the other cluster). Continuous trace = ℓ(t), smoothed.
- **Inputs:** live centroid; which sound was prompted. **Outputs:** trace on a fixed axis, the learner's own recent
  clusters as markers, Δ and d_r with uncertainty.
- **Assumptions:** the centroid ranks place within a speaker (supported for typical adults; single-case support in a CI
  user, Matthies et al. 1996); attempts are labelled by the prompt; a session is long enough for stable medians
  (§6.6 of CALIBRATION_ANALYSIS: ≥ 3–5 attempts each).
- **Failure cases:** a learner who produces the *same* wrong sound for both prompts shows Δ ≈ 0 — correctly; a learner
  who *swaps* the sounds shows Δ < 0 — correctly; but a large Δ does not prove either sound is target-like (both could
  be shifted) — that is what proposal 2's reference band is for. Gate errors (non-sibilant hiss) contaminate clusters.
- **Validation:** see NEXT_EXPERIMENT.md (Δ and d_r must decrease monotonically under graded synthetic contrast
  reduction and under self-recorded deliberate "lisped"/retracted productions; must agree with listener ratings in
  later participant work).

### 2. Target-free physical normalization: vocal-tract scale + channel equalization (recommended supporting component)

- **Reasoning.** Provides the *absolute* reference that proposal 1 lacks, using only information that cannot contain
  the learner's sibilant error.
- **Physical intuition.** (a) A longer vocal tract (and front cavity) lowers all resonances roughly proportionally →
  estimate a scale from vowel formants, whose spacing reflects tract length (Lammert & Narayanan 2015). (b) A microphone
  or processing chain multiplies the spectrum by a fixed curve → estimate that curve from sounds whose spectrum is
  roughly flat and not under training (/f/, /θ/; or a device check with a known sound), and divide it out (the CMN idea,
  Atal 1974).
- **Mathematics.** For speaker *k*: `G_k(f) = smooth_500Hz( L_k^{ref}(f) − L̄^{ref}(f) )` in dB, where `L^{ref}` is
  the long-term spectrum of reference frames (/f θ/) and `L̄` the population average; equalized power
  `P'(f) = P(f)·10^{−G_k(f)/10}`; centroid `c'` from `P'` over 1–8 kHz; scale `α_k = ΔF_k / ΔF̄`,
  `c'' = c' / α_k` (or `ℓ'' = ℓ' − log2 α_k`). ΔF = least-squares formant spacing from F1–F3 (Hz); units: c in Hz,
  G in dB, α unitless.
- **Inputs:** ~30–60 s of any speech (vowels for ΔF; some /f/, /θ/ for G — in production these labels come from
  prompts such as "say 'fifty-five'… " which contain no target sibilants). **Outputs:** normalized centroid;
  sex/age-matched population bands for /s/ and /ʃ/ on that scale.
- **Assumptions:** speaker differences relevant to sibilants are mostly a uniform frequency scale plus a fixed channel
  filter; /f θ/ spectra are similar enough across people to reveal the channel; formants are trackable.
- **Failure cases:** awb (channel EQ moved its threshold error only from 1.20 to 0.93 gaps; awb's /s/ may be genuinely
  retracted — a dialect or habit, which this method rightly does not "correct" but which then appears as an error);
  speakers whose vowels are atypical (deaf speakers: untested; Mildner & Liker 2008 found near-typical vowels but
  atypical sibilants in CI children — favourable for this method, but one study); children (formant tracking harder;
  /s/ energy above 8 kHz needs a wider-band input, Stelmachowicz et al. 2001).
- **Evidence strength:** low — VTLN/CMN are established for ASR and vowels; our sibilant check is exploratory, n = 7.
- **Validation:** NEXT_EXPERIMENT.md (cross-device recordings separate channel from speaker; held-out speakers only).

### 3. Verified personal anchors (keep, but only under a clinician/verification gate)

- **Reasoning.** Personal calibration is the best performer (0.925) and is not inherently concealing: when the
  enrolment is correct, it tracks later drift faithfully (fig06, aqua). The problem is *who certifies the enrolment*.
- **Design.** Accept personal anchors only if (a) a clinician or trained listener marks the enrolment productions as
  acceptable, and (b) they fall within the proposal-2 population band for this speaker (plausibility check). Never
  stretch the display to the personal gap; use the anchors to *move the reference band*, and still display contrast
  size in physical units (proposal 1).
- **Failure cases:** stale anchors (rms drifted 0.29 gaps within one recording day; CI users' contrasts change over
  months, Lane et al. 2007); short or unlucky enrolments (§6.6).
- **Status:** Established in this repo for typical adults.

### 4. Learned reference estimation (future; novel hypothesis)

- **Idea.** Train a regressor (not a classifier) to predict a speaker's expected /s/ and /ʃ/ spectra from
  target-free inputs (formants, f0, /f θ/ spectra, device fingerprint), on a large multi-speaker, multi-device corpus.
  This generalizes proposal 2 and McMurray & Jongman's (2011) "expectation" idea.
- **Why not now:** 7 speakers cannot train or validate it; training data would be typical speakers, so predictions
  for deaf speakers would encode typical-speaker relationships whose validity is unknown.

---

## Rejected (for use as the primary normalization)

| Approach | Why rejected | Evidence |
|---|---|---|
| Unsupervised two-class clustering of the learner's hiss (Otsu/GMM; cf. unsupervised MLLR) | Assumes the learner makes two classes; mixes in /z, tʃ, f/; adapts *to* the error | Pooled F1 0.645, threshold errors ≈ −1 gap for 5/7; hides ~all synthetic drift (fig06) |
| Scale by the learner's own median hiss (label-free) | Good accuracy (0.90) but self-referenced; depends on the phone mix of the text; absorbs ~half of a shift | fig06 right; r = 0.94 with true midpoint *because* it is mostly the target sounds |
| Channel EQ from long-term spectrum of all non-hiss speech (vowel-dominated CMN) | Vowel spectra are dominated by the glottal source (voice quality), not the channel; over-corrects | Pooled F1 0.709; bdl threshold error −2.3 gaps |
| Scale by the 1–8 kHz centroid of vowels/sonorants | Reflects voice quality and vowel mix, not sibilant resonances | r = 0.07 with sibilant midpoint; F1 0.665 |
| Stretch every speaker to a unit S–SH gap (current calibration) as the *display* | Erases contrast size, the clinically meaningful quantity; amplifies noise for weak-contrast speakers | §6.3–6.4 of CALIBRATION_ANALYSIS |
| Population logistic regression on absolute features (current `lr`) | Adds speaker-atypical dimensions; boundary misplaced for 3/7 | rms 0.35, slt 0.60, awb 0.45 despite AUC ≥ 0.99 |

---

## What these strategies cannot establish

- None of these numbers says anything about deaf speakers; all 7 speakers are typical-hearing adults reading aloud.
- F1 against dictionary labels measures agreement with *intended* categories, not pronunciation quality.
- The exploratory comparison was designed after seeing the data; it must be repeated on new speakers and devices
  before any claim of benefit.
