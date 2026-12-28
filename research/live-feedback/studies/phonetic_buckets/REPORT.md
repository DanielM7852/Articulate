# Phonetic buckets: what the S/SH results say about the other five sound categories

**Question.** The [S/SH study](../s_vs_sh/REPORT.md) split the job between two engines: the pretrained recognizer *routes* (decides
which sound happened) and a direct acoustic measurement *draws* (gives the fast, continuous trace). Does that split
hold for every category in the project's six-category table? What should each category's part of the ribbon show to a deaf learner? Where
should the categories be split, merged or re-cut?

**Status.** Research and design reasoning only. No product code was built. The one sketch (fig06) is titled as a
sketch. The choice of normalization is left to the project owner.

**Data.** CMU ARCTIC: 7 adult speakers of typical speech (4 US, 1 Canadian, 1 Scottish, 1 Indian English; 5 men,
2 women), reading aloud. 2,997 clips and 101,222 labeled speech sounds, with automatically aligned *dictionary*
labels. The recognizer (called the *generalist* or the *router* here) had already decoded these clips for the S/SH study; it was not rerun. Measured 2026-12-20, about 2 minutes
of CPU in total.

**Tags.** Every claim carries one:

- **[M]** measured here. It names the script in `scripts/` and the output in `results/`.
- **[L]** literature. The numbered entry in [LITERATURE_REVIEW.md](LITERATURE_REVIEW.md), with a verified DOI.
- **[R]** reasoning: my inference, not tested.

**New concepts** are explained in [CONCEPTS.md](../../CONCEPTS.md), section 20.

---

## Level 1: the answer on one page

**1. The router can't steer live drawing.**

- The generalist names the bucket well. Live, 86–97% of sounds land in the right bucket, and false alarms are rare.
- But its answer reaches the screen a median 142–195 ms after a sound starts (a best case; see the correction in Level 3), and sounds last a median 70–120 ms.
- So for 82% of vowels and 96–99% of consonants, the answer arrives *after the sound has ended* **[M]** (fig01).
- Practically, the router can only confirm or restyle what was already drawn. In practice mode, the *prompt* already
  says which sound is expected, so the prompt, not the router, should choose what to draw **[R]**.

**2. The routing-and-drawing split holds for four of the six categories.**

- It holds for vowels, fricatives, nasals and approximants. Each has a continuous cue to draw: resonances (formants)
  for vowels and approximants, where the hiss sits for fricatives, and a low-resonance hum for nasals.
- Stops and affricates have no continuous cue worth drawing. What happens is *events*: a silent closure, a release
  burst, and voicing that starts or stops. For them the ribbon should draw timing, not a meter **[M]+[R]**.

**3. Voicing should be its own channel, shared by fricatives, stops and affricates.**

- One cheap cue (periodicity, meaning how regularly the waveform repeats) separates voiced from voiceless sounds about
  equally well in all three: within-speaker AUC 0.83–0.86 **[M]**.
- It transfers between speakers better than the S/SH centroid does **[M]**.
- Voicing is invisible on the lips [L2]. The VOT difference between /t/ and /d/ is one of two measures that explained
  about 70% of deaf adolescents' intelligibility [L27].
- Voicing also cuts across that table. A shared voicing channel lets z vs s, v vs f, d vs t and j vs ch all reuse one
  visual.

**4. Draw what the mirror can't show.**

- Deaf learners are often expert lip-readers [L4, L5]. Lip places (/p b m/, /f v/, /w/) are visible, while voicing,
  nasality and tongue positions behind the teeth are not [L1, L2].
- The cheap acoustic cue for f vs th is near chance (within-speaker AUC 0.63) **[M]**, but the difference is visible
  on the face.
- So spend ribbon channels on what is invisible: voicing, nasal vs oral, s vs sh, t vs k, r vs l, and vowel tongue
  position **[R]**.

**5. Per-sound marks are too fast to read while speaking.**

- Read speech runs at 11.5 sounds per second, and the bucket changes 10 times per second **[M]**.
- Live, show the *one* target being practised. Show the full ribbon as a replay after the utterance, which is also
  when the router's confirmations exist **[R]**.

**Proposed changes to the table** (detail in Level 2):

- **Keep** the vowel, fricative, affricate and approximant glyphs.
- **Re-cut stops.** Show the closure gap plus the voicing channel. Never score the release star. Flaps (the t in
  "water") and glottal stops count as no-penalty variants of /t/, and the router's glottal stops are mostly the onset
  of a vowel, so they shouldn't be shown as stops.
- **Re-cut nasals.** The measurable, clinically relevant thing is "is air going through the nose *when it should*"
  [L31], not m vs n vs ng. m is visible on the lips, and the router names all three at 98–99% **[M]**.
- **Move /h/** out of fricatives into a "breath" mark joined to the next vowel. **Keep θ/ð** in fricatives but give
  them no acoustic target. **Treat syllabic consonants** (the n in "button") as the consonant's glyph with no vowel
  expected.

**What stays open for the project owner:** which normalization to use per category. Options are laid out in each
card's (e). The vowel result repeats the S/SH warning in a new form:

- z-scoring each speaker's vowels (Lobanov) hides *all* of a compressed vowel space, which is the documented deaf
  vowel error.
- Subtracting each speaker's average (log-mean) hides any error that shifts every vowel the same way, such as a
  tongue that sits too far back **[M]**.

**What none of this shows:** anything about deaf speakers, children or spontaneous speech. All of it is typical adults
reading aloud.

---

## Level 2: the evidence

### The vocabulary used below

| Term | Meaning here | Everyday analogy, and where it breaks |
|---|---|---|
| **Bucket** | One of the project's six sound categories, and the glyph family it gets on the ribbon | A lane in a swimming pool. *Breaks:* sounds overlap in time (coarticulation), so lanes bleed into each other. |
| **Cue** | A number measured from the audio that carries a contrast (e.g. the centroid for s vs sh) | A thermometer. *Breaks:* one cue rarely carries a contrast alone; listeners combine several. |
| **Route** | Decide *which* sound happened (the generalist's job) | A referee's call. *Breaks:* the call comes after the play, and it reports the expected category, not what the mouth did. |
| **Draw** | Show a cue continuously as it happens (the acoustic job) | A speedometer. *Breaks:* for stops nothing continuous is happening, so there is no needle to move. |
| **Confirm / provisional** | A glyph drawn immediately is *provisional*, then restyled when the router agrees (*confirmed*) or disagrees | Track changes being accepted. |
| **Abstain** | Show "unknown" instead of a mark when the audio or the cue is unreliable | A blank on a quiz instead of a guess. A confident wrong mark teaches the error. |
| **Contrast** | The difference between the learner's own attempts at two sounds (e.g. their s minus their sh) | Two readings from the same thermometer. Independent of the thermometer's offset, which is why it survives speaker and microphone differences. |
| **Within / pooled separability** | ROC-AUC inside one speaker vs with all speakers on one scale | "Is the information in this person's speech?" vs "does one ruler fit everyone?" |
| **Transfer index** | SD across speakers of each speaker's midpoint between two sounds, divided by the typical gap between them | Below ~0.3, one population line works for most people. Above ~0.5 (s/sh is 0.56), some people's line is in the wrong place. |

### How to read each card

Each card answers the same eight questions, (a) to (h), then has a table with one row per example sound:

- **Router recall:** live replay, "lenient" (accepts ordinary connected-speech variants such as a flapped t)
  **[M: 02 → generalist_by_phone.csv]**.
- **Worst speaker's recall.**
- **Delay to screen.**

Separability numbers come from **[M: 04 → contrasts.csv]**. "Within" is the median over the 7 speakers, with the worst
in brackets. "LOSO" is balanced accuracy at a line drawn on the other six speakers, with the worst speaker in brackets.

![Router lag vs sound duration](figures/fig01_router_lag_vs_duration.png)

*How to read it:*

- **Grey lines:** how long each bucket's sounds last (10th–90th percentile; the dot is the median).
- **Blue lines:** when the live router's first correct phone reaches the screen, timed from the same sound's start.

*What to notice:*

- The blue dots sit to the right of the grey lines' ends for every bucket.
- The router's median answer arrives 63–98 ms *after* the sound ends **[M: 05 → route_lag_vs_end.csv]**.

*Why it matters:* routing can't decide what to draw while a sound is happening. It can only relabel the past.

---

### Card 1: Vowels (ea in seat /i/, a in cat /æ/, i in bike /aɪ/)

**(a) Articulation.**

- The vocal tract is open and the voice buzzes. The tongue's height and front–back position, and the lips' rounding,
  set the resonances.
- **Visible:** lip rounding (ee vs oo) and jaw opening (ee vs ah). Tongue front–back is not visible when the lips are
  spread (ee vs i is hard to see) **[R]**, building on [L1, L2] for consonants. Vowel visemes were not reviewed.

**(b) Cue.**

- **F1 and F2** (the first two resonances) are continuous. F1 rises as the mouth opens; F2 rises as the tongue moves
  forward [L6].
- For "bike" (/aɪ/), the cue is a *path* from an ah-like start toward an ee-like end, not a point [L9].
- Even "steady" vowels move a little, and listeners use that movement [L8].

**(c) Engine.**

- **Drawing:** formants work, as Articulate's vowel mapper already shows (about 75 ms to lock on and 0.3 s for a
  measurable hold, from its README).
- **Routing:** gets the *bucket* right (97.8%) and is fastest for vowels (median 142 ms) **[M]**.
- But the router is the weakest of all at vowel *identity*: 69% strict and 84% lenient, worst speaker 74% (ksp)
  **[M]**. Part of that is dialect (Scottish and Indian English vowels against General American dictionary labels), and
  part is that unstressed vowels reduce.
- **Verdict:** for vowels, the drawn cue should be the authority on *where* the vowel is. The router only confirms
  "a vowel happened" **[R]**.

**(d) Reliability [M: 04].**

| Contrast and cue | Within (worst) | Pooled | LOSO (worst) | Transfer index |
|---|---|---|---|---|
| ee vs oo, F2 | 0.94 (0.83) | 0.88 | 0.89 (0.65) | 0.34 |
| ee vs i (seat vs sit), F1 | 0.86 (0.73) | 0.83 | 0.79 (0.60) | 0.32 |
| a vs e (cat vs bet), F1 | 0.66 (0.56) | 0.62 | 0.60 (0.51) | 1.37 |
| ah vs ee, F1 | 0.97 (0.94) | 0.97 | 0.91 (0.78) | 0.21 |
| moving vs steady vowel, path length | 0.71 (0.65) | 0.70 | 0.67 (0.63) | 0.32 |
| bike vs father (ay vs aa), path length | 0.85 (0.74) | 0.85 | 0.80 (0.72) | 0.17 |

- Big contrasts (ee/oo, ah/ee) are reliable. Neighbouring vowels (a/e) are weak on a single formant in connected
  speech.
- Nearest-centroid identification of 9 steady vowels (chance 11%) **[M: 04 → vowel_normalization.csv]**:
  - 61% when the centroids come from the same speaker's own vowels
  - 49% across speakers with no normalization
- These are low absolute numbers because vowels in read sentences are short (median 75 ms) and the LPC formants are
  crude.
- **Moving vowels:** the median 20%→80% path in natural-log formant units is 0.43 for "bike", 0.38 for "how" and 0.62
  for "boy", vs 0.14–0.22 for steady vowels **[M: 04 → vowel_dynamics.csv]**. The steady vowel with the most movement
  is "oo" (0.22), which is fronting.

**(e) Normalization.**

- Formants scale with vocal-tract length, so men, women and children differ [L6]. fig04 shows the same map shape
  shifted for each speaker.
- Measured on the 9-vowel task (pooled accuracy) and a synthetic stress test **[M: 04 →
  vowel_normalization.csv, vowel_normalization_stress.csv]**:

| Option | Uses the learner's own vowels? | Accuracy | Shows a 50 % squeeze toward the centre | Shows F2 lowered 15 % on every vowel |
|---|---|---|---|---|
| None (population scale) | no | 0.49 | 100 % | 100 % |
| Sex-group shift (target-free) | no | 0.56 | 100 % | 100 % |
| Log-mean (subtract the speaker's average) | **yes** | 0.58 | 100 % | **0 %** |
| Lobanov (z-score per speaker) | **yes** | 0.57 | **0 %** | **0 %** |

- **The three families from the S/SH work apply here too.**
  - **Target-free sizing** from a voice-group choice plus a neutral "uh", which Articulate already ships, with error
    0.38–0.55 reference radii per its README.
  - **Clinician-verified anchors**, where a clinician confirms the learner's ee/ah/oo before they set targets.
  - **A contrast-centred display**: show the distance between the learner's own ee and oo, which is the quantity
    linked to intelligibility [L27].
- **Never Lobanov for learners.** A squeezed vowel space is the documented deaf and CI pattern (Articulate's
  calibration memo), and Lobanov erases it by construction **[M]**.

**(f) Correctness.**

- The vowel target depends on dialect. This data shows big regional shifts (fig04: awb's Scottish vowels, ksp's
  Indian English vowels), and Articulate's game research found a consistent offset between the Hillenbrand and
  Peterson & Barney references.
- **Who decides:** a clinician picks the reference variety and confirms anchors. The app shows distance only, as
  vowel-mapper already does (no "correct" wording).
- **No penalty for:**
  - vowel reduction to schwa in unstressed syllables
  - diphthongs that stop short of the held endpoints [L9]
  - dialect vowel mergers such as cot–caught

**(g) Display.**

- **Keep the dot and target for *held* vowels.**
- **Adjust "short path" to "every vowel is a short trail".** Steady vowels make short trails and diphthongs long ones
  (0.71–0.85 within-speaker AUC for path length) **[M]**, and even steady vowels move [L8].
- Prior visual vowel feedback for deaf children helped some targets for some children [L34, L36].
- SpeechViewer gave wrong feedback on quiet, hypernasal and high-pitched speech [L36], which are typical features of
  deaf speech.
- **Abstain when:**
  - the formant tracker rejects the frame (the mapper already does)
  - the vowel is shorter than the tracker's lock-on time (about 75 ms)
  - a nasal is adjacent: vowel-mapper accepts 34% of nasal frames as vowels, and nasality moves the dot
- In running speech only 0.6% of vowels last 300 ms or more **[M: 04 → durations.csv]**. Vowel *targets* belong to held
  or stretched practice words; in running speech show only the trail.

**(h) What wrong feedback would teach.**

- A trace that hides a squeezed vowel space (Lobanov) teaches the learner that their centralised vowels are fine.
- A target from the wrong dialect teaches an accent change instead of intelligibility.
- Scoring short connected-speech vowels against held-vowel targets teaches the learner to over-stretch every vowel.

| Example | Router recall (worst speaker) | Delay to screen | Drawn cue | Notes |
|---|---|---|---|---|
| ea in seat /i/ | 0.98 (0.94) | 145 ms | F1 low, F2 high | most reliable vowel |
| a in cat /æ/ | 0.60 (0.52) | 151 ms | F1 high, F2 mid | router often says ɛ (13%); dialect-sensitive |
| i in bike /aɪ/ | 0.96 (0.90) | 151 ms | path ah→ee | path length separates it from "father" at AUC 0.85 |

![Vowel maps by speaker](figures/fig04_vowel_maps_by_speaker.png)

*How to read it:*

- One panel per speaker, axes reversed as in phonetics: front vowels on the left, open vowels at the bottom.
- **Grey dots:** each steady vowel's median.
- **Blue arrows:** the median path of the moving vowels in "bike", "how" and "boy".

*What to notice:* the shapes are similar, but the whole map slides between speakers, and slides further for the two
women (clb, slt).

*Why it matters:* one fixed target set misplaces some people. Normalizing on the learner's own vowels hides their
errors.

---

### Card 2: Fricatives (s in seat, sh in ship, f in fan, z in zip)

**(a) Articulation.**

- Air is forced through a narrow gap, which makes hiss.
- **Visible:** f is lip-to-teeth [L1]. sh often has rounded, pushed-out lips.
- **Invisible:** s vs z and f vs v (voicing) [L2]. s is behind the teeth.

**(b) Cue.**

- s vs sh: where the hiss sits, measured by the centroid (continuous).
- sibilant vs non-sibilant (s vs f): loudness relative to the vowels (continuous).
- voicing (s vs z): periodicity (continuous).

**(c) Engine.**

- **Routing:** fricatives are 92% in the right bucket, with 1.6 false activations per minute **[M]**.
- **Drawing:** the centroid draws continuously, at a median of about 63 ms to the first correct value (the S/SH
  study).
- The split holds.

**(d) Reliability [M: 04].**

| Contrast and cue | Within (worst) | Pooled | LOSO (worst) | Transfer index |
|---|---|---|---|---|
| s vs sh, centroid (replicates the S/SH study) | 0.99 (0.93) | 0.89 | 0.88 (0.51) | 0.56 |
| s vs f, relative level | 0.97 (0.93) | 0.96 | 0.88 (0.83) | 0.23 |
| f vs th, centroid | 0.63 (0.43) | 0.62 | 0.53 (0.47) | n/a (no contrast) |
| z vs s, periodicity | 0.83 (0.68) | 0.77 | 0.78 (0.52) | 0.43 |
| v vs f, periodicity | 0.97 (0.87) | 0.94 | 0.90 (0.79) | 0.10 |

- **Router voicing slips:** the router's main answer is the voicing partner for z→s 7.2%, ð→θ 7.3%, ʒ→ʃ 6.7% and
  v→f 2.3% **[M: 02 → generalist_voicing.csv]**.
- ksp (Indian English) has z→s 27%, v→w/f 24% and ð→d 41% **[M]**. These are dialect features, not errors (see (f)).

**(e) Normalization.**

- **The centroid** shifts with vocal-tract size and microphone (the S/SH study). Options, as ranked there:
  - a contrast-centred display on a fixed scale
  - target-free EQ from /f θ/ plus vocal-tract scaling from vowels
  - verified anchors
- **Relative level** (the sound minus the clip's vowel level) cancels gain and distance by construction. It transfers
  well (index 0.23) **[M]**.
- **Periodicity** is a ratio, so microphone gain cancels too. Noise and hum would raise it, which is untested.

**(f) Correctness.**

- **No penalty for:**
  - s shifted toward sh in "street" and after r (S/SH report, section 5)
  - s before sh assimilating ("this shop")
  - /z/ devoicing at the ends of words and next to voiceless sounds, which is normal [L13]
- Dialect: Indian English speakers may have a weaker z/s voicing contrast and v/w merger **[M on ksp]**.
- A clinician decides the target variety.

**(g) Display.**

- **Keep** the continuous textured line for the airflow noise. It matches the published "turbulent airflow" symbol for
  frication [L37].
- **Adjust:**
  - Move *place* targets onto the line's vertical position, as in the S/SH trace.
  - Move *voicing* to the shared voicing channel (see the cross-category answers) rather than separate targets per
    sound.
  - **Drop the f vs th target:** the acoustic cue is near chance, while the lips and tongue tip show it.
- **Abstain:**
  - below the existing hiss gate
  - when the router has confirmed a different bucket
  - for s/sh when the hiss is above 8 kHz and the audio is 16 kHz (women and children)

**(h) What wrong feedback would teach.**

- A z marked "wrong" for normal end-of-word devoicing teaches over-voicing.
- An f/θ target on a near-chance cue teaches noise.
- A stretched calibration that hides a retracted s teaches that the error is fine (the normalization study's stress test).

| Example | Router recall (worst) | Delay | Drawn cue | Notes |
|---|---|---|---|---|
| s in seat | 0.97 (0.93) | 206 ms | centroid high | best-measured sound in the project |
| sh in ship | 0.94 (0.90) | 212 ms | centroid lower | router → tʃ 5% |
| f in fan | 0.99 (0.97) | 209 ms | quiet, flat hiss | visible on lips; don't draw place against th |
| z in zip | 0.87 (0.63) | 183 ms | s-like centroid + voicing | voicing is the whole contrast with s |

---

### Card 3: Stops (t in seat, p in cap, k in back, b, d, g)

**(a) Articulation.**

- A full closure, a build-up of air pressure, then a release burst.
- **Visible:** p and b (lips) [L1].
- **Invisible:** t vs k, and voicing (p vs b) [L1, L2].

**(b) Cue.** Event-like, not continuous:

- the silent or quiet closure
- the release burst, whose spectrum *shape* signals place [L18]
- voicing, through voice-onset time (VOT, the delay from release to voicing) and voicing during the closure [L16]
- formant transitions into the next vowel [L17]

**(c) Engine.**

- **Routing:** stops are 91% in the right bucket and identity is 93% lenient **[M]**.
- But stop false activations run at 12 per minute, and 72% of them are glottal stops [ʔ], mostly landing on vowels:
  word-initial vowels with a glottal onset **[M: 02 → generalist_false_activation_symbols.csv]**. Without ʔ and ɾ the
  rate is about 3 per minute.
- **Drawing:** no continuous cue. The closure and the burst are drawable *events*, but a simple burst detector is
  unreliable (d).
- The split **doesn't** hold in its continuous form. What draws is the timing: the gap, the burst and the voicing bar
  **[R]**.

**(d) Reliability [M: 04].**

| Contrast and cue | Within (worst) | Pooled | LOSO (worst) | Transfer index |
|---|---|---|---|---|
| voiced vs voiceless, closure periodicity (before vowels) | 0.82 (0.77) | 0.81 | 0.73 (0.71) | 0.25 |
| voiceless vs voiced, post-release time (a crude VOT) | 0.75 (0.65) | 0.74 | 0.69 (0.60) | 0.39 |
| t vs p, burst centroid | 0.92 (0.47) | 0.76 | 0.70 (0.42) | 0.41 |
| t vs k, burst centroid | 0.90 (0.58) | 0.81 | 0.79 (0.44) | 0.50 |
| k vs p, burst centroid | 0.51 (0.33) | 0.42 | 0.50 (0.48) | n/a |

- **Release detection** (≥ 6 dB rise in 20 ms on a noise-dominated frame; a-priori rule)
  **[M: 04 → stop_release.csv]**:
  - before a vowel: k 98%, t 82%, g 69%, p 51%, d 44%, b 18%
  - before a pause: 71% overall
- A burst *rise* without the noise test appears in 87–97% of stops, so many misses are weak, voiced bursts rather
  than truly unreleased stops.

**(e) Normalization.**

- The burst centroid is strongly speaker-dependent: within 0.92 vs pooled 0.76 for t/p, with worst speakers below
  chance. Same options as fricatives.
- **Closure periodicity transfers** (index 0.25), so it needs no per-speaker setup **[M]**.

**(f) Correctness.**

- **The release is not what makes a stop correct.** Unreleased and partly released stops are normal [L19].
- Flapped t/d between vowels ("water") is normal [L20]. The router emits ɾ for 11% of t before vowels **[M:
  04 → t_variants_by_context.csv]**.
- Glottal t ("button", "right ankle") is normal and dialect-dependent [L21].
- What matters for intelligibility is the *voicing contrast* (t vs d VOT) [L27] and place.
- **Who decides:** the clinician sets whether released stops are a practice goal (e.g. clear speech). By default, no
  stop is scored on its release.

**(g) Display.**

- **Replace the star-centred design.**
  - Draw the closure as a short gap marker, with the voicing channel on or off during it and after the release.
  - Show the star only as information ("burst heard"), never as a score.
  - Reserve the star for practice of released stops, if a clinician wants that.
- Place: p and b on the lips need no ribbon. t vs k is the invisible place contrast, but our cheap cue for it doesn't
  survive across speakers (worst LOSO 0.44). **Leave t/k place to the router's label** until a better cue is tested
  [L18].
- **Abstain:** don't mark a missing release. Don't show a stop glyph for router glottal stops that sit on vowel
  onsets.

**(h) What wrong feedback would teach.**

- A score for the star teaches learners to over-aspirate or to add a vowel after final stops ("cap-uh"), which hurts
  naturalness.
- Penalising flaps teaches an unnatural "wa-tter".

| Example | Router recall (worst) | Delay | Drawn | Notes |
|---|---|---|---|---|
| t in seat | 0.92 (0.85) | 165 ms | gap + voicing off | flap ɾ 6%, glottal possible; release 82% before vowels |
| p in cap | 0.98 (0.93) | 194 ms | gap + voicing off | visible on lips; release 51% before vowels |
| k in back | 0.98 (0.95) | 192 ms | gap + voicing off | strongest burst (98%) |
| b, d, g | 0.99, 0.87, 0.97 | 161–191 ms | gap + voicing on | d → n 11% (in "nd" clusters); b bursts rarely detected (18%) |

![Stop release by context](figures/fig05_stop_release_by_context.png)

*How to read it:*

- **Bars:** the share of stops with a detected release burst. The colour is what follows the stop.
- **Small groups** are marked with n.

*What to notice:* detection runs from 98% for k to 18% for b, and depends more on the stop than on its position.

*Why it matters:* a star that appears this unevenly would teach learners that b and d are "wrong".

---

### Card 4: Affricates (ch in chip, j in jam)

**(a) Articulation.**

- A t-like closure released into an sh-like hiss.
- **Visible:** lips often rounded, like sh.
- **Invisible:** voicing (ch vs j), and the difference from sh [L1].

**(b) Cue.**

- **Event plus continuous:** a closure, then a burst, then hiss whose centroid sits near sh's.
- **Rise time** (how fast the hiss rises) is the textbook cue, but it varies with the speech material [L22].

**(c) Engine.**

- **Routing:** the router emits ch and j as single tokens (tʃ 95%, dʒ 90%), so "grouped as one sound" matches how the
  router works **[M]**.
- **Drawing:** the hiss part draws like a fricative.
- The split holds for the hiss part; the closure is an event.

**(d) Reliability [M: 04].**

| Contrast and cue | Within (worst) | Pooled | LOSO (worst) | Transfer index |
|---|---|---|---|---|
| ch vs sh, largest hiss rise | 0.88 (0.83) | 0.87 | 0.80 (0.75) | 0.27 |
| ch vs sh, closure depth | 0.86 (0.79) | 0.84 | 0.79 (0.71) | 0.22 |
| ch vs sh, rise time from frication onset | 0.52 (0.48) | 0.54 | 0.53 (0.49) | n/a |
| j vs ch, periodicity | 0.83 (0.74) | 0.82 | 0.78 (0.65) | 0.48 |

- The closure and the burst carry the contrast and transfer across speakers. Rise time does not (consistent with
  [L22]).

**(e) Normalization.** The closure and the burst are relative measures and transfer (index 0.22–0.27) **[M]**. The
hiss's centroid inherits the fricative options.

**(f) Correctness.**

- **No penalty for** the "tr"/"dr" onsets that sound like ch/j ("tree" as "chree"), a normal pattern **[R]**.
- **Dialect:** some speakers reduce ch to sh **[R]**.

**(g) Display.**

- **Keep:** a stop marker flowing into a short textured line, boxed as one sound. It reuses two glyphs and matches the
  router's single token.
- **Adjust:** voicing comes from the shared channel, so j = the same glyph with voicing on.
- **Abstain** on the closure part when the affricate starts an utterance, because there's no silence to see.

**(h) What wrong feedback would teach.** Scoring rise time would teach noise. Showing ch and sh with the same texture
and no closure would hide the one difference that matters.

| Example | Router recall (worst) | Delay | Drawn |
|---|---|---|---|
| ch in chip | 0.96 (0.90) | 192 ms | gap → burst → hiss, voicing off |
| j in jam | 0.95 (0.84) | 191 ms | the same, voicing on |

These are rare: 1.5% of speaking time and 0.12 per second **[M: 05 → ribbon_load.json]**.

---

### Card 5: Nasals (m in map, n in net, ng in sing)

**(a) Articulation.**

- The mouth is closed somewhere and the soft palate (velum) is lowered, so sound leaves through the nose.
- **Visible:** m (lips closed) [L1].
- **Invisible:** n vs ng, and whether the velum is open during *vowels*.

**(b) Cue.**

- The nasal *murmur*: low F1 and weak energy above 1 kHz. It's continuous and easy to detect.
- **Place** lives in antiformants (a resonance that removes energy) [L23] and in the change from murmur to vowel
  [L24]. Both are hard for a cheap estimator.

**(c) Engine.**

- **Routing:** the router is best at nasals of all: 99% bucket, 98.7% identity, worst speaker 96.5%, 0.42 false
  activations per minute **[M]**.
- **Drawing:** murmur presence draws continuously. Place doesn't.
- The split holds for "nasal or not". For m vs n vs ng the router routes, and nothing draws.

**(d) Reliability [M: 04].**

| Contrast and cue | Within (worst) | Pooled | LOSO (worst) | Transfer index |
|---|---|---|---|---|
| nasal vs vowel, F1 | 0.96 (0.87) | 0.93 | 0.90 (0.79) | 0.18 |
| nasal vs vowel, 1–8 kHz energy share | 0.94 (0.87) | 0.85 | 0.80 (0.57) | 0.63 |
| n vs m, murmur F2 | 0.72 (0.54) | 0.65 | 0.61 (0.52) | 1.5 |
| ng vs n, murmur F2 | 0.35 (0.25), reversed | 0.37 | 0.50 (0.29) | 1.9 |
| n vs m, next vowel's F2 transition | 0.74 (0.66) | 0.72 | 0.69 (0.64) | 0.20 |

**(e) Normalization.**

- F1 for the murmur transfers well (0.18) **[M]**.
- The high-frequency share does not (0.63), because the microphone tilts it.
- Prefer F1 or a ratio to the speaker's own vowel spectrum. That is target-free as long as the vowels themselves
  aren't nasalized, which for deaf speakers they may be [L31].

**(f) Correctness.**

- **No penalty for:**
  - the n → ŋ or m changes before velar and labial sounds ("in case" → "ing case", "in part" → "im part")
  - nasalized vowels *before* nasal consonants, which are normal in English **[R]**
- **The deaf-speech error** is nasality where none should be, and too little in nasal words [L31]. That is a
  vowel-and-timing problem.

**(g) Display.**

- **Keep:** the smooth band for the murmur.
- **Re-cut what it means:** show "air through the nose" as an *on/off* channel that can also appear during vowels.
  Then hypernasal vowels become visible, which is the documented error [L31].
- **Don't draw place.** The router's label plus the lips cover m vs n; n vs ng is the only invisible pair.
- **Abstain** from nasal-on-vowel claims until tested. The cheap cues here were measured on nasal *consonants* vs
  vowels, not on nasalized vowels.

**(h) What wrong feedback would teach.**

- A vowel tracker that follows a nasal murmur shows the learner's vowel moving when it hasn't. vowel-mapper documents
  this ("now" warning).
- A place meter on a near-chance cue teaches noise.

| Example | Router recall (worst) | Delay | Drawn |
|---|---|---|---|
| m in map | 0.99 (0.97) | 184 ms | nasal band; lips show place |
| n in net | 0.99 (0.97) | 165 ms | nasal band |
| ng in sing | 0.98 (0.94) | 182 ms | nasal band; router label for place |

---

### Card 6: Approximants (w in wet, y in yes, r in red, l in led)

**(a) Articulation.** A narrowing, but not enough to make hiss.

- **w:** lips rounded, visible [L1].
- **y:** tongue high and front, invisible.
- **r:** tongue bunched or curled up, with lip rounding often visible. Its tongue shapes vary between speakers [L26].
- **l:** tongue tip up with air around the sides, partly visible.

**(b) Cue.** Continuous formants, and a different one for each sound [L25]:

- r: very low F3
- w: low F1 and F2
- y: high F2
- l: a mid F2 with a higher F3

**(c) Engine.**

- **Routing:** 86% in the right bucket, and 8% are called vowels, mostly r → ɝ/ɚ **[M]**. Identity: l 98.5%, w 95%,
  y 90%, r 87%.
- **Drawing:** F2/F3 draw continuously and join the neighbouring vowel's trail.
- The split holds.

**(d) Reliability [M: 04].**

| Contrast and cue | Within (worst) | Pooled | LOSO (worst) | Transfer index |
|---|---|---|---|---|
| l vs r, F3 | 0.86 (0.64) | 0.86 | 0.84 (0.68) | 0.22 |
| w vs r, F3 | 0.82 (0.53) | 0.81 | 0.80 (0.60) | 0.29 |
| y vs w, F2 | 0.85 (0.68) | 0.85 | 0.87 (0.78) | 0.14 |
| l vs w, F2 | 0.54 (0.42) | 0.53 | 0.55 (0.53) | n/a |

The worst speaker for l vs r is ksp (0.64), whose /r/ is a different sound (non-rhotic or tapped) **[M]**.

**(e) Normalization.**

- F3 scales with tract length. A ratio to the speaker's vowel F3 is target-free if the vowels are typical.
- Measured transfer is already reasonable (0.14–0.29) **[M]**.
- r has the strongest published precedent for acoustic biofeedback: an LPC display with an F3 target [L39, L40].

**(f) Correctness.**

- Non-rhotic dialects drop r before consonants and pauses. That is dialect, not error.
- **Who decides:** the clinician sets rhoticity as a goal.

**(g) Display.**

- **Keep** "labeled segment plus a cue where it helps", but make the cue specific:
  - r: show the F3 drop
  - w vs y: show F2 position
  - l: label only
- Draw them as part of the vowel trail rather than as boxes, since they're vowel-like and glide into the vowels.
- **Abstain** on F3 when the tracker loses it, which is common in low-energy approximants **[R]**.

**(h) What wrong feedback would teach.** A single "approximant meter" would teach the wrong cue for three of the four
sounds.

| Example | Router recall (worst) | Delay | Drawn cue |
|---|---|---|---|
| w in wet | 0.95 (0.83) | 192 ms | F2 low; lips visible |
| y in yes | 0.90 (0.79) | 178 ms | F2 high |
| r in red | 0.87 (0.83) | 161 ms | F3 low (biofeedback precedent) |
| l in led | 0.99 (0.97) | 178 ms | label only |

---

### Cross-category answers

![Router bucket confusion](figures/fig03_router_bucket_confusion.png)

*How to read it:*

- Each row sums to 100%. The diagonal is the share of sounds whose main emitted phone falls in the labeled bucket.
- The labels are dictionary labels, so some off-diagonal cells are real pronunciation, not router errors.

*What to notice:* 86–97% of sounds land in their own bucket. The biggest leaks are approximants → vowels (8%) and
vowels → stops (5%; a third of those are glottal onsets [ʔ], the rest are b, d, flaps, t and p, probably short vowels absorbed by a neighbouring stop [R]).

*Why it matters:* the router is good enough to *confirm* the bucket afterwards. It can't decide it in time.

**1. Ribbon grammar: how glyphs compose in continuous speech.**

- **Rate** **[M: 05]**: 11.5 sounds/s, with a bucket change 10.2 times/s in read speech. No one can read ten glyph
  changes a second while speaking **[R]**.
- **Proposed grammar [R]:**
  - **Live lane:** one continuous trace for the practised target's cue (e.g. the s/sh line), plus at most one on/off
    channel (voicing *or* nasality, whichever the exercise targets). Everything else is low-contrast context.
  - **Replay ribbon:** the full glyph sequence after the utterance, with confirmed glyphs solid and router
    disagreements marked. This is where the six glyph families live.
- **Transitions:** continuous cues (formants) join across vowel–approximant–vowel stretches as one trail. Glyph
  boundaries come from the acoustics (gaps, onset of hiss, onset of voicing), not from the router. CTC spikes give no
  durations (S/SH report, section 2).
- **Silence:** a short silence *inside* a word belongs to a stop or affricate (closure); a pause between words is
  blank. Telling them apart by duration and context is untested **[R]**.
- **Unknown:** a hatched span with no target and no score.
  - Use it when the audio is too quiet or clipped, the cue's tracker rejects the frame, or the router later disagrees
    with the drawn bucket.
  - SpeechViewer failed exactly on quiet, hypernasal and high-pitched speech [L36].
- fig06 is a static sketch of the proposed glyphs on a real ARCTIC sentence.

![SKETCH of the ribbon](figures/fig06_SKETCH_ribbon_on_real_timings.png)

*How to read it:*

- **Top:** the proposed glyphs at the real label times of "We must achieve…".
- **Bottom:** for each sound, a grey bar (the sound) and a blue arrow from its start to when the router's phone reaches
  the screen.

*What to notice:* every arrow ends after its sound, and several end after the *next* sound has finished.

*Why it matters:* this is a sketch, not a design. It shows why per-sound marks belong in a replay.

**2. The ~190 ms routing lag against the fast trace.**

- **Measured [M: 02]:** median display delay 142 ms (vowels) to 195 ms (fricatives); 90th percentile 231–287 ms.
  Answers arrive after the sound in 82–99% of cases.
  - For S/SH this phone-based delay is 206–212 ms, vs 188 ms in the S/SH study's frame-based measure. The definitions differ:
    first decoded phone vs first frame with P ≥ 0.5.
- **Reading [R]:**
  - Draw provisionally from the acoustic cue at about 40–65 ms.
  - Choose the cue from the *prompt* in practice mode.
  - Use the router to confirm or restyle after the fact.
- Whether a restyle that arrives about 100 ms after a sound ends confuses deaf learners is unknown. That is a
  participant question (NEXT_EXPERIMENTS #9).

**3. How many visual channels while talking.**

- Unknown for this task.
- The literature bounds it [L45–L47]:
  - about 4 objects in visual working memory
  - up to about 5 tracked moving objects
  - less interference when tasks use different resources (seeing a spatial display vs speaking)
  - none of it while speaking
- Motor-learning work warns that continuous, frequent feedback helps during practice but can hurt retention [L42,
  L43], and that adapting difficulty helps generalization [L41]. **Correction:** a 2022 meta-analysis of 61 papers did not
  support the claim about frequent feedback ([details](../calibration/APPENDIX.md#4-where-the-literature-changes-earlier-project-conclusions)).
- **Working answer [R]:** one continuous channel plus one on/off channel live, faded over practice. Everything else in
  the replay. The experiment that would settle it is NEXT_EXPERIMENTS #9.

**4. Where the unplaced sounds belong.**

| Sound | Measured | Recommendation |
|---|---|---|
| /h/ | Router 0.86 (ɦ 12%); h vs vowel on hiss share: within 0.75, worst 0.64 **[M]** | A "breath" mark fused to the next vowel. It is a voiceless vowel onset, not a fricative target. |
| /θ ð/ | Router θ 0.86, ð 0.82; ksp θ → t 72% (55 of 76), ð → d 41% (dental stops, dialect) **[M]**; f vs θ cue near chance | Stay in fricatives for routing; no drawn place target (visible on the face). ð is short (median 56 ms) and often stop-like. |
| /v/ | Router 0.92; v vs f periodicity 0.97 within **[M]** | Fricative glyph plus voicing channel. |
| /ʒ/ | Router 0.83, n = 120 **[M]** | Fricative glyph plus voicing; too rare to target. |
| Flaps [ɾ] | 11% of t before vowels **[M]**; ordinary [L20] | A no-penalty variant of t/d: a short voiced tap, no star. |
| Glottal stops [ʔ] | 740 router ʔ emissions, mostly on vowel onsets; 72% of stop false activations **[M]** | Not a stop glyph. A no-penalty variant of t where the clinician allows [L21]; otherwise silent. |
| Syllabic consonants (button, bottle) | Router emits n̩ / l̩ on 167 / 152 "ax" labels **[M]** | The consonant's glyph carries the syllable; no separate vowel expected. |

**5. Should voicing be its own shared dimension?** **Yes.**

- **Measured [M: 04]:** median periodicity separates voiced from voiceless within speakers at 0.86 (fricatives), 0.83
  (stops) and 0.83 (affricates). Pooled: 0.82. Transfer index 0.22–0.48.
- **Literature:** voicing is invisible on the face [L2], is a persistent deaf error [L29], and its contrast predicts
  intelligibility [L27]. A shared voicing symbol has been used with HoH children [L37].
- **Caveats:**
  - English voicing also lives in VOT and in the *preceding vowel's length* [L14, L15], which a periodicity meter
    misses.
  - Normal devoicing must not be penalised [L13].

**6. Ranking: expected learner benefit against build risk [R, using M and L].**

| Rank | Category | Benefit (why) | Build risk (why) |
|---|---|---|---|
| 1 | **Fricatives incl. s/sh** | High: CI sibilant-contrast literature; invisible place | Low: pipeline exists, within AUC 0.99 |
| 2 | **Voicing channel (new)** | High: t/d VOT predicts intelligibility [L27]; invisible | Low–medium: one cue, transfers (0.24); misses vowel-length cue |
| 3 | **Vowels** | High: F2 front–back predicts intelligibility [L27]; squeezed vowel spaces | Medium: tracker exists; normalization unresolved; connected-speech vowels short |
| 4 | **Nasal on/off (re-cut)** | Medium–high: hypernasality is a documented deaf error [L31] | Medium–high: nasal-in-vowel cue untested here |
| 5 | **Approximants (r first)** | Medium: r has a biofeedback precedent [L39] | Medium: per-sound cues; dialect |
| 6 | **Affricates** | Low–medium: rare (1.5% of speaking time) | Low: reuses glyphs; cues transfer |
| 7 | **Stops (as release stars)** | Low as designed; release isn't the error | High: detector misses b/d; would penalise normal variants |

### The table, revised (a proposal to test, not a spec)

| # | Category | Examples | What to show | Changed because |
|---|---|---|---|---|
| 1 | Vowels | seat, cat, bike | A short trail for every vowel; a dot and target only for held practice vowels | Steady vowels move too; connected vowels are short |
| 2 | Fricatives | s, sh, f, z, v, th | Textured line; vertical position = place (s/sh only); voicing from channel V | f/th place is visible, not audible |
| 3 | Stops | t, p, k, b, d, g | Closure gap + channel V; star = information, never a score; flaps and glottal stops = no-penalty variants | Releases are variable and normal |
| 4 | Affricates | ch, j | Gap → burst → texture, boxed; voicing from channel V | (kept) |
| 5 | Nasal airflow | m, n, ng, *and nasalized vowels* | An on/off "through the nose" band, on consonants *and* vowels; place from router label + lips | Velum control is the deaf error |
| 6 | Approximants | w, y, r, l | Part of the vowel trail; r = F3 cue, w/y = F2 cue, l = label | Four sounds, three cues |
| V | **Voicing (new, shared)** | all obstruents | One on/off "buzz" channel | Cuts across 2, 3 and 4; invisible on lips |
| B | **Breath (new)** | h | A breath mark fused to the next vowel | Not a fricative target |

---

## Level 3: methods, numbers, caveats

**Data and selection bias [M: 01 → inventory_by_phone.csv, inventory_by_bucket.csv].**

- 2,997 clips (all clips the generalist decoded, including the 140 enrolment clips; nothing here is calibrated on
  them).
- 101,222 speech segments:
  - vowels 39,367
  - fricatives 19,833
  - stops 18,445
  - approximants 11,710
  - nasals 10,802
  - affricates 1,065
- Every bucket has 147–5,676 segments per speaker.
- The clip selection over-represents sh 2.49× relative to the full corpus and under-represents oy 0.66×. Every other
  phone is within 0.84–1.15×.

**Router metrics [M: 02].**

- **Matching:** a generalist emission matches a labeled segment if it overlaps it ±40 ms (`fricatives/evaluate.py`'s
  tolerance).
- **Strict identity** accepts notation variants only. **Lenient** also accepts flapped and glottal t/d, reduced
  vowels and cot–caught (`common.py`).
- **Display delay** = the frame centre of the first lenient-correct emission + that frame's measured live delay from
  `generalist_frames.parquet` (window wait + inference on the M4 GPU), minus the labeled start. Like the S/SH report, it
  excludes capture, network and paint.
- **False activations** = emissions of bucket B overlapping no B segment, per minute of non-B audio.

**Cue measurements [M: 03 → segment_cues.parquet].**

- 25 ms trailing Hann windows every 10 ms, as in `fricatives/acoustic.py`. Per-segment medians.
- **Periodicity:** peak normalized autocorrelation at 80–400 Hz lags.
- **Relative level:** relative to the clip's median vowel level.
- **Formants:** LPC (order 12) at 20/50/80% of each vowel or approximant. Ceiling 5 kHz for men and 5.5 kHz for women
  (sex is target-free information). It's a crude estimator: it doesn't model nasal antiformants, and it can skip a weak
  F1.
- **Bursts:** ≥ 6 dB rise in 1–8 kHz level over 20 ms on a frame whose 1–8 kHz share is ≥ 0.3. Reported at 3, 6 and
  9 dB; never tuned.

**Separability [M: 04].**

- **Fixed in advance:** each contrast and its cue were chosen from the literature before measuring, not by searching
  this data.
- **Within-speaker AUC** is threshold-free.
- **LOSO balanced accuracy** places the line on the other 6 speakers only, so nothing is tuned on the held-out
  speaker.
- **"Own" balanced accuracy** uses evaluation labels and is a ceiling only.
- **Transfer index** = SD across speakers of the per-speaker midpoint ÷ median per-speaker gap. It's shown as "n/a"
  where there's no contrast.

**Vowel normalization [M: 04].**

- Nearest-centroid on (log F1, log F2) at the midpoint of 9 steady vowels ≥ 50 ms (16,582 tokens).
- **Within-speaker:** odd/even clips.
- **Across speakers:** LOSO with class means from the other 6.
- **Sex-group shift:** the mean offset of same-sex training speakers.
- The stress test is **synthetic**: it moves real tokens and asks how much of the move survives each transform. It
  says nothing about real learners, and its 0%/100% results follow mathematically from each transform; the numbers
  confirm the code.

**Uncertainty.**

- There are 7 speakers, and the unit of evidence is the speaker. I report medians and worst speakers rather than
  bootstrap intervals.
- With n = 7, differences under about 0.05 AUC between contrasts are not meaningful **[R]**, following the S/SH study's
  bootstrap widths of about ±0.05.

**Caveats that apply to everything.**

- Typical adults reading aloud. Dictionary labels aligned automatically; ARCTIC's boundaries can be a frame or two off.
- Three non-US dialects (awb, ksp, jmk) are scored against General American labels.
- No children, no deaf speakers, no spontaneous speech, no held or deliberately wrong sounds.
- 16 kHz audio (nothing above 8 kHz).

**Two delay definitions.** The S/SH study's 188 ms (first frame with P(s)+P(ʃ) ≥ 0.5) and this report's phone-based delay
for s/sh (206–212 ms) time different events. Quote the definition with the number.

**Correction.** The delays in this report are a **best case**: each settled phone is timed by the *first* decode that
contained it, even if the recognizer changed its answer in between. The stop study found this later. See
[EVIDENCE.md](../../EVIDENCE.md#delay-definitions).

---

## What is established and what is not

| Claim | Status |
|---|---|
| The router's answer arrives after 82–99% of sounds have ended (typical read speech) | **Established** on ARCTIC [M] |
| The router puts 86–97% of sounds in the right bucket; nasals best, approximants and vowels worst | **Established** on ARCTIC [M] |
| Router vowel identity is weak against dictionary labels (69% strict) | Established, but partly a dialect/label artefact |
| One periodicity cue separates voicing about equally across fricatives, stops and affricates, and transfers across speakers | **Established** for typical adults [M]; untested for deaf speakers |
| s/sh, s/f, v/f, nasal/vowel, ch/sh, y/w, l/r are separable from cheap cues within a speaker | **Established** for typical adults [M] |
| f/th, k/p, l/w and nasal place are *not* separable from the cheap cues tried | Established for these cues; better cues may exist [L18, L24] |
| Lobanov hides vowel-space compression; log-mean hides whole-space shifts | **Established** (mathematical; confirmed numerically) |
| Lip-visible places are what deaf lip-readers already get; voicing and nasality are invisible | Supported by the literature [L1–L5] |
| A shared voicing channel and a nasal-airflow channel help deaf learners | **Not established**: plausible [L27, L31, L37], untested |
| One live channel plus one on/off channel is the right load while talking | **Not established**: reasoning from lab studies [L45–L47] |
| Provisional-then-confirm display helps rather than confuses | **Not established**: participant question |
| Any of this holds for deaf speakers, children or spontaneous speech | **Not established** |
| Which normalization to use per category | **Open: the project owner's decision** (options in each card's (e)) |
