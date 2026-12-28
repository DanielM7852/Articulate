# Evidence

Every claim we rely on, how sure we are, and what it does **not** show. Cite claims by ID.

**Applies to every row unless it says otherwise.** The data is CMU ARCTIC: seven adults with typical speech, reading aloud
(four US, one Canadian, one Scottish, one Indian English; five men, two women). Labels are dictionary pronunciations lined up
by software, so "accuracy" means agreement with what the word should contain. Audio is 16 kHz, so nothing above 8 kHz is
visible. The studies reuse the same seven people, so agreement between them is not independent confirmation. **Nothing here
measures deaf speakers, children, spontaneous speech or learning.**

**Strength**

| Label | Meaning |
|---|---|
| **Strong here** | Large effect, seen across the seven speakers. Still only this population |
| **Moderate** | Measured, but few speakers, wide spread or a condition attached |
| **Exploratory** | The method was designed after seeing the data. Needs a fresh test |
| **Simulated** | Measured on altered recordings, not on people who speak that way |
| **Unverifiable here** | The result files are not in this branch |

File paths are relative to `studies/`.

## S against SH

6,823 sounds in 2,857 clips. *Macro F1* runs from 0 to 1 and counts S and SH equally. *CI* is a 95% interval from resampling
the seven speakers.

| ID | Claim | Number | Strength | Source | Do not use it to claim |
|---|---|---|---|---|---|
| S1 | The recognizer names S and SH well, live, with no setup | F1 0.960 (CI 0.946–0.971); worst speaker 0.93. Offline 0.984 | Strong here | `s_vs_sh/results/summary.json`, `uncertainty.json` | That it hears a *mispronounced* S as wrong |
| S2 | One hiss measurement fails for some voices until it is set to the person | F1 0.766 before (worst 0.25), 0.925 after (worst 0.81) | Strong here | same | That personal calibration is safe for learners (see N2) |
| S3 | A trained classifier added nothing for S/SH | 0.924 vs 0.925 with calibration; 0.749 vs 0.766 without | Strong here | same | That trained models never help. For k/p/t one did (K1) |
| S4 | The recognizer may be better than the calibrated measurement | +0.035 F1, CI −0.007 to +0.083 | Moderate: not established | `uncertainty.json` | That one is better |
| S5 | The measurement answers sooner and more often | First correct answer 63 ms vs 188 ms (median); a value on 79% vs 18% of frames | Strong here | `summary.json` | Screen delay. Capture, network and drawing are excluded |
| S6 | Hiss alone cannot tell which sound it is | 60 false marks per minute alone, 1.7 when the recognizer must agree; 96% of S/SH still covered | Strong here | `summary.json` | That the check is instant. It arrives with S5's 188 ms |
| S7 | Neighbouring sounds pull S toward SH | In "street" and after r, the calibrated measurement calls about 11% of S "SH"; the recognizer 2.6% and 0.4% | Moderate | `s_context_breakdown.csv` | That those speakers made an error |
| S8 | The recognizer needs a GPU to keep up live | 52 ms per decode on an M4 GPU; 110 ms on its CPU, against one decode every 100 ms | Moderate: one machine | `timing.json` | Speed on another device |

## Differences between people

| ID | Claim | Number | Strength | Source | Do not use it to claim |
|---|---|---|---|---|---|
| N1 | Personal calibration moves the dividing line. It adds no information | Within-speaker ranking unchanged (0.94–0.999); the common line is off by up to 1.1 of a speaker's own S–SH gap | Strong here | `speaker_normalization/results/segment_auc_by_system.csv` | |
| N2 | Calibrating on a learner's own wrong sounds hides the error | An S moved 80% of the way to SH still displayed as 0.85 of a full contrast | Simulated | `speaker_normalization/results/stress_shifted_s.csv` | A rate for real learners |
| N3 | The speaker matters more than the sound | About 50% of the variation in hiss position is speaker, 38% is S vs SH | Moderate: speaker and microphone are mixed together | `variance_decomposition.json` | That the difference is anatomy |
| N4 | Correcting from other sounds helps, and still fails some people | F1 0.861; better for 7 of 7; awb still 0.59 | Exploratory | `normalization_summary.json` | That it is ready to use |
| N5 | Scaling to the learner's own hiss scores well and hides errors | F1 0.902; hides about half of a shift | Exploratory, simulated | `normalization_summary.json`, `normalization_stress.csv` | |

## Six sound categories

101,222 sounds in 2,997 clips.

| ID | Claim | Number | Strength | Source (`phonetic_buckets/results/`) | Do not use it to claim |
|---|---|---|---|---|---|
| C1 | The recognizer usually gets the category right | 86–97% of sounds, live | Strong here | `generalist_bucket_confusion_live.csv` | That the exact sound is right: vowels match the dictionary 69% strictly, 84% leniently |
| C2 | Its name usually comes after the sound is over | After 82% of vowels and 96–99% of consonants. Median delay 142–195 ms at best; sounds last 70–120 ms | Strong here for "late"; the delay is a best case | `generalist_by_bucket.csv`, `durations.csv` | A settled or on-screen delay |
| C3 | Read speech is too fast for one mark per sound | 11.5 sounds a second; the category changes 10 times a second | Moderate: the rate is measured, "too fast" is our reading | `ribbon_load.json` | What people can read. Nobody was tested |
| C4 | One buzz measurement separates voiced from voiceless about equally in three categories | Within-speaker AUC 0.83–0.86 | Strong here | `contrasts.csv` | That it works in noise |
| C5 | Simple measurements cannot separate f from th, or k from p | AUC 0.63 and 0.51; 0.5 is chance | Strong for these measurements | `contrasts.csv` | That sound cannot separate them (K1) |
| C6 | Common vowel scalings can hide an error entirely | Lobanov hides a squeezed vowel space; log-mean hides a shared shift | Follows from the maths | `vowel_normalization_stress.csv` | |
| C7 | A missing burst is ordinary in stops | A simple rule finds a burst in 98% of k but 51% of p before vowels | Moderate: depends on the rule | `stop_release.csv` | That the speaker left the burst out |

## Calibration options

| ID | Claim | Number | Strength | Source (`calibration/results/`) | Do not use it to claim |
|---|---|---|---|---|---|
| A1 | "Different, and which is higher" needs no calibration | After 5 pairs, plus 5 more if unsure: typical S/SH called different ≥ 99%; one sound used for both called different ≤ 7.2%. **Breaks if** the paired words have different vowels (one sound used for both called different up to 74%) or the microphone is bright (typical S/SH called different as little as 37%) | Exploratory, simulated learners | `K_rank_rule_summary.csv`, `J_goals.csv` | That "different" means correct, or that any word pairs will do |
| A2 | Five pairs are not always enough | No rule met all six goals at 5 pairs | Exploratory | `J_goals.csv` | |
| A3 | The *size* of a contrast is not safe to score | Simulated microphones changed it to 0.58–1.41 of its size | Simulated | `A_summary.csv` | How real phones behave |
| A4 | Correcting the microphone from f and th can do harm | With no microphone change it still moved S by up to 0.26 / 0.20 / 0.16 gap (5 / 10 / 20 sounds, 90th percentile) | Simulated | `G_no_change_control.csv` | |
| A5 | Confident "wrong position" verdicts mislead people with unusual voices | 63–65% of confident verdicts on awb were wrong; 0–7% for the other six | Moderate: one such speaker | `D_verdict_zones.csv` | How common such voices are |

## k, p and t

11,078 sounds. Test speaker and test sentences are both unseen in training. [REVIEW.md](studies/kp_stops/REVIEW.md) argues
which verdicts hold.

| ID | Claim | Number | Strength | Source (`kp_stops/results/`) | Do not use it to claim |
|---|---|---|---|---|---|
| K1 | Told when the burst happens, a small network names k/p/t far better than one measurement | 0.785 vs 0.564 balanced accuracy, 30 ms after the burst; chance 0.33; worst speaker 0.625 | Strong here, for stops with a detected burst: 92% of k, 58% of p, 77% of t | `place_curve.csv` | How it does in running speech |
| K2 | Left to find stops itself, it marks too few | 19.0% marked, 88.1% right, 3.9 false marks a minute. Stronger training: 26.5%, 82.0%, 4.2 | Strong for these models | `stream_summary.csv`, `stronger_summary.csv` | That no small model can do it |
| K3 | The recognizer marks nearly all of them | 94.2% marked, 99.6% right, 1.5 false marks a minute | Strong here | `stream_summary.csv` | That it reports what a learner actually said |
| K4 | The small network is sooner | On the same stops, 89–110 ms sooner than the recognizer's best case | Strong here | `stream_latency_common.csv` | That the lead helps anyone |
| K5 | A false-mark setting does not carry over to new people | Budget 3 a minute; 0.8 to 13.5 on test speakers | Strong here | `stream_ff_by_speaker.csv` | |
| K6 | Knowing a stop is due is not enough | Forced: 73% right on stops with a detected burst. May abstain: 88% right on 28% of all stops; target 95% | Moderate, and optimistic | `prompted_forced.csv`, `prompted_abstain.csv` | A score for a real exercise |
| K7 | The recognizer's voicing answer follows the expected letter | b/d/g with no buzz during closure: called voiced 97%. p/t/k with buzz: 9% | Strong for this measurement | `voicemodel_made_vs_expected.csv` | That those answers are wrong: English b/d/g often have a silent closure |
| K8 | "Your mouth is closed now" could not be shown | A simple rule: 70% found, 112 false a minute. Trained network: 38%, 4.2 | Strong for these methods | `gap_detection.csv`, `gapmodel_detection.csv`, `gapmodel_false.csv` | |

## October vowels and nasals

[october_vowels/README.md](studies/october_vowels/README.md) has these numbers and their sources, on different speakers and
datasets. The nasal detector with 200 ms of history is **unverifiable here**.

## Delay definitions

These delays do not measure the same thing. Say which one you mean. All of ours start at the labeled start of the sound
and leave out capture, network and drawing.

| Number | What is timed | Limits |
|---|---|---|
| **63 ms** (p90 94) | First frame where the calibrated hiss measurement is right | Ignores earlier wrong values |
| **188 ms** (p90 252) | First frame where the recognizer's live output is right for S/SH | A real first answer, but provisional. Only sounds answered within 100 ms of ending; 12% never were |
| **142–195 ms** | A settled answer, credited to the first decode that covered it | **Best case.** The early decode may have said something else |
| **178 ms** (p90 244) | The same, for k/p/t only | **Best case** |
| **about 470 ms** (p90 522) | When that answer stops changing, for k/p/t | **An estimate** from the service's 300 ms wait plus decode time. Needs a rerun |
| **66 / 88 ms** | Correct live k/p/t marks from the small network, 10 / 50 ms audio chunks | Only the 17% of stops it marked correctly |
| **103–187 ms** | [Trajectory study](../trajectory/README.md): from a frame's *centre* to its path point | Starts later than ours, so it cannot be compared directly |

## Replaced claims

Older wording may survive in study notes. These are the current versions.

| Was | Now | Why |
|---|---|---|
| The size of the S–SH contrast is the safe thing to show and score | Show both sounds; judge only different / alike / swapped | A3, and typical speakers differ twofold in contrast size |
| Correct the microphone from f and th | Optional at most | A4 |
| The recognizer answers in 142–195 ms | At best. A settled answer is estimated near 470 ms for k/p/t | See the table above |
| Frequent feedback is known to harm retention | Weak evidence | A 2022 meta-analysis of 61 papers did not support it ([details](studies/calibration/APPENDIX.md#4-where-the-literature-changes-earlier-project-conclusions)) |
| Specialist classifiers don't help | True for S/SH, false for k/p/t place given the burst | S3 and K1 |
| "Place: recognizer" for k/p/t | "Place: recognizer, provisionally" | Mispronunciations were never tested |
