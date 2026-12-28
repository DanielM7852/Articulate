# Literature additions: how late can feedback be, and what separates k, p and t

**What this is.** New references for the k / p / t study, numbered K1 to K29. It answers two questions:

1. How late can visual feedback be and still help someone who is speaking or learning a movement?
2. Which cues in the sound separate k, p and t, and how much audio after the release do they need?

It adds to [../phonetic_buckets/LITERATURE_REVIEW.md](../phonetic_buckets/LITERATURE_REVIEW.md) (entries [L1] to [L48])
and does not repeat it. It is a focused search, not a systematic review.

**Short answers.**

- **No study found tests delay for someone watching a display of their own speech sounds, and none tests deaf
  learners doing so.** Every latency number below is borrowed from a different task.
- Anything meant to feel live should appear within **about 100 ms** of the event. This is an analogy, not a
  measurement on our task.
- A **place label** ("that was a k") that appears after the stop has **no supported deadline**.
- Most of the place information in p / t / k is in the **first 20 to 50 ms** after the release. Velars (k, g) need
  longer than the others.

## Words used

| Word | Meaning |
|---|---|
| **stop** | A consonant made by blocking the mouth and then letting go: p t k b d g. |
| **closure** | The blocked part. Nearly silent. |
| **release** | The instant the block opens. |
| **burst** | The short click-like noise at the release, a few to a few tens of milliseconds long. |
| **transition** | The movement of the vowel's resonances right after (or before) the consonant. |
| **formant** | A resonance of the mouth and throat, seen as a peak in the spectrum. F1, F2, F3 count upward. |
| **place** | Where the mouth is blocked: lips (p, **bilabial**), ridge behind the teeth (t, **alveolar**), soft palate (k, **velar**). |
| **voiceless / voiced** | p t k / b d g in English. |
| **CV syllable** | Consonant then vowel, such as "ka". |
| **gating** | A listening test that plays only the first N ms of a sound and asks what it was. |
| **visual lag** | The picture comes after the sound. A live display is always a visual lag. |
| **visual lead** | The picture comes first, as lips do in natural speech. People tolerate this far more. |
| **implicit learning** | The movement system recalibrating itself without the person deciding to. |
| **explicit learning** | The person noticing an error and deliberately changing what they do. |
| **knowledge of results** | Feedback after the attempt that says how it went. |
| **balanced accuracy** | The share correct for each class, averaged. Chance is 0.50 for two classes, 0.33 for three. |

## How each reference was checked (2026-12-22)

- Every DOI below was resolved against Crossref by `scripts/verify_citations.py`. The output is in
  `results/citation_verification.json` (28 of 28 resolved). Title, authors, year and journal were compared by eye.
  A DOI check shows the paper exists. It does not check the finding quoted from it.
- K2, and the conference copy linked under K1, have no DOI.
- **Marks** say what was actually read:
  - **(paper)**: the text of the paper, or at least the sections that report the result.
  - **(abstract)**: the abstract only.
  - **(secondary)**: another paper's account of it. The source is named. Treat with more caution.
  - **(not read)**: only the bibliographic record. No finding is quoted.

**Population tags:** `TH-adult` typical-hearing adults, `D` deaf, `HoH` hard of hearing, `CI` cochlear implant users,
`ASR` engineering, `cog` cognitive psychology, `motor` movement-learning experiments without speech,
`PWS` people who stutter, `AOS` people with apraxia of speech (a motor speech disorder after brain injury).

**The big caveat.** No study here used a ribbon-style display, and none measured a deaf learner's tolerance for delay.

---

## 1. How late can visual feedback be?

The studies fall into five different situations. None is exactly ours, so each says what it tested.

### 1a. Watching a talker whose picture lags the sound (perception, not the watcher's own speech)

- **K1. Grant, K. W., van Wassenhove, V., & Poeppel, D. (2004).** Detection of auditory (cross-spectral) and
  auditory-visual (cross-modal) synchrony. *Speech Communication* 44(1-4), 43-53.
  https://doi.org/10.1016/j.specom.2004.06.004 — `TH-adult`
  - **Finding (abstract):** people failed to notice asynchrony from about **45 ms of visual lag** to 200 ms of visual
    lead. Sound-only judgements were far sharper (-17 to +23 ms).
  - **Note:** this is *noticing* a mismatch on a video of another person. An earlier conference version with the same
    pattern is at https://www.isca-archive.org/avsp_2003/grant03_avsp.pdf **(paper)**.
- **K2. Grant, K. W., & Greenberg, S. (2001).** Speech intelligibility derived from asynchronous processing of
  auditory-visual information. *AVSP 2001*. https://www.isca-archive.org/avsp_2001/grant01_avsp.pdf (no DOI) —
  `TH-adult`
  - **Finding (paper, excerpts):** with the sound leading, intelligibility dropped at the shortest lag tested,
    **40 ms**, and kept falling to the sound-only level at 400 ms. With the picture leading it stayed stable to
    160-200 ms.
- **K3. van Wassenhove, V., Grant, K. W., & Poeppel, D. (2007).** Temporal window of integration in auditory-visual
  speech perception. *Neuropsychologia* 45(3), 598-607. https://doi.org/10.1016/j.neuropsychologia.2006.01.001 —
  `TH-adult`
  - **Finding (abstract):** an audio-visual illusion that needs the two signals to be fused held from **30 ms of
    visual lag** to 170 ms of visual lead.
- **K4. McGrath, M., & Summerfield, Q. (1985).** Intermodal timing relations and audio-visual speech recognition by
  normal-hearing adults. *JASA* 77(2), 678-685. https://doi.org/10.1121/1.392336 — `TH-adult`
  - **Finding (abstract):** when voice pulses were delayed behind the lips, up to 80 ms mattered little to the group
    and 160 ms removed all benefit. For simple tone-and-lips-shape stimuli, the just-detectable difference was 79 ms
    with sound first and 138 ms with sound second.
  - **Watch the direction:** the 80 and 160 ms results delay the *sound*, so they are a **visual lead**. They do not
    say a display may be 80 ms late. Only the 79 ms figure is in our direction.
- **K5. Başkent, D., & Bazo, D. (2011).** Audiovisual asynchrony detection and speech intelligibility in noise with
  moderate to severe sensorineural hearing impairment. *Ear and Hearing* 32(5), 582-592.
  https://doi.org/10.1097/AUD.0b013e31820fca23 — `HoH`
  - **Finding (paper, excerpt of the discussion):** hearing-impaired listeners were as sensitive to asynchrony as
    normal-hearing listeners. Do not assume a hard-of-hearing learner tolerates more delay. These listeners still
    had usable hearing.

### 1b. Seeing your own face late while speaking

- **K6. Chesters, J., Baghai-Ravary, L., & Möttönen, R. (2015).** The effects of delayed auditory and visual feedback
  on speech production. *JASA* 137(2), 873-883. https://doi.org/10.1121/1.4906266 (PMC4477042) — `TH-adult`
  (22 recruited, 21 analyzed)
  - **Finding (paper):** participants repeated sentences while watching video of their own face delayed by 200, 400 or
    600 ms. With normal hearing of their own voice, the delayed video changed **none** of the speech measures. When
    their voice was also delayed by 200 ms, video delayed 200 or 400 ms added speech errors and 600 ms did not.
  - **Use:** a late picture of the face did not by itself disrupt fluent hearing speakers. It says nothing about
    learning, about a display of sounds, or about speakers who cannot hear themselves.
- **K7. Hudock, D., Dayalu, V. N., Saltuklaroglu, T., & Stuart, A. (2011; online 2010).** Stuttering inhibition via
  visual feedback at normal and fast speech rates. *International Journal of Language & Communication Disorders*.
  https://doi.org/10.3109/13682822.2010.490574 — `PWS` adults (10)
  - **Finding (abstract):** watching one's own mouth reduced stuttering at 0, 50, 200 and 400 ms of delay (27% to 62%
    reduction). The three delayed conditions did not differ from each other.
  - **Use:** shows speakers can be influenced by delayed video of themselves. It sets **no tolerance limit**.

### 1c. Hearing your own voice late while learning to change it (speech, but sound and not a display)

- **K8. Max, L., & Maffett, D. G. (2015).** Feedback delays eliminate auditory-motor learning in speech production.
  *Neuroscience Letters* 591, 25-29. https://doi.org/10.1016/j.neulet.2015.02.012 — `TH-adult`
  - **Finding (abstract):** speakers normally adjust their vowels when their heard voice is altered. A delay of
    **100 ms** or more removed that adjustment completely.
- **K9. Mitsuya, T., Munhall, K. G., & Purcell, D. W. (2017).** Modulation of auditory-motor learning in response to
  formant perturbation as a function of delayed auditory feedback. *JASA* 141(4), 2758-2767.
  https://doi.org/10.1121/1.4981139 — `TH-adult`
  - **Finding (abstract):** a small but real adjustment remained at 100 ms, unlike K8. The amount fell steadily as
    delay grew from zero.
  - **Use (8, 9):** for the speech movement system, there is no safe plateau below 100 ms. Sooner is better.

### 1d. Seeing the result of a reaching movement late (no speech)

- **K10. Kitazawa, S., Kohno, T., & Uka, T. (1995).** Effects of delayed visual information on the rate and amount of
  prism adaptation in the human. *Journal of Neuroscience* 15(11), 7644-7652.
  https://doi.org/10.1523/JNEUROSCI.15-11-07644.1995 — `motor`
  - **Finding (abstract):** learning to reach through shifting prisms was fastest with no delay, significantly slower
    with **50 ms**, and changed only gradually at longer delays.
- **K11. Hadjiosif, A. M., Dajaj, K., Ranjan, T., & Smith, M. A. (2025).** Tiny visual latencies can profoundly impair
  implicit sensorimotor learning. *Scientific Reports* 15. https://doi.org/10.1038/s41598-025-98652-2 — `motor`
  - **Finding (paper, abstract, results):** with a cursor that tracked the hand continuously, cutting display latency
    from 85 to 25 ms raised implicit learning by about 50% and lowered explicit learning by a similar proportion.
    300 ms was worse again for implicit learning. The effect per millisecond was largest below 100 ms.
  - **Use:** strong, but it is a hand and a continuous cursor. A stop label is neither continuous nor a position.
- **K12. Brudner, S. N., Kethidi, N., Graeupner, D., Ivry, R. B., & Taylor, J. A. (2016).** Delayed feedback during
  sensorimotor learning selectively disrupts adaptation but not strategy use. *Journal of Neurophysiology* 115(3),
  1499-1511. https://doi.org/10.1152/jn.00066.2015 — `motor`
  - **Finding (abstract):** delayed feedback weakened implicit adaptation. Deliberate strategy use was not harmed, and
    people learned the task in a similar way whatever the delay.
- **K13. Schween, R., & Hegele, M. (2017).** Feedback delay attenuates implicit but facilitates explicit adjustments to
  a visuomotor rotation. *Neurobiology of Learning and Memory* 140, 124-133.
  https://doi.org/10.1016/j.nlm.2017.02.015 — `motor`
  - **Finding (abstract):** with feedback shown only after each movement, delays of 0, 200 and 1500 ms gave similar
    overall learning. Longer delay meant less implicit and more explicit learning.
  - **Use (12, 13):** a stop label is after-the-fact, categorical feedback. It mostly feeds explicit learning, which
    these studies find robust to delay.

### 1e. Instant versus delayed "how did that go?" feedback

- **K14. Swinnen, S. P., Schmidt, R. A., Nicholson, D. E., & Shapiro, D. C. (1990).** Information feedback for skill
  acquisition: instantaneous knowledge of results degrades learning. *Journal of Experimental Psychology: Learning,
  Memory, and Cognition* 16(4), 706-716. https://doi.org/10.1037/0278-7393.16.4.706 — `motor`
  - **Finding (abstract):** on timing tasks, feedback given instantly led to *worse* later retention than the same
    feedback a few seconds later, probably because it stopped learners judging their own attempt first.
- **K15. Austermann Hula, S. N., Robin, D. A., Maas, E., Ballard, K. J., & Schmidt, R. A. (2008).** Effects of feedback
  frequency and timing on acquisition, retention, and transfer of speech skills in acquired apraxia of speech.
  *JSLHR* 51(5), 1088-1113. https://doi.org/10.1044/1092-4388(2008/06-0042) — `AOS` adults (4 and 2)
  - **Finding (abstract):** reduced or delayed feedback helped 3 participants. In 3 other cases feedback made no clear
    difference. Weak, mixed evidence, but it is speech.

### 1f. The one deaf-training statement found

- **K16. Öster, A.-M. (1996).** Clinical applications of computer-based speech training for children with hearing
  impairment. *ICSLP 1996*, 157-160. https://doi.org/10.21437/ICSLP.1996-40 — `D/HoH` children
  - **Finding (paper, excerpt):** design guidance says visual feedback "should be shown immediately and without
    delay", and lists delay among reasons earlier aids were little used.
  - **Use:** clinical opinion. The excerpt read reports no delay experiment and gives no number.

## 2. Which cues separate k, p and t, and how much audio do they need?

**The picture in one paragraph** (textbook account, introduced in [L17] and [L18]). At the release, air rushes through the opening. The noise is shaped by the space in
front of the blockage. For p there is almost nothing in front (the lips are the front), so the noise is weak and spread
out, falling toward high frequencies. For t there is a tiny space, so the energy is high. For k the space is larger, so
there is one compact middle-frequency peak, whose position moves with the following vowel. Then the vowel's formants
move as the mouth opens.

### 2a. What listeners need (gating)

- **K17. Kewley-Port, D., Pisoni, D. B., & Studdert-Kennedy, M. (1983).** Perception of static and dynamic acoustic
  cues to place of articulation in initial stop consonants. *JASA* 73(5), 1779-1793.
  https://doi.org/10.1121/1.389402 (PMC3515858) — `TH-adult`
  - **Finding (paper):** from natural syllables cut short, listeners identified place from the first **20 ms** for
    b 96%, d 94%, **g 73%**, and from **40 ms** for b 99%, d 98%, g 90%. A single frozen spectrum at the release was
    much worse (60%) than stimuli that kept the change over time (84-90%).
  - **Limit:** voiced stops only, clean isolated syllables, few talkers. g is k's voiced partner, not k.
- **K18. Tekieli, M. E., & Cullinan, W. L. (1979).** The perception of temporally segmented vowels and consonant-vowel
  syllables. *JSHR* 22(1), 103-121. https://doi.org/10.1044/jshr.2201.103 — `TH-adult`
  - **Finding (abstract):** place was identified above chance from the first **10 ms** of a syllable.
  - **Finding (secondary):** Jongman & Miller (K22) report 54% correct place for p t k at 10 ms. Nossair & Zahorian
    (K23) report that voiceless stops needed 17 ms on average, voiced 34 ms.
- **K19. Winitz, H., Scheib, M. E., & Reeds, J. A. (1972).** Identification of stops and vowels for the burst portion
  of /p, t, k/ isolated from conversational speech. *JASA* 51(4B), 1309-1317.
  https://doi.org/10.1121/1.1912976 — **(not read)**. The one study found on bursts cut from conversation. The one
  second-hand account found was internally inconsistent, so no number is quoted.
- **K20. Smits, R., ten Bosch, L., & Collier, R. (1996).** Evaluation of various sets of acoustic cues for the
  perception of prevocalic stop consonants. I. Perception experiment. *JASA* 100(6), 3852-3864.
  https://doi.org/10.1121/1.417241 — `TH-adult` (Dutch)
  - **Finding (abstract):** burst-only, burst-removed and swapped-burst syllables. **Velar bursts were the most useful
    bursts.** The burst dominated before front vowels (as in "key"), the transitions mostly before other vowels.
    Bursts mattered more for voiceless than for voiced stops.
  - **Use:** which cue carries k depends on the next vowel. A classifier should see burst and transition together.

### 2b. What machines get from how much audio

- **K21. Forrest, K., Weismer, G., Milenkovic, P., & Dougall, R. N. (1988).** Statistical analysis of word-initial
  voiceless obstruents: preliminary data. *JASA* 84(1), 115-123. https://doi.org/10.1121/1.396977 — `TH-adult` (10),
  `ASR`
  - **Finding (paper):** four **spectral moments** (the spectrum's centre, spread, lopsidedness and peakiness)
    classified p t k at about **80%** from the first 10 ms after the burst and **92%** from the first 40 ms. Words
    were read in one carrier sentence, with few vowel contexts.
- **K22. Jongman, A., & Miller, J. D. (1991).** Method for the location of burst-onset spectra in the
  auditory-perceptual space. *JASA* 89(2), 867-873. https://doi.org/10.1121/1.1894648 — `TH-adult`, `ASR`
  - **Finding (paper):** burst-onset peaks alone gave 98% on the tokens used to design the rule but **70%** on new
    speakers and vowels.
  - **Use:** a warning about optimistic numbers, and about using only the onset.
- **K23. Nossair, Z. B., & Zahorian, S. A. (1991).** Dynamic spectral shape features as acoustic correlates for initial
  stop consonants. *JASA* 89(6), 2978-2991. https://doi.org/10.1121/1.400735 — `TH-adult`, `TH-child` (30), `ASR`
  - **Finding (paper), machine:** tested on 15 speakers not used in training. One 25 ms spectrum at the burst gave
    about 84% place for voiceless stops. Smooth spectral shape tracked over time beat formants. For voiceless stops,
    accuracy **stopped rising at 40 ms** after the burst (60 ms for voiced). Over 60 ms, all six stops reached 93.7%.
  - **Finding (paper), 5 listeners:** voiceless stops **93.5% from 50 ms** and **97.0% from 100 ms** after burst
    onset (six possible answers, 9 talkers).
  - **Limit:** carefully spoken single syllables with hand-marked burst onsets.
- **K24. Ali, A. M. A., Van der Spiegel, J., & Mueller, P. (2001).** Acoustic-phonetic features for the automatic
  classification of stop consonants. *IEEE Transactions on Speech and Audio Processing* 9(8), 833-841.
  https://doi.org/10.1109/89.966086 — `ASR`
  - **Finding (abstract):** hand-designed features reached **90% place** on stops from continuous TIMIT speech,
    60 speakers not used in design. All six stops. The abstract does not say how much audio was used.
- **K25. Suchato, A., & Punyabukkana, P. (2005).** Factors in classification of stop consonant place of articulation.
  *Interspeech 2005*, 2969-2972. https://doi.org/10.21437/Interspeech.2005-131 — `ASR` (4 speakers)
  - **Finding (paper):** the useful information fell into four groups: burst loudness, burst shape, formant position
    and formant movement. 89.7% place with 15 measurements (83.0% with the four summary factors), leaving one token
    out, with hand-marked landmarks. Leaving one token out is not the same as testing new speakers.
- **K26. Karjigi, V., & Rao, P. (2013).** Knowledge-based features for place classification of unvoiced stops.
  *Journal of Intelligent Systems* 22(3), 215-228. https://doi.org/10.1515/jisys-2013-0041 — `ASR`
  - **Finding (paper):** burst and vowel-transition features together reached **84.4%** on p t k before vowels in
    TIMIT, better than burst band energies alone.
- **K27. Johnson, A. A., Reidy, P. F., & Edwards, J. R. (2018).** Quantifying robustness of the /t/-/k/ contrast using
  a single, static spectral feature. *JASA* 144(2), EL105-EL111. https://doi.org/10.1121/1.5049702 (PMC6086688) —
  `TH-adult` (21)
  - **Finding (paper):** the burst's centre frequency in a 25 ms window (5 ms before to 20 ms after the release)
    separated word-initial t and k with 95% accuracy, **when the speaker and the following vowel were known** to the
    statistical model.
  - **Use:** a live system knows neither. Our one-number centroid scores 0.76 for k vs t on unseen speakers.
- **K28. Ananthapadmanabha, T. V., Prathosh, A. P., & Ramakrishnan, A. G. (2014).** Detection of the closure-burst
  transitions of stops and affricates in continuous speech using the plosion index. *JASA* 135(1), 460-471.
  https://doi.org/10.1121/1.4836055 — `ASR`
  - **Finding (abstract):** a simple measure of sudden energy rise, plus a periodicity measure, finds release instants,
    tested on all of TIMIT.
  - **Use:** not about place. A candidate to replace our release detector, which finds only about half of p releases.

### 2c. Two background entries for the older lead

- **K29. Kewley-Port, D. (1983).** Time-varying features as correlates of place of articulation in stop consonants.
  *JASA* 73(1), 322-335. https://doi.org/10.1121/1.388813 — `TH-adult`
  - **Finding (abstract):** judges *looking at pictures* of how the spectrum changed over the first 40 ms identified
    place for b d g at 88% (92% male talkers, 78% the one female talker). Not a listening test.
## How our result compares

Ours: trained model, **30 ms after an estimated release**, speakers and sentences both unseen, continuous read speech
(ARCTIC), median speaker (worst speaker). Source: `results/place_curve.csv`.

| Audio after release | k vs p | k / p / t |
|---|---|---|
| 5 ms | 0.797 (0.708) | 0.689 (0.556) |
| 10 ms | 0.823 (0.769) | 0.747 (0.617) |
| 20 ms | 0.837 (0.814) | 0.776 (0.653) |
| **30 ms** | **0.848 (0.727)** | **0.785 (0.625)** |
| 40 ms | 0.848 (0.711) | 0.800 (0.613) |
| 60 ms | 0.863 (0.716) | 0.806 (0.634) |
| 80 ms | 0.858 (0.775) | 0.799 (0.671) |

- **Shape of the curve: agrees.** Most of the gain is in by 20-40 ms, as in K17, K21 and K23.
- **Level: lower than listeners and most older machine results.** Listeners reach 93.5% on voiceless stops with 50 ms
  (K23). Machines report about 84-92% (K21, K23, K26) on voiceless stops.
- **These are not like-for-like.** The older studies mostly use careful syllables or word onsets, hand-marked release
  times, and easier splits. We use running speech in every context, an estimated release and a strict split. The
  literature does not say how much each difference costs.
- **One hint from our own data:** trained and tested within one speaker, the same model scores 0.916 (k vs p) and
  0.857 (k / p / t) at 30 ms, so part of the gap is unfamiliar speakers.
- **Our scores cover only stops where a release was detected:** about 92% of k, 58% of p and 77% of t. They are not
  accuracy over all stops.
- **Waiting longer does not close the gap.** 60 or 80 ms gives only about 0.02 more than 30 ms.

## What this means for the latency target

**What the timing already costs.** The release comes a median 62 ms after the labeled start of /k/, 73 ms for /p/ and
45 ms for /t/. Adding 30 ms of evidence gives about **92, 103 and 75 ms** from the labeled start, before waiting for
the audio chunk (up to 10 or 50 ms), compute and screen refresh. So no place label can be simultaneous with the start
of the stop.

**The router baseline** is at best about 192 ms from the labeled start, roughly 120-130 ms after the release (a rough
subtraction of medians, not a measurement).

| What is shown | Target | How well supported |
|---|---|---|
| Live events that should feel part of the sound (closure gap, voicing on/off) | **at most 100 ms** after the event; **about 45 ms** as a stretch goal | **By analogy only.** 40-45 ms is where hearing people notice or lose benefit from a lagging talker video (K1, K2). 100 ms is where delayed hearing of one's own voice removed (K8) or nearly removed (K9) speech adjustment. Reaching studies show costs from 50 ms, and between 25 and 85 ms (K10, K11). |
| Place label (k / p / t) shown after the stop | **No deadline found.** Working choice: within **100 ms of the release** | **The 100 ms is an engineering choice, not a finding.** Explicit learning from after-the-fact feedback was not harmed by delay (K12; K13, up to 1500 ms), and feedback a few seconds late beat instant feedback for retention (K14, weakly K15). |
| Anything, for a **deaf** learner | **Unknown** | No source measures it. K16 asks for "immediately" without a number. |

- **Can a small classifier meet 100 ms after the release?** On paper, yes: 30 ms evidence + up to 10 ms chunk + under
  1 ms compute is about 41 ms; with 50 ms chunks, about 81 ms. Screen delay is extra. The measured numbers belong to
  the timing script (`scripts/04_timing.py`, `05_stream_eval.py`), not to this review.
- **What the literature does not justify:** trading accuracy for a few tens of milliseconds on the place label. If
  40 ms more audio made the label reliably better, the learning studies give no reason to refuse it.
- **One caution about speed and guidance:** feedback that is instant and on every attempt can become a crutch
  ([L43], K14). That is about *how often* and *how soon* a learner sees it, which is a teaching-design choice separate
  from how fast the software is.

## Leads that turned out different from their description

| Lead | What it actually is |
|---|---|
| Chesters et al., delayed visual feedback | Video of the speaker's own face. The delay had no effect unless hearing was also delayed (K6). |
| "Tiny visual latencies" | A reaching task with a cursor, not speech (K11). |
| ScienceDirect S1074742716303446 | Schween & Hegele. Feedback after the movement; total learning did not differ with delay (K13). |
| Hudock et al. 2011 | Reduced stuttering at every delay tested. Gives no tolerance limit (K7). |
| Grant et al. 2004 | Detecting asynchrony, not learning; the watched face is someone else's (K1). |
| Kewley-Port 1983, 10.1121/1.388813 | Judges read pictures of spectra, voiced stops only. The listening test is the other 1983 paper (K29, K17). |
| PMC6086688, t/k single feature | Needs the speaker and vowel to be known (K27). t vs k only. |
| "Prathosh et al. 2014" | First author is Ananthapadmanabha. About finding releases, not place (K28). |

## Gaps found

- **No delay study with a display of one's own speech sounds**, concurrent or after the fact. This is an open
  experiment that needs participants.
- **No delay study with deaf speakers** in any of these tasks. A deaf learner may have no heard sound to compare the
  display with, so the audio-visual synchrony numbers may not apply at all.
- **No gating study of p vs t vs k in running speech** with numbers that could be checked. K19 is closest and was not
  read. K17 covers voiced stops only.
- **Nothing on unreleased stops:** the studies in section 2 are about stops with a release.
- **Deaf speakers' stops:** none of the cue studies used them ([L30] reports reduced place differences).
- Entries marked (abstract) were not read in full, so their methods and sample sizes are not all checked.
