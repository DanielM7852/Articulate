# Second look at the k / p / t verdicts

[REPORT.md](REPORT.md) gives the study's own verdicts. This page asks which of them hold, using the same result tables. No
new model was trained and no audio was decoded. **Measured** means the number is in `results/`. **Inferred** means it is an
argument from those numbers.

## What changes

1. "Place: use the recognizer" should read **"use the recognizer, provisionally"**.
2. The live classifier fails mainly at **finding** stops. Its thresholds also transfer badly, but that is a second problem.
3. **A two-step live mark has a low ceiling** with the current naming model, so the swapped-burst test (experiment 7) matters
   more than the two-step test (experiment 2).

## The eight questions

**1. Is "place: recognizer" justified before a mispronunciation test?** Only provisionally.
Measured: it marks 94.2% of stops and agrees with the dictionary on 99.6% of those. These were typical readers, who mostly
say what the dictionary says. Nobody has checked what it reports when someone says *t* for *k*. For voicing, its answer
follows the expected letter: it calls 97% of b/d/g voiced even when the closure shows no buzz. That is a warning sign for
place, not proof.

**2. Is the comparison fair, and what fails: finding, naming, or the threshold?**
It is a fair comparison of two systems a team could use now. It does not show that small models cannot do this. The
recognizer is a large pretrained model with up to 2 s of context; the classifier has 120 ms and was trained on at most six speakers.

- *Finding* (measured): on the very speakers used to set the threshold, the first network marked only 8 to 28% of
  stops (median 16%) within the budget. The low coverage was there before any transfer to a new speaker.
- *Threshold transfer* (measured): a budget of 3 false marks a minute became 0.8 to 13.5 on test speakers.
- *Naming* (measured): given the release, a forced choice has a median balanced accuracy of 0.785, and 0.625 for the worst speaker.

**3. Would two steps, burst first and then name, change the answer?** Probably not with this naming model.
The prompted test already hands the system the start of a real k, p or t. That is easier than any two-step detector's job, so
it works as a rough ceiling. Measured, with 30 ms of sound after the burst:

| Prompted, per 100 real stops | Right | Wrong | No answer |
|---|---|---|---|
| Must answer | 56 | 21 | 23 (no burst found) |
| May abstain | 25 | 3 | 72 |
| *Live classifier, stronger training, no prompt* | *22* | *5* | *73* |

Waiting 80 ms instead of 30 barely helps (58 and 28 right). A two-step design would need a better burst detector **and** a
better naming model. The burst detector's false rate in running speech (experiment 1) is still worth measuring, because
showing "a burst happened" needs no name.

If the two-step test is run, fix the bar first. A reasonable one: at most 3 false marks a minute for **every** speaker,
accuracy at least 95%, and at least half of all stops marked for the worst speaker. The numbers are a proposal, not a finding.

**4. 42% of p has no detected burst. Detector or speech?** Unknown.
Unreleased and weak p bursts are normal in English, and the detector is a simple 6 dB rule, so both are likely. Every
release-based k-vs-p figure covers only p with a burst the rule could hear: 58% of p against 92% of k. The missing p are
probably harder, which would flatter the figures, but that is inferred. Marking a few hundred bursts by hand would settle it.

**5. Can thresholds transfer better without calibrating on a learner's own errors?** Options, for the project owner to choose:

| Option | Gain | Risk |
|---|---|---|
| More training speakers | Attacks the cause | Needs data |
| Set each person's threshold from their *non-stop* speech, to a fixed false rate | Never uses their k/p/t | Cannot raise coverage; untested |
| Abstain more | Fewer wrong marks | Already leaves most stops blank |
| Calibrate on examples a listener approved | Most specific | Needs a listener |

**6. Is 90 to 110 ms sooner worth anything?** Unknown.
No study was found on this use. The classifier's correct mark lands before the stop ends in 45 to 69% of cases; the
recognizer's almost never does. The cheapest test needs no model: show viewers recorded clips with the correct label delayed
by 100, 200 and 500 ms, and see whether anything they can do or report changes.

**7. Is an unlabeled live voicing trace honest?** Honest, yes: it draws a measured property of the signal. Useful,
unknown. A trace that goes quiet during a normal English *b* may still be read as a mistake. Test that reading first.

**8. Is experiment 7, the swapped burst, the right next step?** Yes, for the verdict that matters most.
It is the only listed test on existing audio that can overturn "place: recognizer". It means running the recognizer again,
which needs the project owner's go-ahead. Experiments 1 and 6 can go ahead without it. If spliced audio sounds unnatural, a
negative result proves little; include control splices of *k* for *k*.

## Which verdicts hold

| Verdict | After review |
|---|---|
| Trained model beats one number for k/p/t place | Holds: 0.785 against 0.564 |
| No live place mark | Holds for these models |
| Prompted hint only after a user test | Holds. The accuracy target of 95% was missed at 88 to 91% |
| No closure-gap mark | Holds for the methods tried |
| Place from the recognizer | **Weaker than stated:** provisional until a mispronunciation test |
| Voicing from the recognizer, as a late label | **Weaker than stated:** it is a label of the expected sound. Do not present it as what the learner's voice did |
| Never score a missing burst | Holds, on phonetics as well as on these data |
