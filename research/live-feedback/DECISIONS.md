# How we got here

The order of reasoning, what was dropped and what is still open. Claim IDs point to [EVIDENCE.md](EVIDENCE.md).

The question throughout: **what can a live picture honestly tell a deaf learner about their own speech, and how soon?** We
followed a chain with four links. A strong result at one says nothing about the next.

1. Does the model get it right?
2. What reaches the screen, and when?
3. What can a viewer read from it?
4. What does the learner change?

Links 1 and 2 are measured, for typical speech. **Links 3 and 4 are untested.**

## The path

**1. Vowels first (October).** A live dot showed vowel position. Its tracker also accepted many nasals and glides, and rules
and small models could not remove them well enough to show. Targets scaled to the learner's voice worked in one dataset and
failed in the next. That raised a lasting worry: *a target that follows the learner hides the learner's error.*
[Details](studies/october_vowels/README.md)

**2. Then one contrast: S against SH.** Hiss is easy to measure, and tongue position is hidden from lip-readers. We compared
the app's recognizer, one direct measurement and a trained classifier. We expected the classifier to win. It added nothing
(S3). The recognizer knew *which* sound it was; the measurement showed it *sooner and continuously* (S1, S5).
→ **Decision:** the recognizer names, the measurement draws, and no S/SH classifier. [Report](studies/s_vs_sh/REPORT.md)

**3. The measurement only worked after personal calibration. Is that safe?** No. Calibration works by assuming the person's
S and SH are right, so it hides the error in someone whose are not (N1, N2). Corrections that avoid S and SH helped but
still failed one of seven typical speakers (N4).
→ **Decision:** never calibrate from a learner's unchecked sounds. [Study](studies/speaker_normalization/README.md)

**4. Does "name and draw" extend to other sounds?** Partly. Vowels, fricatives, nasals and approximants (w, y, r, l) have
something continuous to draw; stops and affricates (ch, j) are events. The larger finding was timing: the name usually arrives after
the sound is over (C2).
→ **Decision:** in practice, let the *prompt* choose what to draw. The recognizer confirms afterwards.
[Report](studies/phonetic_buckets/REPORT.md)

**5. Then what should the screen say with no calibration?** We had planned to show contrast size. Checking it against
simulated microphones and normal scatter ruled it out (A3). What survived was simpler: are the learner's S and SH different,
and which is higher (A1)?
→ **Recommendation, not yet accepted:** show both side by side, say "different", "alike" or "swapped", and say "position not
checked" unless a listener has confirmed examples. [Ideas](studies/calibration/IDEAS.md)

**6. Could a small classifier name k, p and t sooner?** Here a trained model clearly beat one measurement (K1). In running
speech it was sooner but found only one stop in five (K2, K4). A second training round, added after seeing the first
result, traded accuracy for coverage.
→ **Decision:** no live k/p/t mark. Use the recognizer's label afterwards, provisionally.
[Report](studies/kp_stops/REPORT.md) · [Second look](studies/kp_stops/REVIEW.md)

**7. Put S/SH on a screen.** A prototype draws the hiss at once and names it later. It is unfinished, and its code is not in this folder.
Early numbers from an incomplete run (99 clips, 239 sounds, the same seven speakers): first pixels at 104 ms, the letter at
225 ms, and the letter came after the sound had ended 97% of the time. The height alone, on one scale for everyone, was right
much less often than the letter (F1 0.78 against 0.98; 0.28 for one speaker). 43% of early marks turned out to be another
sound, such as z or ch. These numbers cannot be checked from this branch and will change.

## Rejected

| Idea | Why |
|---|---|
| Train an S/SH classifier, or a larger one | No gain over one number. The problem was where to put the line for a new person (S3, N1) |
| Use the recognizer's probability as a "how S-like" meter | It answers in flashes, on 18% of frames. A 50/50 score means it is torn, not that the sound is halfway |
| Rescale to, or cluster, the learner's own hiss | Hides errors (N5) |
| Score the size of the S–SH contrast | Changes with the microphone (A3) |
| Mark position "wrong" from a population range | Misleads people with unusual voices (A5) |
| Score the burst of a stop | Missing bursts are normal English (C7) |
| Show "mouth closed now" | K8 |
| Tell a learner "your voice was on" from the recognizer | It follows the expected letter (K7) |
| Let the recognizer approve a learner's examples | Turns an unproven judge into the reference |
| Live marks for every sound | About ten changes a second (C3) |

## Mistakes we corrected

- **Delays were flattering.** The category study credited a settled answer to the first decode that covered it. The stop
  study noticed, relabeled those figures "best case" and estimated the settled time.
- **"Ten-second calibration" was really 60–90 seconds** of reading.
- **Contrast size** was the recommended safe display until the calibration study tested it.
- **The feedback-frequency claim** came from older reviews, and a newer meta-analysis did not support it.
- **A possible leak in the stop study** (tuning scores from models that had partly seen the test speaker) was caught, and
  the affected step was retrained.

## Choices made after seeing results

These count as exploratory: every normalization method in N4 and N5; the stronger k/p/t training; the widened search for the
closure rule; calibration checks G to J; and the k/p/t operating curves (figure 4), which use test speakers.

## Open decisions for the project owner

Coding agents should lay out options here, not choose.

1. **S and SH are different but oddly placed, and nobody who can hear them is there.** Say nothing, "not checked", or
   "wrong"? We recommend "not checked".
2. **Will learners have a therapist or teacher** who can confirm examples? It decides whether personal targets are possible.
3. **May clips be stored,** so that a listener can review them later?
4. **Should thresholds adapt to each person?** Options are in the [second look](studies/kp_stops/REVIEW.md), question 5.
5. **Run the recognizer on swapped-burst audio?** It is the test most likely to change a verdict.
