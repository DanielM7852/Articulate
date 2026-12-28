# Literature review (Phase 2)

*Speaker and recording normalization for an /s/–/ʃ/ visual feedback system, with priority on approaches that
don't need correct productions of the target sounds.*

## How the citations were verified

- Every DOI below was resolved against Crossref (`scripts/verify_citations.py` →
  `results/citation_verification.json`), and the title, authors and year were matched to the citation.
- For 38 of 48 papers, the summary was checked against the abstract retrieved from PubMed or Crossref
  (not included here).
- Papers marked **[abstract not retrieved]** are classic engineering papers. My summary of them comes from general
  knowledge of their well-known content, and readers should check it against the paper before relying on details.
- Items without a DOI were verified via the repository link given.
- I haven't read the full text of most papers. Claims are limited to what the abstract (or, where marked, well-known
  content) supports.

**Population tags** follow each entry, because evidence doesn't transfer automatically between groups:
`TH-adult` typical-hearing adults · `TH-child` typical-hearing children · `CI-adult` cochlear-implant users deafened
after learning language (postlingual) · `CI-child` children with cochlear implants · `HoH` hard-of-hearing (hearing
aids) · `D` deaf (mixed devices/none) · `ASR` automatic-speech-recognition engineering (usually typical adults).

**Level 1 takeaways**

1. Sibilant measures (centroid, peak frequency) separate /s/ from /ʃ/ well *within* a speaker but overlap *across*
   speakers. That's the same pattern we measured, and it's been reported in typical adults since at least 2010 (Haley
   et al.).
2. Speaker normalization is a mature field for **vowels** and for **automatic speech recognition (ASR)**. Methods that
   use a speaker's *other* sounds ("extrinsic" normalization) beat those that use only the sound being judged. No
   established, validated method normalizes **sibilant** spectra without using sibilant productions. The closest is
   McMurray & Jongman's (2011) "cues relative to expectations", which subtracts the talker's average across *all*
   fricatives.
3. Deaf and hard-of-hearing speakers, children with cochlear implants (CIs) and adults with CIs all produce a smaller
   /s/–/ʃ/ contrast, sometimes even in productions listeners judge correct. **Contrast size itself is clinically
   meaningful**, so a normalization that rescales every speaker to the same contrast removes exactly that signal.
4. Visual biofeedback (ultrasound, electropalatography, visual-acoustic) helps some individuals in small,
   single-case studies, mostly for /r/ and mostly in hearing children. Evidence for acoustic sibilant feedback in deaf
   speakers is very thin, and generalization beyond the practice context is a recurring weakness.

---

## 1. Sibilant acoustics and measures

**Forrest, K., Weismer, G., Milenkovic, P., & Dougall, R. N. (1988).** *Statistical analysis of word-initial voiceless
obstruents: Preliminary data.* JASA 84(1), 115–123. https://doi.org/10.1121/1.396977 — `TH-adult`

- **Question / method:** can the first four **spectral moments** (mean = our centroid, variance, skewness, kurtosis),
  computed on 20 ms FFT frames, classify word-initial voiceless stops and fricatives? 10 speakers; discriminant
  analysis.
- **Findings:** sibilants (/s/ vs /ʃ/) were classified 98% correctly from Bark-scaled moments, and a model built on
  male speakers held for female speakers. All fricative places together reached ≤ 80%.
- **Limitations:** small sample, read words in a carrier phrase, pooled analysis.
- **Relevance:** it's the origin of the "spectral centroid" approach we use. Note that "held across gender" was found
  with a *Bark* (auditory) frequency scale and only 10 speakers. Our awb case shows a fixed rule can still fail badly.
- **Plain English:** treating the spectrum like a probability distribution and taking its mean is a classic,
  reasonable way to tell /s/ from /ʃ/.

**Shadle, C. H. (2023).** *Alternatives to moments for characterizing fricatives: Reconsidering Forrest et al. (1988).*
JASA 153(2), 1412. https://doi.org/10.1121/10.0017231 — methods paper

- **Argument:** moments have problems: no spectral averaging, amplitude normalization, correlated moments. They also
  describe departures from a Gaussian shape that fricative spectra don't have. And they "do not lend themselves to
  direct inferences about the production variables". Shadle proposes alternative parameters linked to articulation and
  aerodynamics.
- **Relevance:** it directly cautions against reading our centroid as "tongue position". It supports trying
  band-energy or peak-based measures as later features.
- **Plain English:** the centroid is a convenient summary, not a window onto the tongue.

**Koenig, L. L., Shadle, C. H., Preston, J. L., & Mooshammer, C. R. (2013).** *Toward improved spectral measures of /s/:
Results from adolescents.* JSLHR 56(4), 1175–1189. https://doi.org/10.1044/1092-4388(2012/12-0038) — `TH-child`
(12 adolescents)

- **Method:** relative energies in low (0.55–3 kHz), mid (3–7 kHz) and **high (7–11 kHz)** bands; the mid-frequency
  peak; their change over time.
- **Findings:** the measures showed expected effects of time course, lip rounding (labiality) and gender. The temporal
  variation of the mid-frequency peak distinguished ±labial contexts "while normalizing over gender".
- **Limitations:** 12 typical adolescents, no clinical group.
- **Relevance:** (a) our 16 kHz audio can't see the 7–11 kHz band they use. (b) *Dynamic* measures within the
  fricative may carry information that is less sensitive to speaker. Both point toward a wider-band acoustic path.

**Haley, K. L., Seelinger, E., Mandulak, K. C., & Zajac, D. J. (2010).** *Evaluating the spectral distinction between
sibilant fricatives through a speaker-centered approach.* J. Phonetics 38(4), 548–554.
https://doi.org/10.1016/j.wocn.2010.07.006 — `TH-adult` (5 M, 5 F, 100 CVC words each)

- **Findings:** spectral mean and skewness differ between /s/ and /ʃ/ on average, but "considerable inter-speaker
  overlap" limits their use. *Within* each speaker, only the spectral mean separated the two sounds consistently. The
  authors suggest that **intra-speaker** overlap could flag abnormal production.
- **Relevance:** this is the closest published analogue to our Phase 1 result: high within-speaker separation, poor
  across-speaker thresholds. It supports measuring a speaker's *own overlap* as a clinical signal, which a calibration
  that rescales to a fixed gap would hide.
- **Plain English:** compare people with themselves, not with others. But "themselves" has to mean their natural
  spread, not a template of their errors.

**Holliday, J. J., Reidy, P. F., Beckman, M. E., & Edwards, J. (2015).** *Quantifying the robustness of the English
sibilant fricative contrast in children.* JSLHR 58(3), 622–637. https://doi.org/10.1044/2015_JSLHR-S-14-0090 —
`TH-child` (81 children aged 2–5) + 20 adults

- **Findings:** among four within-speaker robustness measures based on centroid, **degree of category overlap** (how
  well a speaker's own tokens can be predicted as S or SH) correlated best with adult listeners' goodness ratings, even
  for tokens transcribed as correct.
- **Relevance:** it gives an empirically grounded, normalization-free summary of contrast quality, namely
  within-speaker overlap, that tracks perception. It's a candidate *outcome measure* that doesn't depend on any
  between-speaker reference. Its evidence is in typical children.

**Jongman, A., Wayland, R., & Wong, S. (2000).** *Acoustic characteristics of English fricatives.* JASA 108(3),
1252–1263. https://doi.org/10.1121/1.1288413 — `TH-adult` (20 speakers)

- **Findings:** spectral peak location, spectral moments, and normalized and relative amplitude distinguish all four
  fricative places "despite variation in speaker, vowel context, and voicing" (in statistical tests of group means).
- **Relevance:** it lists cues beyond the centroid (peak, relative amplitude against the following vowel) that are
  partly self-normalizing. Relative amplitude, for example, compares the fricative with the *same speaker's* vowel.

**McMurray, B., & Jongman, A. (2011).** *What information is necessary for speech categorization? Harnessing
variability in the speech signal by integrating cues computed relative to expectations.* Psychological Review 118(2),
219–246. https://doi.org/10.1037/a0022325 — `TH-adult` corpus (Jongman et al. 2000; 2,880 fricatives) + listeners

- **Method:** 24 cues per token. Logistic-regression classifiers using (a) a few invariant cues, (b) all raw cues, or
  (c) cues **computed relative to expectations (C-CuRE)**, meaning each cue minus the value expected from the talker
  and vowel context.
- **Findings:** only the compensated model matched listener accuracy and context effects.
- **Relevance:** **this is the most directly relevant normalization idea for us.** In C-CuRE, the talker expectation
  is estimated from the talker's productions in general (in the paper, the talker's mean cue values across their
  fricatives, as I understand it; check the full text), not from labelled correct tokens of the target. A variant
  computed from *non-target* sounds (/f/, /θ/, /h/, vowels) would avoid the concealment risk. That's untested.
- **Plain English:** subtract what you'd expect from this person in general, then judge the rest.

**Iskarous, K., Shadle, C. H., & Proctor, M. I. (2011).** *Articulatory–acoustic kinematics: The production of American
English /s/.* JASA 129(2), 944–954. https://doi.org/10.1121/1.3514537 — `TH-adult` (24 speakers, X-ray microbeam)

- **Findings:** the first spectral moment (centroid) rises to a peak at mid-fricative and "primarily reflects the
  motion of the jaw". Tongue-tip motion compensates for jaw variability to keep the constriction degree invariant.
- **Relevance:** it's evidence that the **centroid trajectory is not a direct readout of tongue placement**. Jaw height
  and other variables move it too. That matters if a display implies "move your tongue back".

**Perkell, J. S., Matthies, M. L., Tiede, M., Lane, H., et al. (2004).** *The distinctness of speakers' /s/–/ʃ/
contrast is related to their auditory discrimination and use of an articulatory saturation effect.* JSLHR 47(6),
1259–1269. https://doi.org/10.1044/1092-4388(2004/095) — `TH-adult` (20)

- **Findings:** typical speakers differ in how *distinct* their /s/–/ʃ/ contrast is. The most distinct contrasts came
  from speakers who used tongue-tip contact with the lower alveolar ridge for /s/ only (a biomechanical "saturation
  effect") and who discriminated the sounds well.
- **Relevance:** contrast size varies meaningfully even among typical adults (as with our ksp and rms vs clb and slt),
  and it relates to perception. A normalization that equalizes contrast size erases this.

**Fox, R. A., & Nissen, S. L. (2005).** *Sex-related acoustic changes in voiceless English fricatives.* JSLHR 48(4),
753–765. https://doi.org/10.1044/1092-4388(2005/052) — `TH-adult`, `TH-child` (6–14 years)

- **Findings:** sex-specific differences in fricative spectra appear even in 6–7-year-olds. A discriminant function
  built on adult male tokens classified male speakers better than female speakers.
- **Relevance:** population thresholds carry demographic bias. Note that the abstract attributes the sex differences
  "presumably" to vocal-tract variation. Sociophonetic accounts also exist (see next entry), so anatomy isn't the only
  explanation.

**Flipsen, P., Shriberg, L., Weismer, G., Karlsson, H., & McSweeny, J. (1999).** *Acoustic characteristics of /s/ in
adolescents.* JSLHR 42(3), 663–677. https://doi.org/10.1044/jslhr.4203.663 — `TH-child` (adolescents)

- **Method / findings:** a reference database of /s/ from 26 typical 9–15-year-olds, built to compare against
  misarticulations. The recommendations are to measure at the /s/ midpoint, use a linear scale, summarize with the
  1st and 3rd spectral moments, **reference values to individual phonetic contexts**, collapse across ages 9–15, and
  **describe each sex separately**.
- **Relevance:** clinical normative practice already conditions on sex and context. Our population threshold ignores
  both.

**Stuart-Smith, J. (2007).** *Empirical evidence for gendered speech production: /s/ in Glaswegian.* In J. Cole &
J. I. Hualde (Eds.), *Laboratory Phonology 9* (pp. 65–86). Mouton de Gruyter. Record:
https://eprints.gla.ac.uk/8985 (no full text was available to me) — `TH-adult`, Glaswegian

- **Relevance (from secondary descriptions only):** /s/ acoustics in Glasgow pattern with social class and gender, not
  only anatomy. This is relevant to awb (Scottish) and to the general point that **centroid differences can be learned
  social or dialect habits, not errors**. I haven't verified the specific numerical findings.

**Reidy, P. F. (2016).** *Spectral dynamics of sibilant fricatives are contrastive and language specific.* JASA 140(4),
2518. https://doi.org/10.1121/1.4964510 — `TH-adult` (English, Japanese)

- **Findings:** the /s/–/ʃ/ contrast lives in both the *level* and the *shape over time* of a psychoacoustic peak
  frequency trajectory. English and Japanese /s/ differ in shape but not level.
- **Relevance:** it supports adding dynamic features later. It also shows that what counts as a "good /s/" is
  language-specific.

**Gordon, M., Barthmaier, P., & Sands, K. (2002).** *A cross-linguistic acoustic study of voiceless fricatives.* JIPA
32(2), 141–174. https://doi.org/10.1017/S0025100302001020 — cross-linguistic `TH-adult`

- **Relevance:** sibilant spectra vary across languages and dialects. That's a caution against one universal
  population reference.

## 2. Speaker normalization of vowels and vocal-tract length

**Peterson, G. E., & Barney, H. L. (1952).** *Control methods used in a study of the vowels.* JASA 24(2), 175–184.
https://doi.org/10.1121/1.1906875 — `TH-adult`, `TH-child` (men, women, children)

- **Relevance:** the classic demonstration that the same vowel has different formant frequencies in men, women and
  children, with overlap between vowel categories across speakers. It's the vowel version of our sibilant problem.

**Lobanov, B. M. (1971).** *Classification of Russian vowels spoken by different speakers.* JASA 49(2B), 606–608.
https://doi.org/10.1121/1.1912396 — `TH-adult`

- **Method:** z-score each formant within speaker (subtract the speaker's mean, divide by the speaker's SD across all
  their vowels).
- **Relevance:** it's the vowel analogue of our z-scoring. Crucially, the mean and SD come from **all** of the
  speaker's vowels, not from correct exemplars of the vowel being judged, so it's "vowel-extrinsic".
- **Plain English:** it's `StandardScaler` fitted per speaker over a balanced sample of their sounds.

**Watt, D., & Fabricius, A. (2002).** *Evaluation of a technique for improving the mapping of multiple speakers' vowel
spaces in the F1~F2 plane.* Leeds Working Papers in Linguistics and Phonetics 9, 159–173. Record:
https://eprints.whiterose.ac.uk/7643 — `TH-adult`

- **Method:** express formants as ratios of a speaker-specific "centre of gravity" S, computed from corner vowels.
- **Relevance:** it's a **ratio (scale) normalization anchored on a speaker's extreme vowels**. That's analogous to
  anchoring on extreme sounds, and it shares the risk that the anchors are themselves atypical.

**Adank, P., Smits, R., & van Hout, R. (2004).** *A comparison of vowel normalization procedures for language
variation research.* JASA 116(5), 3099–3107. https://doi.org/10.1121/1.1795335 — `TH-adult` (160 Dutch speakers)

- **Findings:** procedures using information across a speaker's *multiple vowels* (vowel-extrinsic) beat
  vowel-intrinsic ones at preserving phonemic and sociolinguistic information while reducing anatomical variation.
  Per-formant procedures beat cross-formant ones.
- **Relevance:** this is **the strongest general evidence that normalizing from a speaker's other sounds works**, and
  it was evaluated explicitly on whether it *preserves* meaningful (here dialect) differences. That evaluation
  criterion is exactly the one we need. The evidence is for vowels, not fricatives.

**Johnson, K. (2005).** *Speaker normalization in speech perception.* In D. Pisoni & R. Remez (Eds.), *The Handbook of
Speech Perception*. https://doi.org/10.1002/9780470757024.ch15 **[abstract not retrieved]**

- **Relevance:** a review of how listeners normalize across talkers: intrinsic vs extrinsic cues, and expectations
  about talker identity and gender. It gives the background for why listeners (and so judges of "correctness")
  themselves adjust for the talker.

**Fitch, W. T., & Giedd, J. (1999).** *Morphology and development of the human vocal tract: A study using magnetic
resonance imaging.* JASA 106(3), 1511–1522. https://doi.org/10.1121/1.427148 — `TH-child` and `TH-adult` (MRI)

- **Relevance:** vocal-tract length grows with age and body size and differs by sex. Anatomical scale is a real source
  of between-speaker variation, and it matters especially for children.

**Lammert, A. C., & Narayanan, S. S. (2015).** *On short-time estimation of vocal tract length from formant
frequencies.* PLOS ONE 10(7), e0132193. https://doi.org/10.1371/journal.pone.0132193 — simulation + 5 adults (rtMRI)

- **Findings:** vocal-tract length (VTL) can be estimated from formants with RMS error of about 1.3 cm on human data.
  Accuracy comes from emphasizing the **higher formants**, which are less affected by articulation.
- **Relevance:** a VTL estimate is a **target-free** speaker parameter. Our crude version (`scripts/03`) gave apparent
  lengths of 13.8–17.2 cm, consistent with sex. But 1.3 cm of error is about 8% of length, which is large relative to
  the scaling we'd need, and we used F1–F3, not the higher formants.

**Lee, L., & Rose, R. (1998).** *A frequency warping approach to speaker normalization.* IEEE Trans. Speech and Audio
Processing 6(1), 49–60. https://doi.org/10.1109/89.650310 — `ASR` **[abstract not retrieved]**

**Eide, E., & Gish, H. (1996).** *A parametric approach to vocal tract length normalization.* Proc. ICASSP 1996.
https://doi.org/10.1109/ICASSP.1996.541103 — `ASR` **[abstract not retrieved]**

- **Content (well-known):** **vocal tract length normalization (VTLN)** warps the frequency axis of each speaker's
  spectra by a single factor (around 0.8–1.2). In Lee & Rose the factor is chosen to maximize recognizer likelihood.
  Eide & Gish estimate it parametrically from formant (F3) statistics.
- **Relevance:** it's the engineering precedent for a single per-speaker frequency scale estimated without target
  labels. Likelihood-based VTLN needs a trained acoustic model, while the formant-based variant doesn't. Both assume
  speaker differences are mainly a uniform frequency scaling. Our awb data suggests channel and articulation offsets
  that aren't a pure scaling.

## 3. Channel (microphone/recording) compensation and bandwidth

**Atal, B. S. (1974).** *Effectiveness of linear prediction characteristics of the speech wave for automatic speaker
identification and verification.* JASA 55(6), 1304–1322. https://doi.org/10.1121/1.1914702 — `ASR` **[abstract not available in PubMed; this is the paper usually
credited with cepstral mean subtraction. The summary below is the well-known idea, not checked against the text.]**

- **Idea:** a fixed microphone or channel *multiplies* the spectrum by a fixed filter H(f). In the log-spectral or
  cepstral domain that becomes an *additive* constant, so subtracting the long-term average removes it. This is
  **cepstral mean normalization (CMN)**.
- **Relevance:** it's the principled version of "equalize by the long-term spectrum". The limitation is that the long-term
  average also contains the speaker's average sound, which is exactly what we found when equalizing from vowels hurt
  (NORMALIZATION_STRATEGIES §N5).

**Hermansky, H., & Morgan, N. (1994).** *RASTA processing of speech.* IEEE Trans. Speech and Audio Processing 2(4),
578–589. https://doi.org/10.1109/89.326616 — `ASR` **[abstract not retrieved]**

**Viikki, O., & Laurila, K. (1998).** *Cepstral domain segmental feature vector normalization for noise robust speech
recognition.* Speech Communication 25, 133–147. https://doi.org/10.1016/S0167-6393(98)00033-8 — `ASR` **[abstract not
retrieved]**

- **Content (well-known):** these papers filter out slowly varying spectral components (RASTA) or normalize mean and
  variance over a sliding segment, to remove channel effects in real time.
- **Relevance:** they give causal, streaming ways to estimate a channel. But they treat *everything* slow as channel, and
  a held "sssss" is slow, so they'd erase it. Any channel estimate for Articulate has to come from **non-target**
  frames.

**Sanker, C., Babinski, S., Burns, R., Evans, M., et al. (2021).** *(Don't) try this at home! The effects of recording
devices and software on phonetic analysis.* Language 97(4), e360–e382. https://doi.org/10.1353/lan.2021.0075 — mixed
devices

- **Findings:** recording equipment and software can have "a large effect" on acoustic measurements, including
  frequency and noise measures, and some shifts are **systematic** rather than just noisy. The authors stress
  documenting the equipment for cross-speaker comparisons.
- **Relevance:** it's direct support for treating the device as a confound in Articulate. Home users will have
  different microphones.

**Freeman, V., & De Decker, P. (2021).** *Remote sociophonetic data collection: Vowels and nasalization over video
conferencing apps.* JASA 149(2), 1211. https://doi.org/10.1121/10.0003529 — 2 speakers, simultaneous recordings

- **Findings:** relative vowel arrangements survived, but absolute measures varied by app.
- **Relevance:** **relative (within-recording) comparisons survive channel changes better than absolute values.**
  That supports a feedback design built on within-session relative change.

**Monson, B. B., Hunter, E. J., Lotto, A. J., & Story, B. H. (2014).** *The perceptual significance of high-frequency
energy in the human voice.* Frontiers in Psychology 5, 587. https://doi.org/10.3389/fpsyg.2014.00587 — review

**Stelmachowicz, P. G., Pittman, A. L., Hoover, B. M., & Lewis, D. E. (2001).** *Effect of stimulus bandwidth on the
perception of /s/ in normal- and hearing-impaired children and adults.* JASA 110(4), 2183–2190.
https://doi.org/10.1121/1.1400757 — `TH-child`, `TH-adult`, `HoH` children and adults (80)

- **Findings (Stelmachowicz):** for a male talker, /s/ perception peaked at about 4–5 kHz bandwidth. For the female and
  child talkers it didn't peak until **9 kHz**. Hearing-impaired groups performed worse than normal-hearing groups.
- **Relevance:** (a) our 16 kHz pipeline (8 kHz limit) truncates exactly the region where female and child /s/ lives.
  clb and slt's /s/ already sits at 6.3 kHz. (b) It's a plausible mechanism for why children with hearing loss
  struggle to *learn* /s/: they may not hear it. That's a strong motivation for a visual channel, and for capturing
  above 8 kHz.

## 4. Model adaptation without labels

**Leggetter, C. J., & Woodland, P. C. (1995).** *Maximum likelihood linear regression for speaker adaptation of
continuous density hidden Markov models.* Computer Speech & Language 9(2), 171–185.
https://doi.org/10.1006/csla.1995.0010 — `ASR` **[abstract not retrieved]**

**Gales, M. J. F. (1998).** *Maximum likelihood linear transformations for HMM-based speech recognition.* Computer
Speech & Language 12(2), 75–98. https://doi.org/10.1006/csla.1998.0043 — `ASR` **[abstract not retrieved]**

- **Content (well-known):** MLLR and fMLLR estimate an affine transform of features or model means per speaker from a
  small amount of adaptation speech. They work *unsupervised* by using the recognizer's own first-pass transcript as
  labels.
- **Relevance and risk:** unsupervised adaptation is "self-training". If a learner's /s/ is recognized as /ʃ/, the
  adaptation moves the model *toward* that error. That's the same failure our Otsu experiment shows. It's acceptable for
  ASR, where the goal is to transcribe what was meant, but **not for pronunciation feedback**, where the goal is to
  show the mismatch.

## 5. Speech of deaf and hard-of-hearing speakers and cochlear-implant users

*Keep the populations apart. These studies differ in age, onset of deafness, device and language.*

**Monsen, R. B. (1978).** *Toward measuring how well hearing-impaired children speak.* JSHR 21(2), 197–219.
https://doi.org/10.1044/jshr.2102.197 — `HoH`/`D` adolescents (67) + 2 hearing

- **Findings:** acoustic measures predicted intelligibility well (r ≈ 0.85–0.86, cross-validated). Two *contrast*
  measures (the /t/–/d/ voice onset time difference and the /i/–/ɔ/ F2 difference) explained about 70% of variance.
- **Relevance:** **contrast measures, not single-sound values, predict intelligibility.** It's an early precedent for
  measuring the size of a contrast as the outcome. (It's about vowels and stops, not sibilants.)

**Uchanski, R. M., & Geers, A. E. (2003).** *Acoustic characteristics of the speech of young cochlear implant users: A
comparison with normal-hearing age-mates.* Ear & Hearing 24(1 Suppl), 90S–105S.
https://doi.org/10.1097/01.AUD.0000051744.24290.C1 — `CI-child` (181) vs 24 TH children

- **Findings:** 46–97% of CI users had values within the normal range, depending on the measure (including /s/ and /ʃ/
  spectral moments). Oral-education settings were associated with more typical values.
- **Relevance:** many but not all CI children have typical sibilant acoustics, so the population is heterogeneous. A
  "within normal range" judgement needs normative ranges matched by age and sex.

**Todd, A. E., Edwards, J. R., & Litovsky, R. Y. (2011).** *Production of contrast between sibilant fricatives by
children with cochlear implants.* JASA 130(6), 3969–3979. https://doi.org/10.1121/1.3652852 — `CI-child` vs TH
age-matched and hearing-age-matched

- **Findings:** even in **productions judged correct**, children with CIs produced *less* /s/–/ʃ/ contrast, mainly
  because their /s/ had **lower** spectral peaks and means.
- **Relevance:** **critical for us.** The typical deviation is an /s/ that is lowered toward /ʃ/, which is the exact
  pattern our synthetic stress test simulates. A calibration that takes this child's /s/ as the anchor would hide it.

**Reidy, P. F., Kristensen, K., Winn, M. B., Litovsky, R. Y., & Edwards, J. R. (2017).** *The acoustics of word-initial
fricatives and their effect on word-level intelligibility in children with bilateral cochlear implants.* Ear &
Hearing 38(1), 42–56. https://doi.org/10.1097/AUD.0000000000000349 — `CI-child` (22, aged 4–7) vs 22 TH

- **Findings:** CI children showed less /s/–/ʃ/ peak-frequency contrast, shallower trajectories and reduced sibilance
  near the vowel. Their /ʃ/-initial words were more intelligible than their /s/-initial words.
- **Relevance:** the deviations are in contrast size *and* in dynamics, and they relate to intelligibility. Again,
  **contrast size and shape are the signal, not noise to normalize away.**

**Mildner, V., & Liker, M. (2008).** *Fricatives, affricates, and vowels in Croatian children with cochlear implants.*
Clinical Linguistics & Phonetics 22(10–11), 845–856. https://doi.org/10.1080/02699200802130557 — `CI-child` (10,
Croatian, longitudinal)

- **Findings:** vowels were close to the controls', but /s/–/ʃ/ showed "poor distinction" in centre of gravity, and
  affricates were the hardest.
- **Relevance:** sibilants are a persistent difficulty even when vowels are near-typical. That's evidence *against*
  assuming a deaf speaker's vowels and fricatives deviate in the same way. It's also a caution for vowel-based
  normalization, since vowels may look typical while sibilants don't.

**Matthies, M. L., Svirsky, M., Perkell, J., & Lane, H. (1996).** *Acoustic and articulatory measures of sibilant
production with and without auditory feedback from a cochlear implant.* JSHR 39(5), 936–946.
https://doi.org/10.1044/jshr.3905.936 — `CI-adult` (1 participant, EMMA articulography)

- **Findings:** tongue-blade position related to the shape and central tendency of the /ʃ/ spectra. Changes in /s/–/ʃ/
  spectral contrast with the implant on vs off weren't explained by speaking rate or level.
- **Relevance:** in one person, the centroid followed tongue-blade position. It's single-case evidence that the
  spectral measure is articulatorily meaningful within a speaker.

**Lane, H., Matthies, M. L., Guenther, F. H., Denny, M., Perkell, J. S., et al. (2007).** *Effects of short- and
long-term changes in auditory feedback on vowel and sibilant contrasts.* JSLHR 50(4), 913–927.
https://doi.org/10.1044/1092-4388(2007/065) — `CI-adult` (8 postlingually deafened) + TH with masking

- **Findings:** after implant activation, contrasts measured without auditory feedback first *decreased* (1 month), then
  *increased* (1 year). They were enhanced whenever feedback was available.
- **Relevance:** sibilant contrast in CI users **changes over weeks and months**, and depends on whether the person can
  hear themselves right now. Any calibration taken once will go stale. Feedback (auditory, and plausibly visual) can
  modulate the contrast in the moment.

## 6. Pronunciation assessment

**Witt, S. M., & Young, S. J. (2000).** *Phone-level pronunciation scoring and assessment for interactive language
learning.* Speech Communication 30(2–3), 95–108. https://doi.org/10.1016/S0167-6393(99)00044-8 — `ASR`, L2 learners
**[abstract not retrieved]**

- **Content (well-known):** **Goodness of Pronunciation (GOP)** is the log posterior ratio of the intended phone vs
  the best competing phone, from an ASR model, normalized by duration. It's thresholded to flag errors.
- **Relevance:** GOP is the recognizer-confidence approach. It measures "how much the model believes the intended
  label", which is categorical and shaped by the training population. It isn't a continuous articulatory scale. This
  matches the repo's caution that recognizer confidence ≠ articulatory correctness.

## 7. Visual biofeedback

**McAllister Byun, T., & Hitchcock, E. R. (2012).** *Investigating the use of traditional and spectral biofeedback
approaches to intervention for /r/ misarticulation.* AJSLP 21(3), 207–221. https://doi.org/10.1044/1058-0360(2012/11-0083)
— `TH-child` (11) with residual /r/ errors

- **Findings:** no group gain after traditional treatment. After **visual-acoustic (spectral) biofeedback**, /r/ was
  more often rated correct. 8 of 11 made gains, and 4 generalized to untreated words.

**McAllister Byun, T. (2017).** *Efficacy of visual–acoustic biofeedback intervention for residual rhotic errors: A
single-subject randomization study.* JSLHR 60(5), 1175–1193. https://doi.org/10.1044/2016_JSLHR-S-16-0038 — `TH-child`
/adolescent (7)

- **Findings:** 4 of 7 responded to the combined treatment. In 3 of 7, biofeedback sessions gave larger within-session
  gains than traditional sessions.

**McAllister Byun, T., Campbell, H., Carey, H., Liang, W., et al. (2017).** *Enhancing intervention for residual
rhotic errors via app-delivered biofeedback: A case study.* JSLHR 60(6S), 1810–1817.
https://doi.org/10.1044/2017_JSLHR-S-16-0248 — case study

- **Findings:** app-delivered biofeedback is feasible, and gains appeared within sessions but **didn't transfer to
  generalization probes**.
- **Relevance of the three McAllister studies:** they're the closest precedent for Articulate: a live acoustic display
  (a spectrum, for /r/'s third formant) compared against a visual target. Evidence comes from small single-case
  designs in hearing children with /r/ errors, it's heterogeneous, and generalization is the weak point. As far as I
  know (not verified here), the target in these protocols is set by the clinician rather than from the child's own
  correct productions. That's a design worth copying, but check it in the papers.

**Sugden, E., Lloyd, S., Lam, J., & Cleland, J. (2019).** *Systematic review of ultrasound visual biofeedback in
intervention for speech sound disorders.* IJLCD 54(5), 705–728. https://doi.org/10.1111/1460-6984.12478 — 29 studies,
mean about 4 participants each

- **Findings:** mostly single-case designs, 81% targeted rhotics, outcomes generally positive but with low-level
  evidence and generalization difficulties.

**Bernhardt, B., Gick, B., Bacsfalvi, P., & Ashdown, J. (2003).** *Speech habilitation of hard of hearing adolescents
using electropalatography and ultrasound as evaluated by trained listeners.* Clinical Linguistics & Phonetics 17(3),
199–216. https://doi.org/10.1080/0269920031000071451 — `HoH` adolescents (4, moderate–severe loss)

- **Findings:** **the /s/–/ʃ/ place contrast was a treatment target.** Electropalatography (EPG) and ultrasound
  produced significant listener-rated improvements, with treated targets improving more than untreated ones and no
  advantage of one technology over the other.
- **Relevance:** it's direct, if small, evidence that visual articulatory feedback can help HoH adolescents with
  exactly our contrast. It's articulatory imaging, not acoustic feedback.

**Ertmer, D. J., & Maki, J. E. (2000).** *A comparison of speech training methods with deaf adolescents: Spectrographic
versus noninstrumental instruction.* JSLHR 43(6), 1509–1523. https://doi.org/10.1044/jslhr.4306.1509 — `D` adolescents
(4)

- **Findings:** both real-time **spectrographic displays** and non-instrumental training improved target consonants.
  Two of 4 participants generalized better with the spectrographic display, and independent practice with displays
  maintained the gains.
- **Relevance:** it's the closest direct precedent for **acoustic** visual feedback in **deaf** speakers. It's tiny
  (n = 4) but positive, and it supports independent practice.

**Maas, E., Robin, D. A., Austermann Hula, S. N., Freedman, S. E., et al. (2008).** *Principles of motor learning in
treatment of motor speech disorders.* AJSLP 17(3), 277–298. https://doi.org/10.1044/1058-0360(2008/025) — tutorial
review

- **Relevance:** feedback type (knowledge of performance vs of results), frequency and timing affect learning and
  retention differently. Continuous moment-to-moment feedback may help acquisition but hurt retention. That's a design
  question for the visualization, not for normalization, but it bears on how stable the display must be.

## 8. Acoustic–articulatory relationships

**Stevens, K. N. (1989).** *On the quantal nature of speech.* J. Phonetics 17, 3–45.
https://doi.org/10.1016/S0095-4470(19)31520-7 **[abstract not retrieved]**

- **Content (well-known):** the articulatory-to-acoustic mapping has stable regions, where large articulatory changes
  cause small acoustic ones, separated by abrupt regions. Sound categories tend to sit in the stable regions.
- **Relevance:** a *continuous* acoustic trace may move **non-linearly** with the tongue. It may be flat over a region
  of tongue positions and then jump. Perkell et al. (2004) describe one such "saturation" effect for /s/.

**Atal, B. S., Chang, J. J., Mathews, M. V., & Tukey, J. W. (1978).** *Inversion of articulatory-to-acoustic
transformation in the vocal tract by a computer-sorting technique.* JASA 63(5), 1535–1553.
https://doi.org/10.1121/1.381848 — modelling

- **Findings:** whole "fibers" of different vocal-tract shapes map onto the *same* acoustic output.
- **Relevance:** it's the formal basis for **"one acoustic number cannot uniquely identify a tongue position"**. Several
  articulations (tongue placement, lip rounding, jaw height) can produce the same centroid.

## 9. The dataset

**Kominek, J., & Black, A. W. (2004).** *The CMU Arctic speech databases.* 5th ISCA Speech Synthesis Workshop,
223–224. https://www.isca-archive.org/ssw_2004/kominek04b_ssw.pdf, and the technical report CMU-LTI-03-177,
http://festvox.org/cmu_arctic/cmu_arctic_report.pdf

- **Verified content:** studio recordings in a sound-proof booth at 32 kHz with simultaneous EGG (electroglottograph,
  which measures vocal-fold contact). Distributed at 16 kHz. Labels are automatic (the festvox page says "CMU Sphinx
  using the FestVox based labelling scripts"). Accented speakers are labelled with the General American lexicon
  "despite any speaker-specific deviation". Set A is typically recorded in the morning and set B in the afternoon.
  awb is release 0.90, the others 0.95. **No per-speaker equipment details are given.**
- **Relevance:** the labels encode what the *dictionary* says, not what awb (Scottish) or ksp (Indian English)
  produced. Set A and set B recordings differ in time of day (§5.6 of CALIBRATION_ANALYSIS).

---

## 10. Synthesis: what the literature implies for normalization *without* correct target productions

| Idea | Established for | Evidence that it transfers to sibilants | Risk for learners |
|---|---|---|---|
| Speaker-extrinsic z-scoring / ratios from *other* sounds (Lobanov, Watt–Fabricius, Adank 2004) | Vowels, TH adults | None direct | Low concealment (uses non-targets). But deaf speakers' vowels may also be atypical (Mildner & Liker show they can be near-typical while sibilants aren't). |
| Frequency-scale (VTL) normalization (Lee & Rose; Eide & Gish; Lammert & Narayanan) | ASR, vowels | Indirect (front cavity scales with the tract). Our exploratory result: it fixes the two women but not awb. | Low concealment. Estimation error of about 8% in VTL. |
| Channel equalization from long-term spectra (CMN, RASTA) | ASR | Indirect. Long-term spectra mix channel with the speaker's voice. | Low if the reference excludes targets. Vowel-based estimates mostly capture glottal tilt (our N5 failed). |
| Cues relative to talker expectation (C-CuRE, McMurray & Jongman 2011) | Fricatives, TH adults, perception modelling | **Yes, for fricative classification** | Depends on what the "expectation" is computed from. Use non-target fricatives to avoid concealment. |
| Unsupervised adaptation (MLLR/fMLLR) | ASR | n/a | **High.** It adapts toward the learner's errors. |
| Within-speaker contrast/overlap as the outcome (Haley 2010; Holliday 2015; Todd 2011) | TH adults/children, CI children | Yes, it's measured on sibilants | Avoids normalization altogether for assessment, but needs both sounds attempted and some trusted labels (the prompt). |

**Gaps (things the literature doesn't seem to answer):**

1. Any validated method for normalizing /s/–/ʃ/ spectra across speakers *and devices* without sibilant exemplars.
2. Whether vowel-derived scale factors predict sibilant spectra in deaf or CI speakers, whose vowels and fricatives may
   deviate differently.
3. Whether continuous acoustic sibilant feedback (rather than spectrograms or articulatory imaging) improves
   production or generalization in deaf speakers.
4. How to set targets for children, since /s/ shifts with age and sex (Fox & Nissen 2005) and much of the /s/ energy
   is above 8 kHz in female and child talkers (Stelmachowicz et al. 2001).
