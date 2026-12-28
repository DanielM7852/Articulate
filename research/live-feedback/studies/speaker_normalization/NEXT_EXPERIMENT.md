# The smallest useful next experiment (Phase 4)

*A design for review. No recordings were made. Later, the calibration study ran a version of Part A's simulated microphones
(its checks A and G): the /f θ/ correction was noisy and is no longer the leading option. See
[the appendix](../calibration/APPENDIX.md#3-the-checks).*

## Level 1 summary

We want to know two things before building anything:

1. **Does a target-free normalization remove recording-device differences?** That is, does it correct for the
   microphone, not the person?
2. **Does it keep a real pronunciation problem visible?** Personal calibration fails this test (see
   CALIBRATION_ANALYSIS §6.4).

The smallest experiment that answers both has two parts:

- **Part A** needs no new recordings: synthetic but physically realistic distortions of the existing ARCTIC audio.
- **Part B** is a ~30-minute self-recording by one or two consenting team members, using two or three devices at once,
  including deliberately "wrong" /s/ productions.

Neither part involves deaf participants, and neither can show benefit for them.

---

## Hypotheses

- **H1 (channel).** Equalizing each recording with the long-term spectrum of its non-sibilant hiss (/f/, /θ/) makes
  the normalized centroid of the *same utterance* agree across devices better than no normalization does.
- **H2 (preservation).** Under target-free normalization (N2, N4, N4+N2), a deliberately retracted or lowered /s/ is
  displayed as moved toward /ʃ/ by at least 80% of its physical shift (preservation ratio ≥ 0.8). Under calibration
  enrolled *on that same retracted /s/*, the displayed shift is at most 30% (expected concealment). This part checks
  that the test can detect concealment at all.
- **H3 (contrast measure).** The contrast Δ (octaves) and separation d_r (proposal 1 of NORMALIZATION_STRATEGIES)
  decrease monotonically as the produced contrast is reduced, for every speaker × device.
- **H0 (to beat).** No normalization does as well on cross-speaker threshold error as target-free normalization. On
  ARCTIC this is already rejected in exploratory form: 7/7 speakers better, pooled F1 0.77 → 0.86. It needs
  replicating on new speakers and devices.

## Variables

| Type | Variables |
|---|---|
| Independent | Normalization method {N0 none, N2 VTL, N4 /f θ/-EQ, N4+N2, N6 own-hiss (self-referenced comparison), N1 calibration enrolled on correct sounds, N1′ calibration enrolled on the deliberately shifted sounds}; device {laptop mic, phone, headset}; speaker; production condition {normal /s/, retracted /s/ (toward ʃ), dental/lisped /s/, normal /ʃ/, graded glides} |
| Dependent | (1) cross-device difference in normalized centroid for simultaneous recordings of the same utterance; (2) threshold error in gap units, and segment macro F1 for normal productions; (3) preservation ratio = displayed shift of the deliberate /s/ ÷ physical shift (same device, no normalization); (4) Δ and d_r per condition; (5) glide direction (Spearman ρ of trace vs time) |
| Controlled | Prompts, mouth-to-mic distance (20–30 cm, as in docs/RECORDING_GUIDE.md), room, gate (fixed from ARCTIC), feature extraction (`fricatives.acoustic`, unchanged) |

## Part A: no new recordings (CPU, about 1 hour of work, minutes of compute)

1. **Simulated devices.** Filter whole ARCTIC clips (targets *and* the /f θ/ reference frames) with fixed curves:
   - high-frequency roll-off of −6 and −12 dB above 4 kHz (awb-like),
   - a +6 dB/octave tilt,
   - a 6 kHz band limit.

   Recompute features. For each held-out speaker, measure how far each method's threshold error moves from its
   undistorted value. Under H1, N4 should cancel these curves almost exactly, because the filter scales target and
   reference frames alike. N0 shouldn't.
2. **Simulated contrast reduction (SYNTHETIC, not evidence about learners).** Warp the power spectrum of /s/ frames
   down in frequency by factors r ∈ {1.0, 0.95, 0.9, 0.85, 0.8} before computing features. This is more physical than
   the centroid shift used in `scripts/05`. Check the preservation ratio and the monotonicity of Δ for every method.
3. **Natural ambiguous cases in ARCTIC.**
   - The 28 /s/-before-postalveolar segments, which are probably assimilated. A method should show them as
     intermediate, not as clean /s/.
   - The speaker-level contrast ranking. Target-free methods already preserve it (Spearman ρ with raw contrast:
     N2 1.00, N4 0.96, N4+N2 0.93, measured). Calibration makes all contrasts identical by construction.

Rules: all population parameters come from training speakers (LOSO). Test-speaker parameters come only from that
speaker's non-target frames. The settings already fixed in `scripts/06` (500 Hz smoothing, /f θ/ reference, F1–F3
spacing) stay fixed. No tuning against held-out results.

## Part B: controlled self-recordings (about 30 min per person, CPU only, data stays local)

- **Who:** 1–3 consenting team members. This isn't participant research: it's a typical-hearing engineering check,
  reported as such.
- **Setup:** record **simultaneously** on 2–3 devices placed together, so speaker and moment are identical and only
  the channel differs. That's the only way to separate channel from speaker, which ARCTIC can't do.
- **Items** (extending docs/RECORDING_GUIDE.md):
  - the existing items (sustained s/ʃ, glides, words);
  - a 20 s **reference passage with no /s/, /ʃ/, /z/ or /tʃ/** for normalization, e.g. "fifty-five thin fathers fought
    for a free fifth". It's rich in /f θ/ and vowels and contains no sibilants;
  - **deliberate productions:** 5 × "sip" with a retracted /s/ (tongue pulled back toward /ʃ/), 5 × with a dental or
    lisped /s/, 5 × normal, with the order randomized.
- **Ground truth:** the *direction* of each deliberate change is known from the instruction. The *size* isn't, and
  self-produced errors aren't the same as the errors of a deaf learner.
- **Analysis:** population parameters come from all 7 ARCTIC speakers. Device EQ and VTL come from the reference
  passage on the same device. N1′ enrols on the deliberate productions. Report every speaker × device individually.

## Statistics

- **Units of analysis:** take (for preservation), utterance pair (for cross-device agreement), speaker (for any
  generalization claim). With 1–3 people, report per person, with clip-level bootstrap CIs within person. **Make no
  population inference.**
- **Cross-device agreement:** a Bland–Altman analysis (mean difference and 95% limits of agreement, in octaves) of the
  normalized centroid per utterance between devices, and the intraclass correlation (ICC) across devices.
- **Preservation:** the preservation ratio with a bootstrap CI over takes.
- **Part A:** per-speaker results, a sign count over 7 speakers, and the paired two-stage bootstrap already implemented
  in `scripts/common.py`.

## Success and failure criteria (fixed in advance)

| Criterion | Success | Failure → action |
|---|---|---|
| Channel (Part A simulated devices) | N4 keeps every speaker's threshold error within ±0.1 gaps of its undistorted value for all 3 curves | Otherwise the /f θ/ reference doesn't capture the channel → drop N4 |
| Channel (Part B real devices) | Between-device limits of agreement shrink by ≥ 50% vs N0 | < 25% → channel is not the dominant cross-device factor, or /f θ/ is a poor probe |
| Preservation (A2, B) | Target-free methods' ratio ≥ 0.8; N1′ ≤ 0.3 | If target-free < 0.5 → normalization itself compresses real differences → reject |
| Contrast monotonicity | Δ decreases with every reduction step for every speaker × device | Any reversal → Δ isn't yet a trustworthy feedback quantity |
| Cross-speaker threshold (A, ARCTIC) | N4+N2 better than N0 for ≥ 6/7 speakers (replication on new filters) | — |

## Compute and complexity

Everything is CPU-only and seconds to minutes. There are no trained models. About 300–400 lines of new analysis code
in this research directory, reusing `scripts/common.py` and `fricatives.acoustic`. No change to the benchmark pipeline
is required. Part B adds a reference passage and deliberate items to the recording prompts, which would need a change
to `fricatives/selfrec.py` or a separate script. **Not to be done until reviewed.**

## What this experiment can't show, and what eventually needs participant research

- **Deaf and hard-of-hearing speakers, CI users, children.** Whether their vowels and /f θ/ give valid normalization
  parameters, whether their sibilant errors look like our deliberate ones, and whether the display helps. Todd et al.
  (2011) and Reidy et al. (2017) suggest lowered /s/ and shallower dynamics are typical in CI children. Testing that
  needs ethics approval, consent procedures and accessible protocols.
- **Independent perceptual evaluation.** Blinded ratings by trained listeners (e.g. SLPs), to establish that the
  acoustic contrast measures track perceived correctness. Holliday et al. (2015) show this link exists in typical
  children.
- **Wider bandwidth.** A 44.1/48 kHz acoustic path, to capture /s/ energy above 8 kHz, which matters most for female
  and child talkers (Stelmachowicz et al. 2001). It needs a corpus with phone labels at that rate.
- **Learning outcomes, generalization and retention.** These are the weak spot of the biofeedback literature (Sugden
  et al. 2019; McAllister Byun et al. 2017), and they need longitudinal, controlled designs.
