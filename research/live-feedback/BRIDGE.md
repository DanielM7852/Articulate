# How this fits with the trajectory research

For anyone combining this folder with [the trajectory work](../README.md). Findings are cited on both sides. **Idea** marks our
inference, which nobody has tested.

**In one sentence:** the trajectory work learns a compact path that compares whole attempts and grades them; this work
measures what can honestly be shown while someone is still speaking. They cover different moments, so they fit together
better than they compete.

## Same goal, different evidence

| | Trajectory | Live feedback |
|---|---|---|
| Question | Can a learned path compare attempts across voices, and grade sounds? | What can be shown during or just after a sound? |
| Representation | WavLM Large layer 9 (1,024 values), compressed to 4–16 | Named measurements (hiss height, buzz) plus the KoelLabs recognizer |
| Audio context | Mostly the whole clip, including the future | Past audio only for measurements; live replay for the recognizer |
| People | UCLA syllables, spoken digits, and SpeechOcean762 (adult Mandarin speakers learning English) | Seven typical ARCTIC readers |
| Truth | Word or syllable identity; experts' 0–2 grades | Dictionary labels |
| Score | Matching accuracy, grade RMSE, recall at a false-alarm rate | F1, coverage, false marks per minute, delay |

**Do not compare numbers across the two columns.** Their 89.64% (digit matching) and our 0.960 (S vs SH) answer
different questions on different people. Two gaps are worth knowing:

- They have **graded learner speech**. We have none.
- We have **live timing against labeled sounds**, and tests of whether a display would hide an error. They have neither yet.

## Where the two sides agree

Each side got here separately, which makes these the safest shared ground.

| Shared conclusion | Trajectory | Here |
|---|---|---|
| Don't mark a learner wrong for leaving a band | Only 31.1% of slow frames of the *same prompt* fell inside a three-take band ([Adaptive](../Articulate_Progress/Adaptive.md)) | Confident position verdicts on one unusual voice were 63–65% wrong (A5) |
| Keep the display separate from the judgment | Same report: "Keep the scoring and display branches separate" | The recognizer names; the measurement draws (S5, S6) |
| Knowing the expected sound can mislead a model | Forced alignment places a sound even if it was left out ([walkthrough](../Articulate_Progress/Articulate-Progress.md)) | Voicing answers follow the expected letter (K7) |
| Stops are events, not positions | Checkpoints in the [roadmap](../Articulate_Roadmap.md) | Categories study, and C7 |
| Extra specialists must earn their place | Six family projections did not clearly beat one shared one ([Transfer](../Articulate_Progress/Transfer.md)) | No gain for S/SH (S3) |
| A stop with no burst can be correct | Roadmap allows unreleased final stops | C7 |

## Where they pull against each other

1. **"Height" would mean two things.** Theirs is a learned value with no fixed phonetic meaning. Ours is where the hiss sits. One
   screen cannot use both without teaching the wrong lesson. *Idea:* pick one per exercise, and never switch within it.
2. **Comparing across voices may hide errors.** Their ranking objective rewards paths that match across speakers. That is
   right for matching words. In our tests, methods that removed speaker differences using the learner's own target sounds also removed the
   learner's error (N2, N5). Whether their projection does this is **untested**; joint experiment 2 checks it.
3. **Live stop checkpoints look hard.** Our small network found one stop in five in running speech (K2). Theirs would use much
   richer features, so our result does not rule it out. It does say to report false marks a minute on whole recordings, not
   accuracy on stops already cut out.
4. **The KoelLabs recognizer is not a clean outside judge on their data.** Its model card lists **SpeechOcean and
   L2-ARCTIC** among its training sets. The [walkthrough](../Articulate_Progress/Articulate-Progress.md) suggests an established phone
   recognizer (experiment 15) and L2-ARCTIC for checking omissions (experiment 14). Testing KoelLabs on
   either would be testing on training data. ARCTIC's speakers are not listed, but L2-ARCTIC reuses its sentences.
5. **Delays start at different points.** Theirs start at a frame's centre; ours start at the beginning of the sound. See
   [the delay table](EVIDENCE.md#delay-definitions).

## A way to combine them

*Idea.* Neither side has built this. Each layer has one job, and each can be dropped without breaking the rest.

| When | Shown | From | Rule |
|---|---|---|---|
| While speaking | One measured trace for the practised sound, unnamed | Live feedback: hiss height, about 0.1 ms of compute per chunk | No verdict |
| Just after the sound | Its name, or "not sure" | KoelLabs recognizer | Provisional. Withdraw it if it changes |
| After the attempt | The path against a reference, by time and by progress | Trajectory: path, alignment, adaptive filter | The band describes; it does not grade |
| After several attempts | "Different", "alike" or "swapped" for a pair such as S/SH | Live feedback: counting rule (A1) | No position verdict without a listener |
| When a grade is wanted | A flag at a chosen false-alarm rate | Trajectory: [ridge grader](../Articulate_Progress/Parallel-pilots.md) | It caught 70.8% of zero-rated sounds; only 218 of its 1,167 flags were zeros. Show it as "worth another look" |

The prompt decides which sound the live trace is for. That removes the wait for a recognizer (C2).

## Smallest joint experiments

None has been started. Fix the pass mark before looking at results.

| # | Question | Do this | Would change |
|---|---|---|---|
| 1 | Does their filter steady our trace without slowing it? | Run the causal version of the [adaptive filter](../Articulate_Progress/Adaptive.md) (*Past50*) on the cached hiss trace. Compare wobble (0.13 now, 0.07 with plain smoothing) and time to first correct value (63 ms) | Which smoothing both displays use. Hours; no recordings |
| 2 | Does the compact path keep a learner's error visible? | Shift the S in ARCTIC recordings toward SH in steps (design in [Part A](studies/speaker_normalization/NEXT_EXPERIMENT.md)), encode with their projection, and check that the path moves in step | Whether the path may be shown as feedback. Our earlier shift altered measurements, not audio, so the audio step is new |
| 3 | Does either system report what was said, or what was expected? | Swap bursts between k and t in recordings from one speaker, with k-for-k splices as controls. Run both the recognizer and their aligned grader | The verdict on using either to correct a learner. Needs the project owner's go-ahead for the recognizer run |
| 4 | How late is each, on one ruler? | Same clips and machine. Time both from the labeled start of the sound to the pixel | Which layer goes where in the table above |
| 5 | Can people read it, and does the delay matter? | Replay recorded clips to viewers with the label delayed by different amounts. No learner speech needed | Whether either live display is worth more work |

Experiment 1 is the cheapest. Experiments 2 and 3 matter most, because they test whether either approach can show a mistake.

## Tested by neither side

- Deaf or hard-of-hearing speakers, or children
- Whether viewers can read either display while talking
- Whether anyone's speech improves
- Repeated attempts at the same word by one learner, over days
- Delay from microphone to screen for a combined system
- Omissions and substitutions with hand-checked labels
