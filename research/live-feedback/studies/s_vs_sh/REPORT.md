# S vs SH: pretrained recognizer, direct measurement, or a trained specialist?

**Question.** Three ways of telling the hiss in "sip" (S, /s/) from the hiss in "ship" (SH, /ʃ/) were compared on the same
recordings. Which one should drive live visual feedback?

1. **The recognizer** (called the *generalist* in this report and the code): the app's pretrained phone recognizer, run
   offline and as an exact replay of the live stream.
2. **Direct acoustic measurement:** the *centroid*, the average frequency of the hiss, computed from the last 25 ms only.
3. **A trained specialist:** logistic regression on such measurements, trained and tested on different speakers.

Measured on 2026-12-20. Numbers come from [results/](results/), and `run_all.sh` regenerates most
of them. The exceptions are in [REPRODUCE.md](../../REPRODUCE.md#not-checked), with the rerun steps.

**Setup:**

- **Data:** 7 adult speakers of typical speech (4 US, 1 Canadian, 1 Scottish, 1 Indian English; 5 men, 2 women),
  2,857 clips, 6,823 labeled sounds (4,715 S, 2,108 SH).
- **Hardware:** Apple M4, 16 GB, torch 2.16 on the M4's built-in graphics processor (the MPS backend).

**Labels:** ARCTIC's labels are *dictionary* pronunciations, aligned automatically. They say what each word should
contain, not what each speaker actually produced.

---

## Level 1: plain-English takeaways

1. **The pretrained recognizer is the most accurate at naming the sound.** Live, it labels S vs SH correctly for
   0.960 macro F1, with no calibration and every speaker above 0.93. Its weakness is *timing and shape*: it answers in
   one-frame flashes, a median of 188 ms after the sound starts.
2. **Direct acoustic measurement is fast and continuous, but uncalibrated it isn't reliable across people.** The hiss
   centroid answers within about 40–65 ms and gives a value every 10 ms. Without calibration it scores 0.77, and only
   0.25 for one speaker whose recording muffles high frequencies.
3. **Per-person calibration closes most of that gap,** reaching 0.925. That is statistically indistinguishable from
   the live recognizer with 7 speakers. But it calibrates on the person's own *correct* S and SH, which deaf learners
   may not be able to produce.
4. **A trained specialist added nothing.** Logistic regression scored no better than the one-number centroid rule
   when both were calibrated (0.924 vs 0.925), and worse when neither was (0.75 vs 0.77). XGBoost is not justified.
5. **The two approaches disagree in an informative place.** In "street" and after r-coloured sounds, real /s/ shifts
   acoustically toward /ʃ/. The acoustic measure reports that shift; the recognizer reports the category "s". For
   pronunciation feedback, which one is "right" is a design question, not an accuracy question.

**Supported architecture, so far:** keep the generalist to decide *which* sound is happening. Add the direct acoustic
measurement to draw the fast, continuous trace. Don't train a specialist. This is the "routed pipeline", measured in
§4. How to calibrate without correct examples was studied next:
see [speaker_normalization](../speaker_normalization/README.md) and [calibration](../calibration/IDEAS.md).

---

## 1. Recognition: can each system tell S from SH?

**What we tried to discover.** Given a stretch of audio known to be S or SH, does each system pick the right one?

**What we measured, and how.** For each labeled S/SH interval, every system makes one forced choice. "No answer"
counts as a miss. We report **macro F1**: F1 is the harmonic mean of precision ("when it said SH, was it SH?") and
recall ("of the real SH, how many did it find?"), averaged over S and SH so the rarer SH counts equally.

**Uncertainty.** There are only 7 independent speakers, so the 95% intervals come from a **speaker-level bootstrap**:
resample the 7 speakers with replacement 2,000 times and recompute. Treating 6,823 segments as independent would make
the intervals far too narrow. ([results/uncertainty.json](results/uncertainty.json))

| System | Macro F1 | 95% CI (by speaker) | Worst speaker | Calibration needed? |
|---|---|---|---|---|
| Generalist, offline ⚠️ sees future audio | 0.984 | 0.978–0.990 | ksp 0.97 | no |
| **Generalist, live replay** | **0.960** | 0.946–0.971 | awb 0.93 | no |
| Centroid rule | 0.766 | 0.61–0.87 | awb **0.25** | no |
| **Centroid rule, calibrated** | **0.925** | 0.875–0.965 | ksp 0.81 | yes |
| Calibrated rule + smoothing | 0.907 | 0.861–0.946 | ksp 0.80 | yes |
| Logistic regression (trained) | 0.749 | 0.58–0.90 | rms **0.35** | no |
| Logistic regression + 7 band energies | 0.818 | 0.68–0.94 | rms 0.42 | no |
| Logistic regression, calibrated | 0.924 | 0.888–0.957 | ksp 0.86 | yes |

Paired differences, same bootstrap:

- **Live generalist minus calibrated rule:** +0.035. The 95% interval runs from −0.007 to +0.083, and the difference
  is positive in 94% of resamples. The generalist wins for 5 of the 7 speakers.
- **Calibrated logistic regression minus calibrated rule:** 95% interval −0.04 to +0.03. No difference.

**Why might this have happened?**

- *Generalist.* It was trained on 41 hours from many speakers, so speaker differences are already "baked in". It also
  uses up to 2 s of surrounding context, including the words. Part of its accuracy against *dictionary* labels may
  come from knowing which sound a word *should* contain (see §5).
- *Uncalibrated acoustics.* The centroid's absolute value depends on the vocal tract, the articulation *and* the
  microphone. awb's recording loses energy steadily above 4 kHz, which pushes all his hiss centroids down, so his /s/
  (3.9 kHz median) sits below most speakers' /ʃ/ (4.1–4.4 kHz).
- *Trained specialist.* The logistic regression learned weights from 5 training voices. It leaned on level and
  spread, which vary by speaker and recording, and that did not transfer. An example of **distribution shift**: the
  test speaker's features come from a different distribution than the training speakers'.

**What remains uncertain.** Seven typical adult speakers. Nothing here measures children, deaf speakers or cochlear
implant users. The labels aren't hand-checked.

## 2. Feedback quality: is the output usable as a live display?

| System | Frames inside S/SH with any answer | Accuracy when it answers | Within-sound SD of the 0–1 trace | Live delay to first correct answer, median / 90th pct | Never correct within sound + 100 ms |
|---|---|---|---|---|---|
| Generalist, live | **18%** | 98.9% | ~0 (single spikes) | **188 / 252 ms** | 12% |
| Centroid rule | 79% | 74% | 0.11 | 68 / 98 ms | 11% |
| Centroid rule, calibrated | 79% | 88% | 0.13 | **63 / 94 ms** | 1.4% |
| Calibrated rule + smoothing (α = 0.3) | 79% | 89% | **0.07** | 68 / 100 ms | 2.6% |
| Logistic regression, calibrated | 79% | 89% | 0.09 | 63 / 94 ms | 1.5% |

What this shows:

- **The generalist is right but mostly silent.** It says S or SH on only 18% of the frames inside those sounds,
  because CTC training (connectionist temporal classification) makes it emit each phone as a one- or two-frame spike.
  A held "sssss" therefore gives a flash, not a bar. Its "within-sound SD" is about zero only because there is
  usually just one value per sound. That isn't steadiness.
- **The acoustic trace is present but wobbly.** It gives a value on 79% of frames; the rest are gated out as
  "unknown", mostly at the edges of sounds. Its SD of about 0.13 on a 0–1 scale is visible wobble.
- **Smoothing halves the wobble** (0.13 → 0.07) for about 5 ms of extra median delay and 0.02 of F1. This is a cheap,
  tunable trade between steadiness and speed.
- **Not measured: glides and held sounds.** ARCTIC contains neither. A smooth trace also doesn't prove that it tracks
  the tongue. Testing that is what a self-recording session would add
  ([docs/RECORDING_GUIDE.md](../../docs/RECORDING_GUIDE.md)); it has not been done.

## 3. Routing: does each system fire on S/SH and nowhere else?

Measured on whole clips, so a missed detection shows up. Rates are per 100 labeled segments of each type.

| | Covers S/SH | False activations per minute of other speech | Fires on z / ʒ | on tʃ / dʒ | on f, θ, h… | on stops |
|---|---|---|---|---|---|---|
| Generalist offline | 96.3% | 1.5 | 6.9 | 1.2 | 0.02 | 0.04 |
| Generalist live | 96.2% | 1.7 | 7.6 | 1.1 | 0.13 | 0.05 |
| Acoustic gate alone | 99.0% | **60.1** | 68 | 87 | 16 | 20 |

The acoustic gate detects *loud, high-frequency hiss*, not S/SH. It fires on most z, ch, j and many stop releases,
because those really are hiss. The generalist knows the difference: its main confusion is z (the voiced partner of s,
with the same tongue position).

## 4. The routed pipeline, measured

The acoustic trace is shown only when the live generalist emits s or ʃ overlapping it:

- **Coverage:** 96.4%, the same as the generalist.
- **False activations:** 1.7 per minute, down from 60 for the acoustic gate alone.
- **The catch:** the confirmation arrives a median of **188 ms** after the sound starts (90th percentile 252 ms), and
  11% of S/SH are never confirmed in time.

So the routed pipeline is trustworthy but late. If the trace waits for confirmation, the learner sees it about 190 ms
late. The alternative is to draw it immediately as *provisional* and mark it confirmed or rejected when the
generalist answers. Articulate already uses that pattern for phones, with its committed/provisional split. Whether
provisional display helps or confuses deaf learners is a question for user testing, not this benchmark.

## 5. Where the two approaches disagree: context shifts /s/ toward /ʃ/

Share of dictionary-/s/ segments called "SH" ([results/s_context_breakdown.csv](results/s_context_breakdown.csv)):

| Context of the /s/ | n | Calibrated rule says SH | Generalist live says SH | Median acoustic position (0 = S, 1 = SH) |
|---|---|---|---|---|
| ordinary | 2,899 | 5.0% | 0.5% | 0.00 |
| before t (not tr) | 921 | 6.5% | 1.2% | 0.05 |
| before a rounded sound (w, oo, oh…) | 471 | 7.9% | 2.8% | 0.09 |
| **in s-t-r ("street")** | 194 | **11.3%** | 2.6% | **0.15** |
| **after r-colouring ("nurse", "her")** | 230 | **11.7%** | 0.4% | **0.19** |

**Observed:** in these contexts the hiss is measurably lower, and the acoustic rule calls about one in nine "SH". The
recognizer still says "s".

**Interpretation (a hypothesis, not established here):** coarticulation. Neighbouring sounds pull the tongue back
(the r and the tr cluster) or round the lips (w, oo), which lengthens the cavity in front of the tongue and lowers
the hiss. "S-retraction" in /str/ is a documented phenomenon in American English. Our labels can't tell whether these
speakers actually produced a more ʃ-like sound.

**Why it matters for the product:**

- The acoustic trace shows what the mouth did, and it doesn't know words.
- The recognizer reports which sound category was intended or heard, and it uses word context.

For pronunciation feedback that difference cuts both ways:

- The recognizer may hide a genuine error by "hearing" the expected sound.
- The acoustic trace may flag a normal, context-driven shift as an error.

Feedback will probably need context-aware targets. This is also why accuracy against dictionary labels can't be the
only criterion.

## 6. Real time ([results/timing.json](results/timing.json))

| | Compute per step | Delay from sound to value ready (excluding capture, network and screen) |
|---|---|---|
| Acoustic, 50 ms chunks (Articulate's current transport) | 0.12 ms per chunk | about 38 ms mean, 63 ms max |
| Acoustic, 10 ms chunks | 0.10 ms per chunk | about 18 ms mean, 23 ms max |
| Smoothing (α = 0.3) | – | +23 ms mean |
| Generalist on the GPU (MPS), 2 s window | 52 ms per decode clean (62 ms median under load) | 124 ms median per frame, 383 ms at the 95th percentile (frames from a stream's first 500 ms) |
| Generalist on CPU | 110 ms per decode | **can't keep up** with the 100 ms hop. Measured while another analysis was using the CPU, so treat it as approximate. |

## Recommendation

| Choice | Evidence |
|---|---|
| **Keep the recognizer**, for deciding which sound happened | Most accurate (0.960 live) with no calibration, 96% coverage, few false activations, rejects ch and most noise; z is its main confusion |
| **Add direct acoustic measurement**, for the trace | About 3× faster to a first correct answer (63 vs 188 ms median), a value on 79% vs 18% of frames, causal, 0.1 ms per chunk |
| **Don't train a specialist for S/SH** | Logistic regression didn't beat the one-number rule (calibrated: 0.924 vs 0.925), and it generalized worse without calibration |
| **Don't calibrate from a learner's unchecked S and SH** | The gain (0.77 → 0.93) needs correct S and SH. The normalization study showed that calibrating on wrong ones hides the error |

**What this evidence can't support:**

- Any claim about usability or benefit for deaf speakers.
- That a smooth trace reflects pronunciation quality.
- That the recognizer's confidence measures how S-like a sound is.
- That calibration will work for speakers whose S and SH are not distinct.

---

## Method

**Measurements.** Audio is 16 kHz. A 25 ms window moves in 10 ms steps and uses only past audio; a test changes the audio
after a moment and checks that no earlier value moves. The centroid is computed over 1–8 kHz. Spread, share of energy above
4 kHz, level, and share of energy in 1–8 kHz are also recorded.

**"Unknown" is an answer.** A frame that is too quiet, or mostly below 1 kHz, gets no S/SH verdict. The two cut-offs of this
*gate* are fitted on training speakers.

**From centroid to position.** The typical S centroid is 0 and the typical SH centroid is 1. A frame's position is where it
falls between them, clipped to 0–1. A position of 0.5 is halfway between the averages, not proof of a halfway tongue.

**Splits.** Leave one speaker out: each of the 7 is the unseen test speaker once, one other tunes, five train. Choices made
by eye used only two speakers, bdl and clb.

**Calibration ("enrolment").** The anchors come from a speaker's own first 20 sentences containing SH, about 60–90 s of
reading. Those sentences are excluded from scoring for every system.

**First correct answer.** Time from the labeled start of a sound to the first correct frame a live viewer could have seen,
including chunking, decode waits and inference. It is provisional: it ignores wrong answers shown earlier. It covers only
sounds answered correctly within the sound plus 100 ms. It excludes capture, network and screen.

**The recognizer is never used as ground truth.** Labels come from ARCTIC's alignments.

**The recognizer's training data** (from its model card): TIMIT, Buckeye, L2-ARCTIC, EpaDB, SpeechOcean, DoReCo and PSST,
about 41 hours. The ARCTIC speakers are not among them, but L2-ARCTIC reuses ARCTIC's sentences.

**Audit.** The normalization study rechecked the splits and scores. It reproduced every score and found no leakage that
inflates a result.

![Main benchmark](results/diagnostic.png)

*Top:* two example clips, with a spectrogram, each system's 0 (S) to 1 (SH) trace, and the recognizer's raw S+SH probability.
*Bottom:* macro F1 per system (grey dots are speakers) and live delay to the first correct answer.
*Notice:* the recognizer is a single dot per sound, while the centroid is a continuous line.
