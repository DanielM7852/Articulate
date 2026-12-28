# How should the tool handle calibration?

*2026-12-22. Ideas and a recommendation. **The project owner has not chosen yet.***

* Detail is in [APPENDIX.md](APPENDIX.md), references are in
[SOURCES.md](SOURCES.md), and numbers from my own checks are in [results/](results/).*

*Revised the same day: I tested a rule for "came out alike". Five pairs aren't always enough, so the tool now asks for five
more when unsure, and it says "different" instead of "clear difference". Details: [APPENDIX.md](APPENDIX.md), section 5.*

**Tags:** **[M]** measured here, on 7 typical adult speakers with one microphone each. **[L]** from a paper I opened.
**[R]** my reasoning. No measurement here comes from a deaf speaker.

## The recommendation

**Start with no calibration. Show the learner their own S and SH side by side, and judge only whether the two differ and
which is higher. Behind them, draw a wide "usual range" sized to the learner's voice. Let only a person who can hear the
sounds narrow that range.**

Three facts lead there:

1. **"Different, and which is higher" needs no calibration.** It compares the learner's tries only with each other. After
   up to ten pairs, a simple counting rule called typical S and SH "different" at least 99% of the time, and wrongly said
   it about 7% of the time at worst when both sounds were the same **[M: J]**.
2. **Position can't be trusted without help.** With no adjustment, the S/SH line gets most speakers roughly right, but
   scores 0.25 out of 1 on speaker awb, who is a typical speaker **[M: C]**. Sizing the voice from vowels helps on
   average and still fails awb (0.37).
3. **The learner's own unchecked tries are the wrong ruler.** If a learner's own S and SH define the marks, they always
   land on the marks, so only a missing difference shows. Simulated shifted and half-sized contrasts all passed, and so
   did swapped sounds unless order is checked separately **[M: F]**.

Clinics work this way too. They start from a typical value for the client's age and sex, then switch to the client's own
best attempt *once a clinician accepts it* **[L1, L2]**. That evidence is mostly from hearing children learning R.

**What it costs:** without a listener, the tool can't tell a learner that a clearly different S and SH are both off. It
has to say "not checked" instead.

### What the tool would say

| What the learner's tries look like | Message | Needs calibration? |
|---|---|---|
| No hiss found | "No hiss heard", with what to try | No |
| Too close to call after 5 pairs | "Not sure yet. Five more?" | No |
| Still too close after 10 pairs | "Can't tell yet" | No |
| S and SH mixed together | "These came out alike" | No |
| SH mostly higher than S | "These look swapped" | No |
| S mostly higher, inside the usual range | "Different, and in the usual range" | Voice size |
| S mostly higher, outside the usual range | "Different. Position not checked: ask someone to listen" | Voice size, then a listener |
| S mostly higher, after a listener has confirmed examples | "Matches / doesn't match your confirmed S" | Listener |

**The rule:** compare every S try with every SH try and count how often S is higher **[M: J]**.

| | Alike | Different | Swapped | Not sure |
|---|---|---|---|---|
| 5 pairs (25 comparisons) | 11–14 | 23 or more | 2 or fewer | the rest |
| 10 pairs (100 comparisons) | 35–65 | 78 or more | 22 or fewer | the rest |

"Different" doesn't mean "different enough". Half-sized contrasts usually earn it too.

"In the usual range" must never be worded as "correct". The range is wide, and a sound shifted by half the S–SH distance
usually still fits inside it **[M: F]**.

### The open decision

**When there is no therapist and the learner's sounds are distinct but in an unusual place, should the tool stay quiet,
say "not checked", or say "wrong"?**

- "Wrong" would mislead people like awb: 63–65% of the tool's confident verdicts on awb were wrong **[M: D]**.
- Staying quiet hides real errors.
- I recommend "not checked". It's honest, but some learners will find it unsatisfying.

I think inventing an error is worse than leaving one marked "not checked". A deaf learner often can't check S or SH by
ear, and people follow wrong feedback most when they can't check it themselves **[L13–L15; hearing adults, timing
tasks]**. An invented error can push a good sound away. A *hidden* error, shown as "fine", is nearly as bad because it
stops practice. That's why the message must not say "fine".

## The default, as a walkthrough

**First two minutes** *(times are my guess)*

1. The app turns off the browser's automatic volume and noise processing, checks that the request was honored, and
   records which microphone is in use. The learner does nothing. *(a few seconds)*
2. The learner says a few everyday words with different vowels. This sizes the voice. If the vowels aren't usable, the
   app falls back to a man / woman / child pick, or to a wider range. *(about 30 s)*
3. The learner sees five pairs of picture prompts, such as *sip / ship*, with S and SH words alternating. Two clouds of
   dots build up. The prompt says which sound was intended, so no recognizer is needed. *(about 60 s)*
4. The app gives one message from the table. If it isn't sure, it asks for five more pairs. Typical speakers needed
   them 8% of the time; people making one sound for both would need them about 64% of the time **[M: J]**. *(about 60 s
   more, which can run past two minutes)*

Two details matter. **Both words in a pair need the same vowel**: with unmatched vowels, a learner making one sound for
both was told "different" 32% of the time on average, and 74% for the worst speaker. **S and SH must alternate**, because drift
between two separate blocks can look like a difference **[M: J]**.

**Later sessions**

- Same screen, same scale. The learner's first session stays as a faint "where I started".
- The app waits for "different" in two sessions before moving a learner on, since one session can be wrong **[R]**.
- The app reports a change only when it beats normal wobble. With five tries each, the gap between S and SH moved by up
  to about half its own size (0.45, median speaker) with nobody learning anything. With twenty tries it was a quarter
  **[M: B]**.
- A new phone or microphone starts a new "where I started". The app never draws progress across devices.

**If there is a therapist**

- They hear several clips in shuffled order, with age and sex hidden, and mark each acceptable or not. One study found
  therapists rated girls' S as more accurate than boys' even when accuracy was matched **[L16]**.
- Once 3–5 clips of each sound are accepted, the wide range shrinks to a band around them. Earlier project work found
  that one clip isn't enough and that results settle at about 3–5.
- They can undo it. The confirmation belongs to that device.

**Fallback:** if voice sizing proves unreliable for deaf vowels, drop the range and keep the two clouds, the order and
the "alike / different / swapped" messages. That version needs no setup at all.

## Which cues need calibration?

Only cues about *where* something sits. Cues that compare a sound with its neighbors mostly carry over between people.
The number is how far each speaker's best dividing line wanders, compared with the size of the contrast. Lower is better.

| Category | Cue | Wander **[M]** | Calibrate? |
|---|---|---|---|
| **Fricatives** | S vs SH: hiss position | 0.56 | **Yes** |
| | S vs F: loudness relative to nearby speech | 0.23 | No |
| **Vowels** | Tongue height and frontness | 0.21–0.56; *a* in cat vs *e* in bed 1.37 | **Yes**, voice size |
| | Movement (bike vs father) | 0.17 | No |
| **Stops** (t, p, k) | Silent gap before release | *not in this table* | No **[R]** |
| | T vs K, T vs P: burst position | 0.50, 0.41 | Yes, if ever shown as a target |
| **Affricates** (ch, j) | Gap, then sudden hiss | 0.22–0.27 | No |
| **Nasals** | Nasal vs vowel | 0.18 | No |
| | M vs N, from the hum | 1.50 | Don't show it; use the slide into the vowel (0.20) |
| **Approximants** | R vs L, R vs W, Y vs W | 0.14–0.29 | Little; check with voice size |
| **Voicing** (shared) | Buzz or no buzz | 0.10–0.53 | No, but check background noise |

Source: `studies/phonetic_buckets/results/contrasts.csv`. **So calibration is mainly a problem for two displays: hiss
position and vowel position.** Most other displays can ship without a calibration step, after a noise check.

## The ideas

### 1. Show the pair, not the position *(the core of the default)*

- **How it works:** S tries and SH tries appear as two clouds on one fixed scale. The counting rule above judges whether
  they are alike, different or swapped.
- **What the learner does:** says prompted pairs. A deaf user can check this by eye: the prompt names the word and the
  clouds show the result.
- **Why it should work:** two sounds from one mouth and one microphone share most of the same distortion **[R]**.
- **Evidence:** eight women with severe-to-profound hearing loss, six of them using hearing devices, had S and SH about
  1,190 Hz apart; hearing women had 3,890 Hz **[L8]**. The gap closed from *both* ends: S too low and SH too high. Two
  deaf 15-year-olds improved with contrast-pair visual training, though on voicing and length, not S and SH **[L4]**.
- **How it fails:**
  - **Five pairs aren't enough on their own.** At five, the rule gave a typical speaker a clear answer only 74% of the
    time (ksp) and spotted identical sounds only 29% of the time (worst case). With five more pairs when unsure, those
    became 99% and 76% **[M: J]**.
  - It calls some real but small differences "alike": up to 19% of half-sized contrasts and 61% of quarter-sized ones.
  - A brighter microphone blurs the two sounds. Typical speech was then called alike 9% of the time on average, and 31%
    for the worst speaker **[M: J]**.
  - It can't see both sounds shifted together. The contrast rule flagged 1 of 7 such cases, and that one was a false
    alarm that also fires on the speaker's normal speech **[M: F]**.
  - **The size of the gap isn't safe to score.** Typical speakers differ twofold, so a rule strict enough to catch a
    half-sized gap also flags typical speaker ksp. A brighter microphone shrank the gap to 0.58 of its size and would
    have flagged 3 of 7 typical speakers **[M: A, I]**.
  - It sees position only. A lisp may need the separate loudness cue **[R]**.
- **Cost:** low. **Test that could kill it:** show 5–8 deaf users mock-ups of alike, swapped and clear pairs. If most
  can't say which is which without help, the display fails.

### 2. A usual range sized to the voice

- **How it works:** resonances in the vowels estimate the length of the speaker's vocal tract, much as a trombone's
  pitch hints at its length. The analogy breaks because S is made in the small space at the front of the mouth, not in
  the whole tube. The tool shifts the typical S and SH ranges by that estimate and draws its uncertainty as width.
- **What the learner does:** says a few ordinary words. They needn't be perfect.
- **Why it should work:** vowels say something about body size and nothing about the learner's S.
- **Evidence:**
  - Across 1,386 speakers and 12 languages, vowel resonances predict S position, but the model's fixed effects explain
    only about 25% of the variation **[L5]**. That's why the range must stay wide.
  - R targets have been set from children's vowels, with an average bias of 183 Hz in typical children **[L6]**.
  - Here it raised the average score from 0.75 to 0.83; a man/woman pick gave 0.80 **[M: C]**. Seven speakers can't
    settle which is better.
  - Two simulated vowel errors moved the line by at most 0.21 of a gap **[M: E]**. This is weaker than it sounds: my
    squeeze keeps the average resonance fixed, so it had to come out small. Real deaf vowels are the open question.
- **How it fails:** a wide range hides. It flagged 5 of 7 cases with both sounds a full gap low, but the only half-gap
  case it flagged was awb, whose normal speech it also flags **[M: F]**.
- **Cost:** medium. **Test that could kill it:** size deaf adults from vowels and compare with their height or a
  man/woman/child pick. If vowels do no better, use the pick.

### 3. A listener confirms examples *(the only thing that narrows the range)*

- **How it works:** the learner records clips, a therapist or teacher accepts some, and those become the target.
- **What the learner does:** records about 10 clips. The listener needs a few minutes.
- **Why it should work:** it adds the missing information, a judgment from someone who can hear the sound.
- **Evidence:** the strongest precedent here. It's how R biofeedback **[L1, L2]**, tongue-contact displays **[L7]** and
  an older deaf-speech trainer **[L3]** set targets. On typical speakers, personal marks from correct examples scored
  0.93, against 0.77 with none (earlier project result).
- **How it fails:** the learner may have no acceptable S yet (14 Mandarin-speaking children with implants produced no
  accurate S and 11% acceptable **[L11]**). Then ideas 1 and 2 carry on alone. One listener
  can be biased. Early "best" tries may become a ceiling, so targets need review.
- **Cost:** medium to high: consent, storing audio (Articulate doesn't keep it now), and a review screen.
- **Test that could kill it:** have three therapists judge the same shuffled clips. If they disagree often, one
  person's approval can't set a target.

### 4. A microphone check *(a safeguard, not a cure)*

- **How it works:** switch off audio processing, record the device and settings, and treat a new device as a new ruler.
  As an extra, the learner's own F and TH could measure the change between two phones.
- **What the learner does:** nothing for the settings. For the extra step, 20 or so F and TH words on each phone.
- **Evidence:** real devices and call software changed the measured S–SH difference, mostly shrinking it and sometimes
  stretching it **[L9; 2 speakers]**. Browsers let an app request raw audio and see whether it got it **[L10]**.
- **How it fails:** the F/TH correction is noisy. **When the microphone had not changed at all, it still moved S by up
  to 0.26 of a gap with 5 tokens and 0.16 with 20** (90th percentile) **[M: G]**. It helped with a big loss of treble
  (error 1.00 down to 0.12) and hardly helped when the microphone cut off high frequencies **[M: A]**. It also needs
  usable F sounds; in one study of Mandarin-speaking children with cochlear implants, only 48% of F's were accurate and another 13% acceptable **[L11]**.
- **Playing a tone from the phone** measures its speaker, microphone and room together, so it can't isolate the
  microphone **[R]**.
- **Cost:** low for settings, high for correction. **Test that could kill the correction:** record one person on three
  phones at once. If it doesn't beat doing nothing on every phone, drop it.

### 5. A moving next step *(add later)*

- **How it works:** the goal stays fixed, and the app sets a small next step just past the learner's recent tries.
- **What the learner does:** nothing extra.
- **Evidence:** clinics adjust difficulty this way: a current R trial steps up at 80% correct and down at 50% **[L2]**.
  Setting the step from recent tries is an established shaping method, with mixed results **[L12]**.
- **How it fails:** it rewards movement in the wrong direction if the goal is wrong, and it chases noise: a "step"
  smaller than the wobble above means nothing. It needs idea 2 or 3 to supply the direction.
- **Cost:** low. **Test that could kill it:** replay typical speakers' sessions. If the app awards steps to people who
  weren't learning, the steps are too small.

### 6. A slow slide from SH to S *(experimental)*

- **How it works:** the learner holds "shhh" and slides the tongue forward. The trace shows their own reachable range
  without either end being called correct.
- **What the learner does:** a 5-second slide, three times. They can see whether the trace moved.
- **Why it might work:** for many speakers S "clicks" into place when the tongue tip touches behind the lower teeth
  **[L17; hearing speakers]**. A jump in the trace might mark that spot.
- **How it fails:** I found no study that calibrates this way. A learner who can't make S may slide between two wrong
  sounds, so use it for exploring and never to set a target.
- **Cost:** low. **Test that could kill it:** ten hearing adults. If most show no repeatable jump, drop it.

## Side by side

| | Accuracy (typical voices) | Hides errors? | Invents errors? | Effort | Works with no therapist | New phone |
|---|---|---|---|---|---|---|
| 1. Pair | "Different" ≥99% with 5–10 pairs | Joint shifts; some small contrasts | Rarely, except on a bright microphone | 1–2 min | Yes | Order holds; blurring possible |
| 2. Sized range | 0.83 average, awb 0.37 | Shifts under about one gap | Yes, for unusual voices | ~30 s | Yes | Moves |
| 3. Listener | 0.93 in earlier work | Only what the listener misses | Least | Minutes, two people | No | Redo or relink |
| 4. Mic check | Not a judge | No | Correction can, if noisy | None / a few min | Yes | Its purpose |
| 5. Next step | Not a judge | Yes, if the goal is wrong | Chases noise | None | Yes | Restart |
| 6. Slide | Unknown | Unknown | Unknown | ~15 s | Yes | Unknown |

**How they combine:** 1 is the display, 2 is the faint background, 3 sharpens it, and 4 decides when to start over.

## What would have to be true to choose differently

- **Therapist first (3 before anything):** nearly every user will have one at sign-up, and can already make some
  acceptable S sounds.
- **Position first (2 in front):** most deaf learners already separate S and SH, but in the wrong place. The one small
  study I found points the other way.
- **Microphone first (4):** users switch devices often, and position matters more than order.
- **Learner's own hiss as the ruler:** learners' errors are small. It scores well on typical speakers (0.90), but it
  hides about half of a simulated error.

## Rejected

| Idea | Why |
|---|---|
| Rescale or cluster the learner's own sounds | Hides the error it should show |
| Let the recognizer approve examples | It would turn an unproven judge into the reference |
| Copy a similar voice as the target | Useful as a demo; one voice's habits aren't the goal. Evidence on matching voices is mixed |
| Targets from crowds of listeners | The right end goal, but needs data and consent the project doesn't have |
| Learn the calibration with a model | Seven speakers is far too few |

## What is established, inferred and unknown

- **Established:** voices differ in S position; devices distort hiss; clinics start from norms and move to approved
  personal targets.
- **Inferred:** that the counting rule works on repeated practice words, that deaf learners will understand the pair display, that "not checked" is better than a guess, and that
  wrong feedback on timing tasks tells us about speech.
- **Unknown:** how any of this performs on deaf speakers, on children (whose S can rise above the 8 kHz our recordings
  capture), with a cold, or across real phones. I found no study of how much setup deaf users will tolerate.
