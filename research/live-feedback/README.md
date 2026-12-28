# Live feedback research

**What can a live picture honestly show a deaf learner about their own speech, and how soon?**

This folder holds our answers so far: what we tried, what failed, how sure we are and what it means for the app. It sits beside
the [trajectory research](../README.md). [BRIDGE.md](BRIDGE.md) explains how the two fit.

> **Read this first.** Almost every number here comes from the same seven adults with typical speech, reading aloud (CMU ARCTIC). No deaf
> speaker, child or learner was tested. We measured whether a computer agrees with a dictionary, not whether anyone's
> speech improves.

## What we found

IDs link to rows in [EVIDENCE.md](EVIDENCE.md).

1. **No single tool does the whole job.** The app's pretrained recognizer names sounds well but late. A direct measurement, such as
   where a hiss sits in frequency, moves almost at once but cannot tell which sound it is hearing. On S (as in "sip") against SH (as in
   "ship"), the recognizer scored 0.960 out of 1, and its first right answer came after 188 ms. The measurement, once adjusted to
   the speaker, took 63 ms and scored 0.925. *(S1, S2, S5: strong for these speakers)*

2. **The name usually arrives after the sound is over.** Speech sounds last about a tenth of a second. The recognizer's
   answer came too late for 82% of vowels and 96–99% of consonants. *(C2: strong)*

3. **Adjusting a display to the learner can hide the mistake.** If a learner's own S is wrong and we tune the scale to it, the
   wrong S looks right. *(N2: shown by simulation)* Without any adjustment, some typical voices are misjudged. *(S2: strong)*

4. **One comparison needs no setup:** are the learner's S and SH different, and which is higher? *(A1: exploratory)* It cannot
   say that either one is correct, and it fails if the paired words have different vowels: use *sip / ship*, not *sip / shoe*.

5. **Small trained classifiers gave mixed results.** For S and SH, training added nothing. *(S3)* For k, p and t, a small
   network clearly beat one measurement when told where to look. *(K1)* Left to find those sounds in running speech, it
   marked only one in five. *(K2)*

6. **We do not know whether the recognizer hears mistakes.** When it names a k, p or t, it matches the dictionary 99.6% of the time.
   But those speakers rarely make mistakes. Its voiced/voiceless answers follow the expected letter. *(K3, K7)* Test this before using it to
   correct anyone.

## What this means if you are building

| Do | Avoid |
|---|---|
| Let the exercise prompt choose what to draw | Waiting for the recognizer before drawing |
| Draw a measurement straight away, unnamed | Naming a sound before the recognizer has settled |
| Treat the recognizer's label as provisional | Presenting its confidence as a pronunciation score |
| Say "different", "alike", "swapped" or "not checked" | Saying "correct" or "wrong" from position alone |
| Set targets from outside the learner, or from examples a listener approved | Calibrating on the learner's unchecked sounds |
| Accept a stop (p, t, k, b, d, g) with no audible burst | Marking a quiet final *t* as an error |

## What is unfinished

- **No learner has used any of this.** We have not tested whether people can read these displays or learn from them.
- **The mispronunciation test** has not been run: does the recognizer report what was said, or what was
  expected? No other test is as likely to change our advice.
- **An S/SH screen prototype** is being built and measured. It draws hiss at once and names it when the
  recognizer answers. Its code is not here yet.
- **Several choices belong to the project owner,** such as what to say when a sound is distinct but oddly placed. They are
  [listed here](DECISIONS.md#open-decisions-for-the-project-owner).

## Where to go next

**People:** this page, then [DECISIONS.md](DECISIONS.md) for the story, then [BRIDGE.md](BRIDGE.md) if you work on the
trajectory side. Open a study report when you need the detail.

**Coding agents:** [AGENTS.md](AGENTS.md), then [EVIDENCE.md](EVIDENCE.md), then [BRIDGE.md](BRIDGE.md). Open study reports only for the claim at
hand.

| Study | Question |
|---|---|
| [October vowels and nasals](studies/october_vowels/README.md) | What came before, and where it lives |
| [S vs SH](studies/s_vs_sh/REPORT.md) | Recognizer, measurement or trained classifier? |
| [Speaker normalization](studies/speaker_normalization/README.md) | Can we correct for voice and microphone without hiding errors? |
| [Six sound categories](studies/phonetic_buckets/REPORT.md) | Does the same split work for vowels, stops, nasals and the rest? |
| [Calibration](studies/calibration/IDEAS.md) | What should the screen say with no setup? |
| [k, p and t](studies/kp_stops/REPORT.md) and a [second look](studies/kp_stops/REVIEW.md) | Can a small classifier beat the recognizer to the answer? |

Also here: [GLOSSARY.md](GLOSSARY.md), [CONCEPTS.md](CONCEPTS.md) (speech science for newcomers) and
[REPRODUCE.md](REPRODUCE.md). Audio, model weights and per-sound tables are not in the repository.
