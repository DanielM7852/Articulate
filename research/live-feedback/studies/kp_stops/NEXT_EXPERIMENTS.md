# Next experiments, smallest first

None of these has been started. [REPORT.md](REPORT.md) holds the current results.

**Tags.** **[existing]** needs only the audio and caches already here. **[labels]** needs a person to mark audio by
hand. **[router run]** needs the pretrained recognizer to decode again. **[recordings]** needs new audio.
**[participants]** needs people to take part.

| # | Experiment | Needs | Size |
|---|---|---|---|
| 1 | False rate of the causal release detector in running speech | [existing] | Small: one script, all 2,997 clips |
| 2 | Two-step live mark: detect the burst, then classify | [existing] | Small: reuses the detector and the 30 ms model |
| 3 | A better release detector | [existing] | Small to medium: one new detector, then rerun the place results |
| 4 | A closure-gap model with longer memory | [existing] | Small to medium: retraining |
| 5 | Per-speaker thresholds from a short setup recording | [existing]; needs the normalization decision first | Medium |
| 6 | Check the release estimates by hand | [labels] | Medium: a few hundred stops across speakers |
| 7 | Does the router report what was said, or what was expected? | [router run]; spliced audio from existing clips | Medium: a few hundred spliced words |
| 8 | What the router showed at each decode | [router run] | Medium: one full decode of the clips, saving every decode |
| 9 | Deliberate wrong productions by hearing speakers | [recordings] [router run] [participants] | Medium to large: a few speakers, word pairs like key / tea |
| 10 | Deaf speakers' stops | [recordings] [router run] [participants] | Large |
| 11 | Do learners benefit from a provisional hint? | [participants], after 7 and 10 | Large |

## 1. False rate of the causal release detector

- **Needs:** the existing detector, run over whole clips without being told where stops start.
- **What would change the report:** few false bursts per minute would support showing the release live as information.
  Many would remove the release mark from the display.

## 2. Two-step live mark

- **Needs:** experiment 1's detector as a gate, then the existing 30 ms release model on each detected burst, with a
  way to answer "not k, p or t". No prompt.
- **What would change the report:** clearly more coverage than 26% at no more than 3 false marks per minute, for the
  worst speaker as well as the median, would reopen a live place mark.

## 3. A better release detector

- **Needs:** a published method such as the plosion index (K28) in place of the 6 dB rule.
- **What would change the report:** finding many more than 58% of p would raise the share of stops every release-based
  result covers, and might change the prompted verdict.

## 4. A closure-gap model with longer memory

- **Needs:** retraining with more than 120 ms of context, and more non-stop examples like f, th and dh.
- **What would change the report:** detecting most stops at no more than 3 false gaps per minute for every speaker would
  change "closure gap: neither".

## 5. Per-speaker thresholds

- **Needs:** a threshold fitted on a few of the test speaker's own sentences, then tested on the rest. Whether to adapt
  to a speaker at all is the project owner's decision; for a learner, adapting can hide errors.
- **What would change the report:** if the worst speaker's coverage and false marks come close to the median, much of
  the problem is calibration and not the model.

## 6. Check the release estimates by hand

- **Needs:** a person marking burst onsets on a sample, including stops where the detector found none.
- **What would change the report:** large or letter-specific errors would move every release-based result, above all
  for p.

## 7. Expected sound or actual sound?

- **Needs:** existing recordings with one burst and transition swapped for another (a t put where the word has a k),
  from the same speaker. Then decode them with the router.
- **What would change the report:** if the router keeps reporting the expected letter, "place: router" falls to
  "neither" for feedback. If it reports the swapped sound, the verdict gains real support. Splices can sound
  unnatural, so an unclear result needs experiment 9.

## 8. What the router showed at each decode

- **Needs:** a decode run that saves the letters from every decode, not only the settled list.
- **What would change the report:** real first-answer and settled times in place of the best case and the 470 ms
  estimate, and how often the router's own early answer changes. Frequent changes would mean the router's label should
  be shown only once settled.

## 9. Deliberate wrong productions

- **Needs:** hearing speakers asked to say the wrong stop on purpose, or to drop the voicing.
- **What would change the report:** the first direct measure of how often each system catches an error. Everything so
  far measures agreement with correct speech.

## 10. Deaf speakers' stops

- **Needs:** consenting deaf speakers, recordings, and a phonetician's labels of what was produced.
- **What would change the report:** potentially all of it. Unreleased stops, weak place contrasts or unusual timing
  could move any verdict either way.

## 11. Do learners benefit?

- **Needs:** learners, a simple display, and a later test without it. Compare a provisional hint that may be overturned
  with a router label only, and with no label, and vary the delay.
- **What would change the report:** whether the prompted classifier's hint is allowed at all, and whether about 100 ms
  is the right target.
