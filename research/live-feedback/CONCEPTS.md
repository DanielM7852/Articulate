# Concepts: the speech science behind the measurements

For readers who know data but are new to acoustics, phonetics and signal processing. Look terms up here; read
[GLOSSARY.md](GLOSSARY.md) first if you only need a one-line meaning.

Numbers marked **measured** come from our studies (CMU ARCTIC, 7 adults with typical speech, reading). Numbers marked
**illustrative** were made up to explain an idea. "Router" and "generalist" both mean the pretrained phone recognizer.

---

## 1. How sound works

**Sound is a travelling wobble in air pressure.** Something vibrates or disturbs the air: vocal folds, or air rushing
through a gap. That makes tiny pressure ups and downs that travel to the ear or microphone at about 343 m/s.

Two ways to make speech sound matter for us:

- **Periodic sound.** It repeats regularly, like the vocal folds buzzing in a vowel. It has a pitch.
- **Noise.** It's irregular and doesn't repeat, like the turbulent hiss of /s/. It has no pitch, but it does have
  "colour": more energy at some frequencies than others.

S and SH are both noise. Everything in this project is about the *colour* of that noise.

## 2. Frequency, amplitude and energy

**Frequency** is how fast the pressure wobbles, in hertz (Hz), meaning cycles per second. Humans hear about
20 Hz–20 kHz. Speech energy sits mostly below 8 kHz, but /s/ reaches past it.

**Amplitude** is how big the wobble is. **Energy, or power,** grows with amplitude squared.

**Decibels (dB)** are a log scale for power ratios: `10·log10(P / P_ref)`. +10 dB means 10× the power, and +3 dB about
2×. **dBFS** (dB relative to digital full scale) uses the loudest possible digital value as the reference, so speech
sits around −20 to −40 dBFS.

- **Measured:** /s/ frames sit around −24 to −29 dBFS in ARCTIC. Our gate requires at least −40 dBFS.
- **Caveat:** an absolute dBFS value depends on microphone gain and distance. Only differences in dB carry meaning on
  their own.
- **DS analogy:** a log-transform of a skewed, multiplicative feature.

## 3. How humans produce speech

Speech is a **source** shaped by a **filter**. This is the *source–filter model*:

- **Source:** what makes the raw sound. It can be the vocal folds vibrating (voicing, the buzz in vowels, /z/ and
  /ʒ/), turbulence where air squeezes through a narrow gap (frication, the hiss in /s/, /ʃ/, /f/), or both.
- **Filter:** the air spaces of the throat and mouth (the **vocal tract**) resonate. Like blowing across bottles of
  different lengths, they boost some frequencies and damp others. **Moving the tongue, lips and jaw changes the shapes
  and lengths of these spaces, which changes which frequencies are boosted.**

The causal chain the whole project rests on:

`what the mouth does → the shape of the cavities → which frequencies resonate → the spectrum → our measurements`

**Caution:** the chain is many-to-one. Different mouth shapes can produce nearly the same sound (Atal et al. 1978). So
no single acoustic number tells us exactly what the tongue did.

## 4. Phonetics and the International Phonetic Alphabet (IPA)

**Phonetics** studies speech sounds physically: how they're made, their acoustics, and how they're perceived.
**Phonology** studies how a language uses sounds as categories. A **phoneme** is a sound category that distinguishes
words: /s/ vs /ʃ/ is the difference between "sip" and "ship".

The **IPA** gives one symbol per sound:

- /s/ is the "s" in *sip*; /ʃ/ is the "sh" in *ship*
- /z/ as in *zip*; /ʒ/ as in *measure*
- /tʃ/ as in *chip*; /dʒ/ as in *jet*

Slashes /…/ mark categories; brackets […] mark what was actually produced.

**Why it matters here:** the pretrained recognizer outputs IPA symbols, 79 of them for KoelLabs. The labels we test
against are *dictionary* phonemes, which is not the same as what each speaker produced. See §15.

## 5. Vowels and consonants

- **Vowels:** the vocal tract is open and the vocal folds buzz. The energy is mostly below about 3 kHz, shaped into
  **formants** (§12).
- **Consonants:** the tract is narrowed or closed somewhere. The main families:
  - **stops** (p, t, k), a full closure and then a burst
  - **nasals** (m, n), air through the nose
  - **approximants** (l, r, w, y)
  - **fricatives** (§6)
- **Measured:** our gate's hiss-share test rejects almost all vowel, nasal and approximant frames (only about 2% pass)
  because their energy sits below 1 kHz. It still passes about 20% of stop segments, because a stop's release burst is
  a short hiss.

## 6. Fricatives and sibilants

A **fricative** forces air through a narrow gap, and the turbulence makes hiss: f, θ ("th"), s, ʃ, h, plus voiced v,
ð, z, ʒ. **Sibilants** (s, ʃ, z, ʒ) are the loud, high-pitched ones. A grooved tongue aims a fast jet at the teeth,
and that obstacle boosts the noise.

**/s/ vs /ʃ/, physically:**

| | /s/ ("sip") | /ʃ/ ("ship") |
|---|---|---|
| Where the narrow gap is | just behind the upper teeth (alveolar) | further back (postalveolar), tongue domed |
| Lips | spread or neutral | often rounded and protruded |
| Space in front of the gap ("front cavity") | short | longer |
| Where the hiss energy peaks | high, about 4.5–8+ kHz | lower, about 2.5–4.5 kHz |
| **Measured** median centroid (1–8 kHz band) | 3.9 kHz (awb) to 6.3 kHz (slt) | 2.7 kHz (awb) to 4.4 kHz (slt) |

**Why a longer cavity sounds lower:** a resonating space reinforces sound whose wavelength fits it. Longer space,
longer wavelength, lower frequency.

**Coarticulation** means neighbouring sounds overlap, so each is coloured by its neighbours. **Measured** (section 5 of
the [S/SH report](studies/s_vs_sh/REPORT.md)):

- /s/ after an r-coloured sound ("her", "nurse") sits at median position 0.19 on our 0 (S) → 1 (SH) scale.
- /s/ in "str" ("street") sits at 0.15.
- Ordinary /s/ sits at 0.00.

Rounding and tongue retraction from the neighbours lengthen the front cavity. "S-retraction" in /str/ is a documented
pattern in American English. **Assimilation** is the extreme case: /s/ before /ʃ/ ("this shop") is often fully [ʃ].

**Voicing:** /z/ and /ʒ/ use the same tongue positions as /s/ and /ʃ/, plus vocal-fold buzz. **Measured:** our
hiss-only gate fires on 68% of /z/ segments. The pretrained recognizer's main S/SH confusion is also /z/, at 7.6%.

## 7. Audio sampling and digital signals

A microphone turns pressure into voltage. The computer **samples** it, at 16,000 times per second (16 kHz) in our
case.

- **Nyquist limit:** sampling at rate `fs` can only represent frequencies up to `fs/2`, which is 8 kHz here. Energy
  above that would fold back as fake low frequencies (**aliasing**), so recorders filter it out first. That's the sharp
  "cliff" near 7.5–8 kHz in most ARCTIC spectra.
- **Why it matters (measured):** clb's and slt's /s/ centroid is about 6.3 kHz, close to our 8 kHz ceiling. Their real
  /s/ energy extends higher, and we can't see it (Stelmachowicz et al. 2001: women's and children's /s/ need about
  9 kHz). A 44.1 or 48 kHz acoustic path would keep it. That's a cheap future upgrade, untested so far.
- **DS analogy:** image resolution. **Where it breaks:** detail above the limit doesn't blur; it aliases.

## 8. Fourier transforms and frequency analysis

**Intuition:** any short sound can be written as a sum of sine waves at different frequencies. The **Fourier
transform** finds how strong each one is. The **spectrum** is the result: energy per frequency, a "histogram of
pitches" for that moment.

**How we compute it** (`fricatives/acoustic.py`):

1. Take a 25 ms **frame**, which is 400 samples.
2. Multiply it by a **Hann window**, a smooth bump that avoids false edges.
3. Run an **FFT** (fast Fourier transform) with 512 points. That gives 257 bins, 31.25 Hz apart.
4. Square the magnitudes to get power.
5. Move 10 ms forward (the **hop**) and repeat.

**Trade-off:** a longer frame gives finer frequency detail but blurs timing, and a shorter one does the opposite. This
is a form of the time–frequency uncertainty principle. 25 ms is the standard compromise for speech.

**Causality, our design rule:** the frame stamped at time *t* uses only audio from (*t* − 25 ms, *t*], so nothing ever
looks into the future. A test checks this.

## 9. Spectrograms

A **spectrogram** stacks the spectra of successive frames side by side:

- **x-axis:** time
- **y-axis:** frequency
- **darkness:** energy

**How to read ours** ([results/diagnostic.png](studies/s_vs_sh/results/diagnostic.png), top row):

- Vowels show horizontal bands (formants) below about 3 kHz.
- /s/ is a dark smear in the top third (about 4–8 kHz).
- /ʃ/ is a smear that starts lower (about 2–3 kHz).
- Silence is white.
- awb's spectrogram (right) is visibly greyer at the top: his recording loses high frequencies.

## 10. Acoustic feature extraction

A **feature** is a number computed from each frame that summarizes something useful, the same as feature
engineering in machine learning. Ours, per 25 ms frame, every 10 ms:

| Feature | What it is | Unit | Why |
|---|---|---|---|
| level_db | loudness | dBFS | gate out silence |
| fric_frac | share of energy in 1–8 kHz | 0–1 | hiss vs vowel/nasal |
| centroid | balance point of the spectrum within 1–8 kHz (§11) | Hz | the main S↔SH cue |
| spread | width of the energy around the centroid | Hz | spectrum peaked vs flat |
| hf_frac | share of 1–8 kHz energy above 4 kHz | 0–1 | a cruder S↔SH cue |

**The gate**, also called an **abstention** or **reject option**: classify only frames that are loud enough
(≥ −40 dBFS) and hiss-dominated (fric_frac ≥ about 0.4). Everything else is "unknown". It's tuned on training speakers.

## 11. Spectral moments and spectral centroid

1. **Intuition:** the centroid is the spectrum's balance point. Cut the spectrum out of cardboard; the centroid is
   where it balances.
2. **Physical:** where in frequency the hiss energy sits on average. It's lower when the front cavity is longer, as
   in /ʃ/.
3. **Example (illustrative):** energy only at 2 kHz (power 1), 4 kHz (power 2) and 6 kHz (power 1). The centroid is
   (2·1 + 4·2 + 6·1)/4 = 4 kHz. Double the 6 kHz power and it becomes 22/5 = 4.4 kHz.
4. **Formula:** `centroid = Σ f·P(f) / Σ P(f)`, over bins with 1 kHz ≤ f ≤ 8 kHz.
5. **Units:** f in Hz; P is power in arbitrary units, which cancel; the result is in Hz.
6. **Measured:**
   - Within each speaker, the centroid ranks S above SH almost perfectly. Segment-level ROC-AUC (area under the
     receiver operating characteristic curve) is 0.94–0.999.
   - Across speakers the values shift a lot: awb's /s/ (3.9 kHz) sits below most speakers' /ʃ/ (4.1–4.4 kHz).
7. **Limitations:**
   - It's moved by anything that tilts the spectrum: lips, jaw (Iskarous et al. 2011), anatomy, the microphone.
   - It depends on the band edges.
   - Shadle (2023) argues moments are imperfect fricative descriptors.

**The four spectral moments** (Forrest et al. 1988; Jongman et al. 2000) treat the normalized spectrum like a
probability distribution over frequency:

- mean, which is the centroid
- standard deviation, which is the spread
- skewness
- kurtosis

**DS analogy:** the centroid is E[f] under p(f) = P(f)/ΣP. **Where it breaks:** P(f) isn't a probability of
anything. It's a convenient summary, not a statistical model.

## 12. Formants and resonance

In vowels, the vocal tract acts like a tube that resonates at a few frequencies, the **formants** F1, F2, F3.

- **Simple model:** a uniform tube closed at the vocal folds and open at the lips gives `F_n = (2n − 1)·c / (4L)`.
- **Example (illustrative):** with L = 17.5 cm and c = 35,000 cm/s, the formants are 500, 1,500 and 2,500 Hz. A 14 cm
  tract gives everything 25% higher.
- **Why it matters:** formant spacing estimates **vocal-tract length (VTL)**. It's estimated from vowels, never from
  the S/SH sounds a learner may be getting wrong.
- **Measured** (crude estimate from linear predictive coding, LPC): about 14 cm for the two women and 16–17 cm for the
  men. Rescaling centroids by vowel formant spacing fixed most of the women's threshold offset (clb 0.84 → 0.99) but
  not awb's.

**LPC** is linear prediction: an autoregression on samples whose fitted resonances give the formants. It's unreliable
for nasals and fricatives.

## 13. Speaker variability

Two speakers saying "the same" sound differ because of:

- **anatomy:** vocal-tract length, teeth, palate
- **habitual articulation and dialect**
- **recording chain:** microphone, distance, room
- **session:** fatigue, time of day

**Measured:**

- In segment-level centroids, *speaker* accounts for about 50% of the variance, *S vs SH* about 38%, and phonetic
  context about 1.4%. These are rough shares, sensitive to the order of the decomposition.
- **The speaker effect is larger than the contrast we're trying to show.**
- ARCTIC has one session per speaker, so anatomy, habit, dialect and microphone **can't be separated**.
- awb's whole recording, including /f/ and /θ/, is 8–11 dB weaker at high frequencies, which suggests the channel but
  doesn't prove it.
- rms's S/SH midpoint drifts within his recording day.

**DS analogy:** **distribution shift** across groups. Each speaker is a different domain. **Where it breaks:** some of
the "shift" is the very thing a learner needs to see (§14).

## 14. Speaker normalization and calibration

**Normalization** makes measurements from different speakers comparable.

- **Intrinsic** methods use only the token being judged.
- **Extrinsic** methods use the speaker's other tokens (Lobanov 1971; for vowels, extrinsic methods win: Adank et
  al. 2004).
- **DS analogy:** a per-group `StandardScaler`.

**Our calibration** is per speaker: `position = (c_s − centroid) / (c_s − c_sh)`. It's anchored on that speaker's own
median S and SH.

**Key facts (measured):**

1. **Calibration moves the threshold; it adds no information.** It's a shift-and-stretch, an affine transform. That
   can't change ROC-AUC, which only depends on ranking. Measured max |ΔAUC| = 0.0. F1 rose from 0.77 to 0.93 because
   the threshold landed in the right place for each speaker. This is the difference between **separability** (is the
   information there?) and the **decision boundary** (is the line in the right place?).
2. **Self-referenced calibration can hide errors,** much like target leakage.
   - **Synthetic stress test:** shift a speaker's /s/ 80% of the way toward /ʃ/, in both enrolment and practice. The
     true gap falls from 1,175 Hz to 233 Hz, but the calibrated display still shows 0.85 of a full gap.
   - Calibration also stretches every speaker's contrast to the same size. Contrast size is what the cochlear implant
     and child literature links to intelligibility (Todd et al. 2011; Reidy et al. 2017; Holliday et al. 2015).
3. **Target-free normalization helps but doesn't close the gap.** This was exploratory (n = 7, designed after seeing
   the data):
   - **Equalising the recording using /f θ/ plus scaling by vowel formants:** F1 0.86, better than none for all 7
     speakers, but awb still 0.59.
   - **Scaling by the speaker's own hiss:** 0.90, but it hides about half of a learner's error.
   - **Unsupervised two-cluster split:** 0.64, and it hides almost all of it.

**Channel equalization (EQ)** and **cepstral mean normalization (CMN):** a microphone multiplies the spectrum by its
frequency response, `P_rec(f) = |H(f)|²·P_true(f)`. In dB, that's an additive offset, which averaging can estimate and
remove (Atal 1974). We estimate it from /f θ/, which assumes those sounds are similar for everyone.

## 15. Speech recognition versus pronunciation feedback

| | Speech recognition | Pronunciation feedback |
|---|---|---|
| Question | Which word or phone was *meant*? | What did the mouth *do*, and how close is it to the target? |
| Errors it forgives | accents, sloppy articulation (good for transcription) | none: the error *is* the signal |
| Uses context? | yes, heavily (helps accuracy) | risky (can "hear" the expected sound) |

**Our pretrained recognizer** is KoelLabs XLSR-English-01: wav2vec2 with a **CTC** (connectionist temporal
classification) output.

- **How CTC behaves.** CTC training only rewards getting the *sequence* of phones right, not their timing. The model
  learns to output "blank" most of the time and emit each phone as a 1–2 frame **spike**.
- **Measured:**
  - It answers S or SH on only 18% of frames inside those sounds.
  - It's 99% right when it does answer.
  - Macro F1 is 0.960 live, with no calibration.
- **P(ʃ) = 0.5 means the model is torn between two labels,** not that the sound is halfway between them.
- **Measured disagreement:** in "street" and after r-sounds, the acoustic measure shows /s/ shifted toward /ʃ/. The
  calibrated rule calls about 11% of those /s/ "SH"; the recognizer calls 0.4–2.6% of them "SH". The recognizer
  reports the category, while the acoustic measure reports the physical shift. Neither is "the truth" for feedback.

**Goodness of Pronunciation (GOP)** (Witt & Young 2000) scores pronunciation from recognizer probabilities. It measures
the model's confidence in the intended phone, not continuous articulatory quality.

## 16. Real-time audio processing

**Latency** is the delay from the sound happening to the value being ready. It's a sum of waits.

| Source | Acoustic centroid | Pretrained recognizer, live |
|---|---|---|
| Audio arrives in chunks (Articulate: ~50 ms) | 0–50 ms | 0–50 ms |
| Analysis window | 12.5 ms (a 25 ms window describes its centre) | 2 s window; each frame sees only 0–100 ms of future audio |
| Waiting for the next analysis | 0 (every 10 ms) | 0–100 ms (decodes every 100 ms) |
| Compute, measured on an Apple M4 | 0.1 ms per chunk | 52 ms per decode on the GPU; 110 ms on CPU, too slow for a 100 ms hop |
| **Measured** typical delay | about 38 ms (about 18 ms with 10 ms chunks) | median 124 ms per frame; first correct answer a median 188 ms after the sound starts |

**Smoothing:** an **exponential moving average** (EMA), `y[t] = α·x[t] + (1 − α)·y[t−1]` (pandas `ewm`).

- **Measured:** with α = 0.3 it halves the trace's wobble (SD 0.13 → 0.07 on a 0–1 scale) for about 5 ms of extra
  median delay.
- **Rule of thumb:** it adds about (1 − α)/α frames of lag.

**Offline vs live:** offline means the whole clip at once, and the model sees the future, which is impossible live.
**Measured:** the recognizer scores 0.984 offline and 0.960 live. Offline numbers are always an upper bound.

## 17. Relevant mathematical foundations

- **Weighted mean and standard deviation:** these are the centroid and spread (§11).
- **Logistic regression:** `p(SH) = 1 / (1 + e^−(w·x + b))`, a weighted vote squashed into a probability.
  - **Measured:** it added nothing over the one-number rule (0.924 vs 0.925 calibrated).
  - It ranked better for some speakers (AUC 0.976 vs 0.939 for ksp) but placed its threshold worse when uncalibrated
    (rms F1 0.35 at AUC 0.999).
- **ROC-AUC:** P(a random SH scores above a random S). It measures ranking, is threshold-free, and is unchanged by any
  increasing transform.
- **Macro F1:** the harmonic mean of precision and recall, averaged over S and SH.
- **Cohen's d:** `(mean₁ − mean₂) / pooled SD`. If both classes are normal with equal SD, AUC = Φ(d/√2).
- **Overlap coefficient:** the shared area under two density curves.
- **Leave-one-speaker-out (LOSO):** `GroupKFold` with groups = speakers.
- **Speaker-level (cluster) bootstrap:** resample *speakers*, not segments.
  - Segments from one speaker are correlated, so treating them as independent makes intervals far too narrow.
  - **Measured:** live recognizer minus calibrated rule = +0.035, 95% CI −0.007 to +0.083. With 7 speakers, that
    difference isn't established.
- **Sign test:** "better for 7 of 7 speakers" gives p = 0.016; "5 of 7" gives p = 0.45.

## 18. Glossary

Moved to [GLOSSARY.md](GLOSSARY.md#speech-and-measurement-terms).

## 19. Research references

All references below were checked against Crossref or PubMed by the normalization study. Full entries, including
populations, methods, limitations and relevance, are in
[studies/speaker_normalization/LITERATURE_REVIEW.md](studies/speaker_normalization/LITERATURE_REVIEW.md), which
covers 48 references. References for the other sound categories (49, Crossref-verified) are in
[studies/phonetic_buckets/LITERATURE_REVIEW.md](studies/phonetic_buckets/LITERATURE_REVIEW.md).

- **Fricative acoustics:**
  - Forrest, Weismer, Milenkovic & Dougall 1988, JASA 84(1), doi:10.1121/1.396977
  - Jongman, Wayland & Wong 2000, JASA 108(3), doi:10.1121/1.1288413
  - Shadle 2023, JASA 153(2), doi:10.1121/10.0017231
- **Contrast in deaf, cochlear implant and child speakers:** Monsen 1978; Todd et al. 2011; Reidy et al. 2017;
  Holliday et al. 2015; Lane et al. 2007; Matthies et al. 1996
- **Normalization:** Lobanov 1971; Adank et al. 2004; Atal 1974 (CMN); Lammert & Narayanan 2015 (VTL)
- **Production and acoustics:** Atal et al. 1978 (many-to-one mapping); Iskarous et al. 2011 (jaw and sibilants);
  Stevens 1989 (quantal theory); Stelmachowicz et al. 2001 (bandwidth for /s/)
- **Feedback and assessment:** Witt & Young 2000 (GOP); Sugden et al. 2019 (biofeedback review)
- **Our model:** Metzger et al., "Scaling Human and G2P Supervision for Robust Phonetic Transcription", Interspeech
  2026, arXiv:2606.16019 (KoelLabs XLSR-English-01)

## 20. Beyond S/SH: the other sound categories

From the phonetic-buckets study ([studies/phonetic_buckets/REPORT.md](studies/phonetic_buckets/REPORT.md)). **Measured** numbers here come from `studies/phonetic_buckets/results/` (CMU ARCTIC, 7 typical adults reading). Bracketed references like [L27] point to [studies/phonetic_buckets/LITERATURE_REVIEW.md](studies/phonetic_buckets/LITERATURE_REVIEW.md).

### 20.A. Three ways to describe a consonant: manner, place, voicing

Every consonant can be described by three independent features:

- **Manner** is *how* the air is obstructed: a full stop (p, t), a narrow hiss (s, f), a stop released into a hiss
  (ch), a nasal hum (m), or a gentle narrowing (w, r). The project's six categories ("buckets") are manner classes.
- **Place** is *where* the obstruction is: the lips (p, m, f), the ridge behind the teeth (t, s, n), the soft palate
  (k, ng).
- **Voicing** is whether the vocal folds buzz (z, b, v) or not (s, p, f).

**DS analogy:** three categorical columns that together index a phone, like (manner, place, voicing) →
consonant. **Where it breaks:** the columns are not independent in real speech. Voicing changes how long the
preceding vowel lasts (§20.D), and place changes the vowel's resonances next to it.

**Why it matters:** a bucket only fixes manner. The other two features cut across buckets, so the ribbon needs a way
to show them that doesn't depend on the bucket. **Measured:** one periodicity cue separates voiced from voiceless about
equally in fricatives (within-speaker AUC 0.86), stops (0.83) and affricates (0.83).

### 20.B. Visemes: what a lip-reader can see

A **viseme** is a group of sounds that look the same on the face. /p b m/ look alike (lips close), /f v/ look alike
(lip to teeth). /t d n s z/ mostly look alike, because the tongue is hidden [L1].

- What's visible is mostly *place* at the front of the mouth. Voicing and nasality are invisible [L2].
- People who lost hearing early are often better lip-readers than hearing people [L4, L5].

**Design rule that follows (reasoning):** a visual feedback display for deaf learners should spend its space on what
the face hides: voicing, nasality, and tongue positions behind the teeth.

### 20.C. Voice-onset time (VOT)

**Intuition:** in "pie", there's a puff of air after the lips open before the voice starts. In "buy", the voice
starts almost at once. That delay is the **voice-onset time** [L16].

- Units: milliseconds from the release burst to the start of vocal-fold vibration.
- Typical English: long (aspirated) for p/t/k, short for b/d/g.
- **Why it matters:** the difference in VOT between /t/ and /d/ was one of two measures that together explained about
  70% of deaf adolescents' intelligibility [L27].
- **Measured (crude):** the time from our detected release to the end of the labeled stop separates voiceless from
  voiced stops at a within-speaker AUC of 0.75. ARCTIC's boundaries are too coarse for a true VOT.

### 20.D. Vowel length as a voicing cue

In English, vowels are longer before voiced consonants ("bead" vs "beat"). Listeners use this. They will hear a
final consonant as voiceless after a short vowel even when the consonant itself is voiced [L15, L14].

**Where the meter breaks:** a periodicity meter on the consonant misses this cue entirely, because it lives in the
*vowel*.

### 20.E. Release bursts, unreleased stops, flaps and glottal stops

- A **release burst** is the brief noise when a stop's closure opens: a few milliseconds of broadband "click".
- An **unreleased stop** keeps the closure (the "p" at the end of "cap" said quietly). It's normal in English,
  especially before consonants [L19].
- A **flap** [ɾ] is the quick tap of the tongue in American "water" or "ladder": voiced, very short, no burst [L20].
- A **glottal stop** [ʔ] is a closure of the vocal folds themselves, as in "uh-oh". American English uses it for /t/
  ("button", "right ankle") [L21] and sometimes at the start of a vowel.

**Measured:**

- A simple burst detector finds releases on 98% of /k/ before vowels but only 18% of /b/ (fig05).
- The recognizer outputs a flap for 11% of /t/ before vowels.
- 72% of the recognizer's "stop" false alarms are glottal stops landing on vowel onsets.

### 20.F. Formant transitions and the nasal murmur

- When a consonant meets a vowel, the vowel's resonances **glide** from where the consonant left them. These
  **formant transitions** carry place information (b vs d vs g) [L17].
- A **nasal murmur** is the hum during m, n or ng. Sound leaves through the nose, the main resonances are low (low
  F1), and there is an **antiformant**: a frequency the side-branch of the mouth *removes* energy at [L23].
- **Measured:**
  - Nasal vs vowel is easy from F1 (within-speaker AUC 0.96).
  - Nasal place from the steady murmur is weak (n vs m 0.72; n vs ng at or below chance).
  - The transition into the next vowel does a bit better (0.74), as [L24] found.
- **Where LPC breaks:** our formant estimator models only resonances, not antiformants, so it can't see what makes
  m, n and ng different.

### 20.G. Diphthongs and "steady" vowels that move

A **diphthong** (the vowel in "bike", "how", "boy") glides from one vowel position to another. But even "steady" vowels
drift, and listeners use the drift [L8].

**Measured:** the median 20%→80% path, in natural-log formant units, is 0.43 for "bike" and 0.62 for "boy", vs
0.14–0.22 for steady vowels. Path length separates "bike" from "father" at AUC 0.85.

**DS analogy:** a time series rather than a point. **Where it breaks:** the path's end is not the held vowel. Natural
"bike" stops short of a held "ee" [L9].

### 20.H. F3 and the English r

**American /r/** is made with very different tongue shapes, bunched or curled back, that sound alike [L26]. What they
share acoustically is a **very low third formant (F3)**. That's why /r/ biofeedback displays show F3 [L39].

**Measured:** F3 separates l from r at a within-speaker AUC of 0.86. The worst speaker (0.64) is the Indian English
speaker, whose /r/ is a different sound.

### 20.I. Rise time (affricate vs fricative)

**Rise time** is how quickly the hiss gets loud. The textbook says it's short for "ch" and long for "sh", but it varies
with the speech material, so no single value separates them [L22].

**Measured:** rise time from frication onset carried no information (AUC 0.52). The silent closure before "ch" (0.86)
and its burst (0.88) did.

### 20.J. Syllabic consonants

In "button" or "bottle", the final n or l *is* the syllable; there's no real vowel. Dictionaries often write a schwa
anyway (ARCTIC: "ax n").

**Measured:** the recognizer emitted a syllabic n̩ on 167, and a syllabic l̩ on 152, of the dictionary's "ax" labels.
Feedback must not demand a vowel there.

### 20.K. Route, draw, confirm, abstain (the vocabulary of the ribbon)

- **Route:** decide which sound happened (the recognizer).
- **Draw:** show a continuous measurement as it happens (acoustics).
- **Provisional / confirm:** draw now, restyle when the router agrees.
- **Abstain:** show "unknown" when the measurement can't be trusted.

**Measured:** the router's answer reaches the screen, at best, a median 142–195 ms after a sound starts, while sounds last a
median 70–120 ms. For 82–99% of sounds, depending on the bucket, the answer arrives after the sound has ended.

**DS analogy:** routing is a batch label that arrives late, and drawing is a streaming feature. **Where it breaks:**
the late label can't be used to pick which streaming feature to compute, because by then the moment has passed.

### 20.L. The transfer index

To ask whether one population threshold can fit everyone, compute each speaker's midpoint between two sounds. Take the
spread (SD) of those midpoints across speakers, and divide by the typical gap between the two sounds.

- Below about 0.3, one line works for most people.
- Above about 0.5, some people's sounds sit on the wrong side.

**Measured:**

| Contrast | Transfer index |
|---|---|
| v vs f, periodicity | 0.10 |
| nasal vs vowel, F1 | 0.18 |
| all obstruents, periodicity | 0.24 |
| s vs sh, centroid | 0.56 |

**DS analogy:** between-group variance of the decision boundary relative to the effect size. **Where it breaks:** with
7 speakers the SD itself is very uncertain.

## 21. Detecting and naming brief sounds live

From the [k / p / t study](studies/kp_stops/REPORT.md). **Measured** numbers here come from `studies/kp_stops/results/`.

### 21.A. Detection against classification

**Intuition.** A smoke alarm asks "is there a fire at all?". A post sorter is handed a letter and asks "which
pigeonhole?". **Classification** is the sorter. **Detection** is the alarm. A live speech display needs both: notice
that a stop happened, then name it.

**Why the difference matters.** A classifier scored only on real examples never has a chance to speak when it should
stay silent. In running speech most of the time holds nothing to report.

- **Measured:** handed the release time, a small network names k, p or t with balanced accuracy 0.785. A network left
  to find the stops itself in running speech marks 19% of them and adds 3.9 false marks per minute.

**Balanced accuracy** is the accuracy for each class, averaged, so that a common class cannot carry the score. With
three classes, guessing gives 0.33.

**Where the analogy breaks:** a smoke alarm knows one kind of fire. Ours must detect and name at once, and a wrong name
on a real stop is a third kind of mistake, besides the miss and the false alarm.

### 21.B. Operating point

**Intuition.** The alarm has a sensitivity dial. Turn it up and it misses fewer fires and shrieks more at toast. Each
dial position is an **operating point**.

**The numbers that describe one:**

- **Coverage** = stops marked ÷ all stops.
- **Accuracy** = marks on stops that are right ÷ marks on stops.
- **False marks per minute** = marks on nothing ÷ minutes of other audio.
- **Threshold** = the confidence a mark needs before it appears. It is the dial.

**Abstaining** is the same trade seen from the other side: answer only when sure, and coverage falls as accuracy rises.

- **Measured:** told that a stop is due and forced to answer k/p/t, the network is 73% right on released stops (causal
  release). Allowed to abstain, it answers 28% of all stops at 88%.
- **Measured:** thresholds chosen for at most 3 false marks a minute on one speaker gave from 0.8 to 13.5 on others.

**Why it matters:** quoting coverage or accuracy without the false rate tells you nothing. The rate should also be
chosen *before* looking at test results.

**Where the analogy breaks:** one alarm has one dial in one house. A threshold chosen on one speaker behaves
differently on the next, so the same number is not the same operating point.

### 21.C. Look-ahead

**Intuition.** To recognise a song, you listen to a bit of it. **Look-ahead** is how much sound *after* an instant the
system may hear before answering about that instant. Each extra millisecond is one more millisecond of delay.

`delay ≈ (when the mouth makes the event) + look-ahead + (waiting for the audio chunk) + compute + screen`

- **Measured:** naming k/p/t at 5, 30 and 80 ms after the burst gave 0.689, 0.785 and 0.799. Most of the gain is early.
- **Measured:** the burst itself comes a median 45 to 73 ms after the closure starts (t first, p last). No look-ahead
  setting can remove that.

**Where the analogy breaks:** a longer snippet of a song keeps helping. A stop's place information is mostly in within
a few tens of milliseconds, and the vowel that follows is about something else.

### 21.D. Provisional against committed

**Intuition.** Live captions rewrite themselves as more words arrive. A streaming recognizer's first answer about a
moment is **provisional**: it has heard little of what follows. Its answer is **committed** once later audio can no
longer change it.

This is different from §20.K's provisional / confirm, where one system draws and another checks. Here **one** system
revises itself.

**Why it matters:** a delay figure must say which answer it times. Timing the *final* answer by the moment of the
*first* attempt flatters the system.

- **Measured:** for k/p/t, the router's first answer is at best a median 178 ms after the stop starts. Its committed
  answer is estimated at about 470 ms. The cache does not show what the early decodes said.

**Where the analogy breaks:** you watch captions change. A cached list of final phones shows no changes at all, so the
revisions are easy to forget.

### 21.E. Text leakage

**Intuition.** A student who has seen the exam questions, answered by a classmate, can score well without learning the
subject. When every speaker reads the same sentences, holding out a *speaker* still leaves their *sentences* in
training, read by others. A model can learn "in this sentence, this slot is a k".

**The fix (strict split):** hold out the test speaker **and** the test sentences.

- **Measured:** 278 of the ARCTIC sentences here were read by 6 or 7 of the 7 speakers. For k vs p at 30 ms, the usual
  held-out-speaker score was 0.860 and the strict score 0.848. The effect was small here, but it had to be measured.

**Where the analogy breaks:** this model sees only 0.1 to 0.2 s of sound, so it cannot read the whole question. Longer
windows and larger models can see more, and the leak would likely grow.

### 21.F. Expected category against actual production

**Intuition.** You read "teh" as "the". A recognizer can do the same with sound: it leans on what words usually
contain. That helps transcription and hurts feedback, where the slip *is* the news. §15 sets out the two goals; this is
a way to **test** which one a system serves.

**The test.** Sort sounds two ways at once: by the letter the word calls for, and by something measured in the signal.
Then see which one the system's answer follows.

- **Measured** (share answered "voiced"):

| | closure periodic | closure not periodic |
|---|---|---|
| Router, b d g | 99% | 97% |
| Router, p t k | 9% | 1% |

The answer moves with the letter and hardly with the closure.

**Cautions.** Closure periodicity is one cue among several. English also signals voicing by voice-onset time (§20.C),
so a b d g with a quiet closure is normal and can rightly be called b d g. The result shows the answer does not report
closure voicing. It does not show how the router treats a real error, which was not measured. And a method that uses
the same cue as the measurement will agree with it partly by construction.

**Where the analogy breaks:** a reader can be told to proofread. A recognizer has no such switch.
