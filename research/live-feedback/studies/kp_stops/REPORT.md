# k, p and t: can a small live classifier beat the router?

**Status.** A research experiment on recordings, not product code. Nothing here was tried on a screen with a person.

**Data.** CMU ARCTIC: 7 adult speakers of typical speech reading aloud. 2,997 clips, 11,078 labeled k p t and 7,367
labeled b d g. The pretrained recognizer's decodes were read from a cache; it was not rerun.

---

## Level 1: the answer on one page

**The question.** A live visual for deaf speakers could show something about each stop consonant. A *stop* is a sound
made by blocking the mouth and letting go: p t k b d g. The pretrained recognizer, called the **router** here, already
names stops, but late. Can a small **classifier**, a program trained to choose among a few answers, do it soon enough
and reliably enough to show?

**The answer.** It is sooner, but not reliable enough to mark stops on its own. In running speech it marks about one
k, p or t in five. The router marks more than nine in ten.

| What the screen might show | Use | Why |
|---|---|---|
| **Place** (where the mouth closed): k, p or t | **Router**, after the sound | The small classifier is about 0.09 to 0.11 s sooner but marks 19% of stops. The router marks 94%. |
| **Place, when the exercise names the word** | **No live mark yet** | At most a provisional hint from the classifier, and only after a test with users. Forced to answer, it is wrong about 1 time in 5 or 4. |
| **Closure gap**: "your mouth is shut now" | **Neither** | It fires where there is no stop, or misses most stops. |
| **Voicing** (whether the vocal folds buzz): b d g or p t k | **Router**, as a late label | Nothing we tested can honestly tell a learner "your voice was on". |
| **Release**: the burst when the mouth opens | **Information only** | A missing burst is often normal. Never score it. |

**What the live visual should show**

- **Live:** no place mark and no gap mark. A plain trace of how voice-like the sound is could run live. It follows the
  signal, but nobody has tested it as a display, so it should carry no words.
- **Afterwards:** the router's place label.
- **If a burst is detected:** it may be shown, with no right or wrong attached.

**When to show "unknown" instead**

- The router names no k, p or t.
- The router later disagrees with a provisional hint: withdraw the hint.
- The classifier is unsure between its choices.

We did not test any rule for when to doubt the router.

Do not mark a stop wrong for an unreleased t, a tapped t (as in American "water") or a t made in the throat (as in
"button"). All are normal English. So are b d g with little or no voice while the mouth is closed.

**The catch.** The router's near-perfect score counts agreement with the dictionary, on typical speakers who mostly say
what the dictionary says. For voicing, its answer follows the expected letter almost entirely. We have **not measured**
whether it reports "t" when a learner says t in place of k. Test that before trusting its label as feedback.

**What this does not cover.** Deaf speakers, children and spontaneous speech.

---

## Level 2: the evidence

### Words used

| Word | Intuition first, then the meaning | Where the analogy breaks |
|---|---|---|
| **Place** | Which door is shut: the lips (p), the ridge behind the teeth (t) or the soft palate at the back (k). | A door is open or shut. The exact spot for k moves with the neighbouring vowel. |
| **Closure** | A held breath: the mouth is blocked and it goes quiet. | It is not always quiet. Voice can hum through a b d g closure. |
| **Release, burst** | A cork popping: the block opens with a short noise. | Many stops never pop, and that is normal. |
| **Voicing** | A buzzer in the throat: whether the vocal folds vibrate. | English "voiced" b d g can be made with no buzz during the closure. |
| **Router** | A careful referee who calls the play afterwards. Here, the pretrained recognizer. | It also knows what words usually sound like, so it can call the expected play. |
| **Detection** | A smoke alarm: is anything there at all? | An alarm knows one kind of fire. Ours must also say which of three. |
| **Classification** | Sorting a letter already in your hand into a pigeonhole. | The sorter cannot say "there was no letter". |
| **Mark** | One thing the screen shows: "k", say. | |
| **Coverage** | Share of real stops that get a mark. | Says nothing about whether the mark is right. |
| **Accuracy** | Share of marks that are right. | A system that almost never speaks can score high. |
| **Balanced accuracy** | Accuracy worked out for each letter, then averaged, so the common letter (t) cannot carry the score. | |
| **False mark** | A mark where there was no k, p or t. Counted per minute of other audio. | "No k p t" is decided by automatic dictionary labels, which can be wrong. |
| **Threshold, operating point** | An alarm's sensitivity dial. Each setting trades missed fires against false alarms. | One dial setting did not give the same false-alarm rate in every house (speaker). |
| **Abstain** | Saying "I don't know". | |
| **Look-ahead** | How much sound after the burst the system hears before it answers. | Waiting longer stops helping early. |
| **Median, p90** | The middle value; the value that 9 cases in 10 come in under. | |
| **Provisional, confirmed** | A pencil mark, then ink. | A pencil mark the learner has already read cannot be unread. |

Two kinds of classifier are compared with the router. The **live classifier** is a small network that reads the last
0.12 s of sound every 10 ms and answers k, p, t or "other". The **prompted classifier** is told a stop is due and only
picks which one.

### What each output is for, and when it must arrive

The references K1 to K16 are in [LITERATURE_ADDITIONS.md](LITERATURE_ADDITIONS.md). **No study found tested a display
of one's own speech sounds, or a deaf learner using one.** Every target below is borrowed from another task.

| Output | Decision it drives for the learner | When it must arrive | Support |
|---|---|---|---|
| Closure gap | "Did my mouth close just now?" | About 100 ms after the closure starts; 45 ms as a stretch | By analogy: lagging talker video (K1 to K4; K5 for hard-of-hearing listeners), delayed hearing of one's own voice (K8, K9), reaching movements (K10, K11) |
| Voice on or off | "Was my voice on?" | Same | Same |
| Release mark | None; information | Same, if it is to feel part of the sound | Same |
| Place label, live | "Was that k or p?" | About 100 ms after the release | An engineering choice, not a finding |
| Place label, after the fact | Think it over, try again | **No deadline found** | Delayed "how did it go" feedback did not harm deliberate learning (K12, K13); instant feedback hurt retention on timing tasks (K14); weak support from speech (K15) |
| Anything, for a deaf learner | | **Unknown** | K16 asks for "immediately" and gives no number. K6 and K7 set no limit |

### Speed, against the router

Milliseconds from the labeled start of the stop to the mark on screen. Audio arrives in chunks; 50 ms is about what the
app uses now and 10 ms is the best plausible case. Screen painting and audio capture are excluded throughout.

| System (median / p90) | k p t together | k | p | t | Stops covered by the row (k p t) |
|---|---|---|---|---|---|
| Live classifier, 10 ms chunks | 66 / 108 | 80 / 115 | 84 / 108 | 57 / 98 | its correct marks, 1,853 |
| Live classifier, 50 ms chunks | 88 / 130 | 98 / 140 | 107 / 131 | 80 / 120 | the same |
| Live classifier, stronger training, 50 ms | 85 / 138 | 95 / 145 | 100 / 140 | 78 / 128 | its correct marks, 2,407 |
| Prompted, 30 ms after release, k/p/t, 10 ms chunks | 88 / 120 | | | | released stops the router got right, 6,646 |
| The same, 50 ms chunks | 107 / 145 | | | | the same |
| Router, first answer (**best case**) | 178 / 244 | 192 / 246 | 194 / 247 | 165 / 237 | 8,465 |
| Router, confirmed answer (**estimate**) | 470 / 522 | 482 / 531 | 488 / 537 | 457 / 506 | 10,395 |

Sources: `stream_latency.csv`, `stronger_latency.csv`, `stronger_latency_common.csv` (stronger t),
`prompted_latency.csv`, `stream_router_latency.csv`.

**The rows cover different stops, so compare them only roughly.** For a fair comparison, take the same stops
(`stream_latency_common.csv`; medians, k p t together):

| Same stops | Classifier, 10 / 50 ms chunks | Router, first answer | Router, confirmed |
|---|---|---|---|
| Live, first training (1,469 stops) | 66 / 88 | 177 | 481 |
| Prompted (6,646 stops; `prompted_latency.csv`) | 88 / 107 | 180 | 481 |

- **The router's first answer is a best case.** It times the router's final answer by the first time it looked at that
  stretch of audio. The cache does not record what it showed then.
- **The confirmed time is an estimate** of when the answer stops changing. Confirming it needs a rerun of the router.
- The router's median is 192 ms for k, 194 ms for p and 165 ms for t. All three together give 178 ms, because t is
  faster and more common.
- On the same stops, the live classifier beats the router's best case by a median 110 ms (10 ms chunks) or 89 ms
  (50 ms chunks); stronger training gives 113 and 97 ms (`stronger_latency_common.csv`).
- A k, p or t lasts a median 80 ms. The live classifier's correct mark lands before the stop ends in 69% of cases with
  10 ms chunks and 45% with 50 ms.

**Where the live classifier's time goes** (first training, medians in ms; medians of parts do not add to the median
total):

| Part | k | p | t |
|---|---|---|---|
| Labeled start to release (set by the mouth) | 61 | 74 | 44 |
| Release to the next 10 ms decision | 5 | 5 | 5 |
| Further evidence before it commits | 10 | 0 | 10 |
| Waiting for the audio chunk (10 / 50 ms) | 0 / 20 | 0 / 20 | 0 / 20 |
| Computing (10 / 50 ms chunk) | 0.06 / 0.26 | 0.06 / 0.26 | 0.06 / 0.26 |

Computing hardly matters. Waiting for the mouth to open is most of it. With 10 ms chunks, about 21% of correct marks on
stops with a detected release arrive before the estimated release, so the classifier sometimes commits on the closure
and what led into it.

![Accuracy against audio heard after the release](figures/fig01_look_ahead.png)

- **How to read:** left to right is more sound heard after the burst. Higher is better. The dashed line is guessing.
- **What to notice:** the trained model gains most in the first 20 to 40 ms and then flattens. The one-number cue stays
  far lower, and for k against p it barely leaves chance.
- **Why it matters:** waiting longer will not rescue the label. For k/p/t, 30 ms gives 0.785 and 80 ms gives 0.799.

| Heard after release | k vs p: median (worst) | k vs t | p vs t | k / p / t |
|---|---|---|---|---|
| 5 ms | 0.797 (0.708) | 0.787 (0.604) | 0.770 (0.702) | 0.689 (0.556) |
| 10 ms | 0.823 (0.769) | 0.839 (0.640) | 0.847 (0.764) | 0.747 (0.617) |
| 20 ms | 0.837 (0.814) | 0.872 (0.678) | 0.868 (0.790) | 0.776 (0.653) |
| 30 ms | 0.848 (0.727) | 0.878 (0.679) | 0.871 (0.807) | 0.785 (0.625) |
| 40 ms | 0.848 (0.711) | 0.868 (0.678) | 0.864 (0.815) | 0.800 (0.613) |
| 60 ms | 0.863 (0.716) | 0.877 (0.749) | 0.878 (0.801) | 0.806 (0.634) |
| 80 ms | 0.858 (0.775) | 0.880 (0.769) | 0.880 (0.809) | 0.799 (0.671) |

Measure: balanced accuracy at an estimated release, median over speakers, strict split (`place_curve.csv`). Chance is
0.50 for two letters and 0.33 for three.

![Time to screen](figures/fig02_latency.png)

- **How to read:** each dot is a median and each bar ends at the p90, in time from the start of the stop. Further left
  is sooner.
- **What to notice:** both classifiers come in well before the router, and their medians come after the median release.
- **Why it matters:** the classifier's lead is real, but it is a lead on a mark that usually does not appear. The rows
  cover different stops; use the same-stops table above for exact gaps.

### Does it mark the stops? Live classifier against the router

All 11,078 k p t, over whole clips, speakers and sentences unseen (`stream_summary.csv`, `stronger_summary.csv`,
`stream_false_fires.csv`, `stronger_false_fires.csv`).

| System | Coverage | Accuracy | Right per 100 stops | Wrong per 100 stops | False marks per minute |
|---|---|---|---|---|---|
| Live classifier, first training | 19.0% | 88.1% | 16.7 | 2.3 | 3.9 |
| Live classifier, stronger training | 26.5% | 82.0% | 21.7 | 4.8 | 4.2 |
| Router | 94.2% | 99.6% | 93.8 | 0.4 | 1.5 |

The false-mark budget was 3.0 per minute, fixed in advance and set on a different speaker from the one tested. On test
speakers it came out at 3.9 and 4.2. The threshold did not carry over.

**Stronger training buys coverage with accuracy.** At the same false-mark rate of about 4 per minute, computed after the
fact with one threshold for everyone, the stronger model marks 26% of stops against 19%, and is right on 86% of them
against 90% (`stronger_curve.csv`).

![Coverage by speaker](figures/fig03_coverage_by_speaker.png)

- **How to read:** one group per speaker. The left panel is the share of stops marked; the right is false marks per
  minute.
- **What to notice:** the first classifier's coverage swings from almost nothing to under 40%, and its false marks swing
  by more than tenfold. The router varies far less.
- **Why it matters:** a learner cannot know in advance which kind of speaker they are to the classifier.

**Reliability by speaker.** k/p/t. "Released, 30 ms" is balanced accuracy when the system is handed the release.

| Speaker | Released, 30 ms | Live first: coverage / accuracy / false per min | Live stronger | Router: coverage / false per min | Prompted: answered / accuracy |
|---|---|---|---|---|---|
| awb | **0.625** | **1.6%** / 85% / 0.9 | **3.0%** / 85% / 0.4 | 97% / 1.3 | 29% / 84% |
| bdl | 0.827 | 23% / 93% / 4.5 | 35% / 91% / 5.5 | 95% / 1.3 | 53% / 90% |
| clb | 0.824 | 5% / 93% / 0.8 | 13% / 95% / 1.3 | 95% / 1.1 | 27% / 96% |
| jmk | 0.785 | 39% / 89% / **13.5** | 44% / 79% / **11.1** | 94% / 1.4 | **4.5%** / 96% |
| ksp | 0.732 | 18% / 90% / 3.2 | 22% / 82% / 3.5 | **89% / 4.9** | 41% / **75%** |
| rms | 0.805 | 20% / 92% / 2.0 | 27% / 89% / 2.1 | 96% / 0.4 | 15% / 100% |
| slt | 0.735 | 27% / **77%** / 5.3 | 42% / **69%** / 8.5 | 94% / 0.4 | 26% / 91% |

Bold marks the worst in a column. "Prompted" is the causal release, 30 ms, with abstention, as a share of all stops
(`place_by_speaker.csv`, `stream_by_speaker.csv`, `stream_ff_by_speaker.csv`, `stronger_by_speaker.csv`,
`stronger_ff_by_speaker.csv`, `prompted_abstain_by_speaker.csv`).

![Coverage and accuracy against false marks](figures/fig04_operating_curve.png)

- **How to read:** left to right allows more false marks per minute, on a log scale. One panel shows coverage, the other
  accuracy. The curves were **computed after the fact on test speakers**, so they show what a dial could do, not how to
  set it. Diamonds are the real results.
- **What to notice:** more coverage is bought with many more false marks and lower accuracy. The accuracy axis starts
  at 70%.
- **Why it matters:** no setting shown turns the classifier into the router.

**Reliability by context.** k/p/t coverage / accuracy (`stream_by_context.csv`, `stronger_by_context.csv`,
`prompted_by_context.csv`).

| Context | Live first | Live stronger | Router | Prompted, causal |
|---|---|---|---|---|
| Before a vowel | 17% / 89% | 24% / 84% | 95% / 99.8% | 29% / 88% |
| Before a consonant | 18% / 85% | 26% / 77% | 93% / 99.3% | 25% / 87% |
| Before a pause | 14% / 91% | 22% / 84% | 94% / 99.6% | 18% / 82% |
| After s, before a vowel | 42% / 92% | 47% / 89% | 99% / 100% | 49% / 93% |
| No release detected | 11% / 80% | 15% / 74% | 90% / 99.1% | counts as "unknown" |

"After s" (as in "sky" or "spy") looks good on k/p/t largely because t dominates there. On **k vs p** after s, the live
classifier scores 56% (first) and 45% (stronger), about a coin flip.

### Within one speaker, pooled, speaker-only, strict

The **split** says what the model was allowed to learn from. It is like the difference between revising from last
year's exam and from the exam about to be sat.

- **Within:** trained and tested on one speaker.
- **Pooled:** clips mixed at random, so the test speaker is in training.
- **Speaker-only:** test speaker unseen, but the same sentences read by others are in training.
- **Strict:** neither the speaker nor the sentences seen. **Every headline number uses this.**

Trained model, 30 ms, balanced accuracy, median (worst) (`place_curve.csv`):

| Split | k vs p | k vs t | p vs t | k / p / t |
|---|---|---|---|---|
| Within | 0.916 (0.899) | 0.917 (0.872) | 0.900 (0.860) | 0.857 (0.813) |
| Pooled | 0.920 (0.895) | 0.909 (0.871) | 0.911 (0.861) | 0.870 (0.818) |
| Speaker-only | 0.860 (0.736) | 0.880 (0.664) | 0.861 (0.796) | 0.797 (0.614) |
| Strict | 0.848 (0.727) | 0.878 (0.679) | 0.871 (0.807) | 0.785 (0.625) |

- Most of the drop is from unfamiliar **speakers**, not familiar sentences: k vs p is 0.860 speaker-only and 0.848
  strict.
- The **transfer index** asks whether one dividing line can serve everyone: how far each speaker's own line sits from
  the others', relative to the gap between the two sounds. It is like asking whether one shoe size fits a group. Below
  about 0.3 is good. With only 7 speakers, the spread itself is very uncertain. Under the strict split:

| Cue | k vs p | k vs t | p vs t |
|---|---|---|---|
| One number (the burst's "centre of pitch") | 1.21 | 0.45 | 0.36 |
| Trained model | 0.23 | 0.19 | 0.11 |

**Trained against simple.** Unlike the earlier s/sh work, where one number was enough, a trained model clearly wins
here (30 ms, strict, median):

| Model | k vs p | k vs t | p vs t | k / p / t |
|---|---|---|---|---|
| One number | 0.556 | 0.755 | 0.737 | 0.564 |
| Nearest average on 12 burst-shape numbers | 0.683 | 0.766 | 0.758 | 0.630 |
| Logistic regression (a weighted vote) on the same 12 | 0.736 | 0.751 | 0.785 | 0.651 |
| Logistic regression on the spectrum picture | 0.815 | 0.850 | 0.833 | 0.746 |
| Small network on the spectrum picture | 0.848 | 0.878 | 0.871 | 0.785 |

That says the information is in the sound. It does not say a display is ready.

**Normalization is the project owner's decision.** Adjusting to each speaker (by a short setup recording, say) might narrow the spread
above, or might hide the very errors a learner needs to see. This study does not choose.

### The prompted case: a stop is known to be due

Knowing a stop is coming removes false marks. It does not remove wrong answers. ARCTIC does not label releases, so two
estimates are used. The **detector** release looks at the whole stop before choosing. The **causal** release takes the
first sharp rise, as a live system would, and is still told where the stop starts.

30 ms after release, strict (`prompted_forced.csv`, `prompted_abstain.csv`). "Forced" is pooled plain accuracy on
released stops, not the balanced median used above.

| Task | Forced, detector | Forced, causal | Abstaining, causal: answered (of all stops) | Accuracy of those |
|---|---|---|---|---|
| k vs p | 81.9% | 81.2% | 46% | 90.9% |
| k vs t | 82.4% | 80.7% | 41% | 91.2% |
| k / p / t | 74.8% | 73.1% | 28% | 88.0% |

- A forced answer is wrong about 1 time in 5 on a pair and 1 in 4 on three letters.
- To abstain, the system uses a cut-off chosen on another speaker to give **95%** right. On test speakers it gave 88 to
  91%.
- The cut-off does not transfer: for k/p/t it ranged from 0.47 to 0.97 across speaker pairs, and one speaker (jmk) was
  answered on only 4.5% of stops (`prompted_cutoffs.csv`).

So it is at most a **provisional hint**, and only after a test with users.

### The closure gap

Could the screen show "closed now"? Two ways were tried: a **level rule** (the sound got much quieter than it has
been) and a **trained model**. All p t k b d g, speakers unseen (`gap_detection.csv`, `gap_false.csv`,
`gap_pause.csv`, `gapmodel_detection.csv`, `gapmodel_false.csv`, `gapmodel_pause.csv`).

| Method, setting | Stops detected (worst speaker) | False gaps per minute (worst) | Median ms, 10 / 50 ms chunks | Pauses inside a sentence that newly light it |
|---|---|---|---|---|
| Rule, tuned to catch stops | 70% (60%) | **112** (133) | 28 / 48 | 44% |
| Rule, held to 3 false per minute | 8% (0%) | 4.0 (13.6) | 58 / 70 | 7% |
| Logistic regression, 3 per minute | 27% (0%) | 4.1 (14.1) | 23 / 45 | |
| Small network, 3 per minute | 38% (0.8%) | 4.2 (9.2) | 23 / 44 | 6% |
| Small network, 10 per minute | 57% (12%) | 10.3 (18.3) | 20 / 41 | 15% |

"False per minute" counts fires inside vowels, nasals, w y r l and hisses. The router's first answer for stops arrives
at a median 179 ms. The gap marker is fast enough and not reliable enough. **Neither.**

The rule tuned to catch stops fails because hisses like f and s are also much quieter than vowels. The network finds
b d g poorly (26% of b and 19% of d at 3 per minute); voice humming through the closure is a likely reason.

### Voicing

Two different questions hide here: *which letter is this* (b d g or p t k), and *was the voice on*.

**Against the dictionary letter** (balanced accuracy, median over speakers; `voicemodel_router.csv`):

| Method | Balanced accuracy (worst) | Median ms to screen (10 ms chunks) |
|---|---|---|
| Rule on periodicity (how regularly the waveform repeats) | 0.709 (0.663) | 38 |
| Small network, at its trained time | 0.775 (0.670) | 47 |
| Small network, 60 ms | 0.789 (0.763) | 58 |
| Router, first answer, best case (covers 91.5% of stops) | 0.982 (0.953) | 175 |
| Router, confirmed (estimate) | | 469 |

**Against the sound that was made.** Here each stop is also sorted by whether its closure was measurably periodic. An
answer that follows the mouth changes with that measurement inside one letter group. An answer that follows the word
changes with the letter (`voicemodel_made_vs_expected.csv`; rule and network 40 ms after the start).

| Letter group, closure | Stops | Rule says "voiced" | Network | Router |
|---|---|---|---|---|
| b d g, periodic | 2,957 (router 3,253) | 95% | 95% | 99% |
| b d g, **not** periodic | 2,187 (router 2,593) | 28% | 69% | **97%** |
| p t k, periodic | 497 (router 558) | 89% | 69% | **9%** |
| p t k, not periodic | 7,364 (router 8,234) | 11% | 20% | 1% |

![Voicing: made against expected](figures/fig05_voicing_made_vs_expected.png)

- **How to read:** the share answered "voiced", grouped by letter and by what the closure measured. In the shaded groups
  the two disagree.
- **What to notice:** the router follows the letter almost entirely. The network follows both the signal and the letter.
- **Why it matters:** an answer pulled toward the expected letter can tell a learner they voiced a sound they did not.

Read this with two cautions:

- **The rule's row is a reference, not evidence of accuracy.** It agrees with "measured voicing" partly by
  construction, because both use the same periodicity cue and threshold.
- A b d g with a quiet closure can still be heard as b d g, because English also marks voicing by how soon the voice
  starts after the burst. So the router need not be wrong. It just is not reporting whether the voice was on.

**Devoiced b d g are normal.** Voice can also carry over from the sound before: 24% of p t k after a nasal or w y r l
were still periodic 40 ms in (`voicing_leak.csv`).

**Verdict.** The router may give a late "voiced or voiceless stop" label. A periodicity trace is a candidate for an
unlabeled live display, untested as one.

### The release

A causal detector, told where the stop starts, finds 77% of k/p/t releases: 92% of k, 58% of p and 77% of t
(`prompted_release.csv`). It agrees with the whole-stop detector within 5 ms on 91% of stops found by both, and fires a
median 12 ms after the release. **Its false rate in running speech was not measured.** A burst mark is information
only.

### Agreement with the router, and what an overturned mark looks like

Each live classifier mark can later be compared with the router (`stream_agreement.csv`, `stronger_agreement.csv`):

| | First training | Stronger training |
|---|---|---|
| Marks on real stops | 2,103 | 2,935 |
| Router confirms | 86% | 80% |
| Router says a different one of k p t | 11% | 17% |
| Router names no k p t there | 3% | 3% |
| When they disagree, the router matches the label | 234 of 240 | 500 of 506 |
| False marks the router never addresses (no k p t within 100 ms) | 499 of 610 | 446 of 652 |

**What the learner would see.** They say "key". The screen shows **t** a few hundredths of a second after they begin.
About 0.1 s later, at best, it changes to **k**; on the estimate of when the router settles, about 0.4 s later. They may
reasonably think they said t first and then fixed it, or that the screen cannot be trusted. Only 0.3% of correct marks
are overturned, but the learner cannot tell a correct mark from a wrong one while looking at it. (This is an
illustration built from the medians above, not an observed case.)

And most false marks are never corrected at all, because the router has nothing to say there. In the first training,
many false marks fall on "ch" (109 of 610), d (77) and "j" (50).

![SKETCH of the display the verdicts allow](figures/fig06_SKETCH_stop_display.png)

- **How to read:** a drawing, not software or data. Time runs left to right: a live voice trace, the burst as
  information, the router's labels arriving afterwards and "?" where unsure.
- **What to notice:** only the trace moves live. Nothing claims a live place, a closure or a correct voicing.
- **Why it matters:** an empty space teaches nothing wrong. A confident wrong mark teaches an error.

---

## Level 3: methods, definitions, caveats

### Data

- 2,997 ARCTIC clips, the ones the router had decoded. 18,445 labeled p t k b d g. Labels are **dictionary** phones,
  aligned automatically; they can be a frame or two off and do not record what each speaker actually made.
- ARCTIC has **no release labels**. Releases are estimates (rise of at least 6 dB in 20 ms on a noisy frame).
- 278 sentences were read by 6 or 7 of the 7 speakers, which is why the sentence split matters.

### Splits and tuning

- Test one speaker; the next speaker in the list tunes; the other 5 train. 4 sentence folds. Strict means the test
  speaker's sentences are also removed from training.
- For the trained classifiers, early stopping and thresholds use the tuning speaker only. The gap and voicing **rules**
  are fitted on the 5 training speakers.

### Definitions

| Term | Definition |
|---|---|
| Decision | Every 10 ms, from the last 120 ms of audio. Nothing later is read. |
| Mel patch ("spectrum picture") | Loudness in 20 pitch bands, in short slices over time, relative to the recent loudest sound. |
| Mark | First decision where some stop passes the threshold; keeps that letter; ends after 3 quiet decisions. |
| Match | Mark begins from 40 ms before the labeled stop starts to 100 ms after it ends. Every other mark is false. |
| Latency | Arrival of the needed audio chunk plus compute, minus labeled start. No capture or screen paint. |
| Router first answer | Time of the first decode containing that audio: a best case. |
| Router confirmed | First decode that looks 300 ms past the phone's end, plus median compute (62 ms). Estimate. |
| Closure periodic | More than half the decisions from 25 ms after the start to the release are at or above the rule's trained threshold. |

### Models

| Model | Size | Used for |
|---|---|---|
| Release classifiers | Up to one hidden layer of 32 | Look-ahead, splits, prompted case |
| Live classifier, first training | One hidden layer of 64; 32,004 parameters | Running speech |
| Live classifier, stronger | Chosen per speaker: 64 units with 120 ms of context, or 128 with 200 ms; more data | Running speech |
| Gap and voicing | Logistic regression, or one hidden layer of 64 | Closure and voicing |

The first live classifier computes a 10 ms chunk in a median 0.06 ms on one CPU thread (`timing.json`). Timing files
differ between reruns.

### Choices made after seeing results

- **Stronger training was added after the first test-speaker results had been seen.** Its variants were fixed before
  their results were looked at, and the variant for each test speaker was chosen on the tuning speaker. The single
  variants' test results are after the fact.
- **The gap rule's search grid was widened** after training data showed that no setting met the false-gap budget.
  (The script shows only the final grid.)
- The operating curve (fig04) is after the fact on test speakers.

### Where these numbers are optimistic

- The released-stop results cover only stops with a detected release: about 92% of k, 58% of p and 77% of t.
- Prompted results are told where the stop starts and stop searching 30 ms after its labeled end. A prompt gives
  neither.
- Tuning-speaker scores in the prompted case are slightly optimistic, since that speaker also chose early stopping.
- The router's first-answer times are a best case.

### Caveats

- **Seven typical adults reading aloud.** Nothing here is about deaf speakers, children or spontaneous speech.
- Three of the seven have non-US accents and are scored against General American dictionary labels.
- With 7 speakers, small differences between systems mean little.
- 16 kHz audio: nothing above 8 kHz.
- The router's accuracy against the dictionary does not measure how it treats a mispronunciation.

### Issues found in existing code or documents (reported, not changed)

1. **The earlier router delays are a best case.** `../phonetic_buckets/scripts/02_generalist_by_bucket.py` times a
   committed phone by the first decode that contained it. This applies to the 142 to 195 ms in that report and in
   section 20.K of [CONCEPTS.md](../../CONCEPTS.md). For k/p/t, the confirmed answer here is estimated at about
   470 ms.
2. A trap, avoided here: the tuning speaker's scores in `place_predictions.parquet` come from a model partly trained on
   the current test speaker. Choosing cut-offs from them would leak, so script 09 retrains.

---

## What is established and what is not

| Claim | Status |
|---|---|
| A trained model beats the one-number cue for k / p / t place | **Established** on ARCTIC, typical adults |
| Most of the gain from audio after the release is in by 20 to 40 ms | **Established** here; agrees with older studies |
| At about the same false-mark rate or a higher one, the live classifier marks far fewer stops than the router | **Established** for these models; other models were not exhausted |
| The classifier is sooner than the router | **Established** against the router's best case |
| The router's confirmed answer takes about 470 ms | **Not established**: an estimate; needs a router rerun |
| A false-mark threshold set on one speaker holds for another | **Not true** here |
| Knowing the word makes the classifier good enough for feedback | **Not established**: 88 to 91% with abstention, target 95% |
| The closure gap can be shown live | **No** with the methods tried |
| Router voicing answers follow the expected letter, and the network's partly do | **Established** against this periodicity measure |
| A periodicity trace helps a learner | **Not established**: untested as a display |
| The release detector is safe in running speech | **Not measured** |
| The router reports what a learner actually said when it is wrong | **Not measured** |
| About 100 ms is the right live target | **Not established**: analogy only |
| Any of this holds for deaf speakers, children or spontaneous speech | **Not established** |
| Whether to adapt to each speaker | **Open: the project owner's decision** |

Next steps, smallest first, are in [NEXT_EXPERIMENTS.md](NEXT_EXPERIMENTS.md). New concepts are explained in
[CONCEPTS.md](../../CONCEPTS.md), section 21.
