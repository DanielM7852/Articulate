# Articulate | From speech to a live practice path

**Research question.** Can learners use a moving cursor and brief consonant checkpoints to improve how they pronounce an unfamiliar word, even after the visual feedback disappears?

## Prototype decision

Start with a horizontal timeline. Let the encoder learn three values per frame for vertical position, radius and colour. Keep a separate branch for brief events such as stop releases. This leaves the visual mapping learned and lets the event detector use the full speech features. Three dimensions are a hypothesis to test. A spectrogram displays many frequency values at each instant, so its two axes do not establish a three-value limit.

| Display element | Source | What the learner does |
|---|---|---|
| Horizontal position | Elapsed time for pacing, estimated reference progress for self-paced practice | Follow the timing or slow down for a difficult sound |
| Height, radius, colour | Three learned outputs from the same encoder for reference and learner | Match the target path and sample markers |
| Shaded band | Variation across accepted readings, shown here for height | Stay within a range of acceptable positions |
| Checkpoint | Expected event from the prompt, evaluated against the audio | Attempt the brief sound and review feedback after it occurs |

For **speak** /spiːk/, show a hold for /s/, a checkpoint for /p/, a sustained /iː/ and a final /k/ checkpoint. During a checkpoint, reduce the continuous tracking penalty. Allow acceptable variants such as a final stop without an audible release. Start with sustained vowels and fricatives plus /p t k b d ɡ/. Test affricates as a checkpoint followed by a short continuous segment.

## Architecture

```mermaid
flowchart TD
  A[Accepted recordings] --> C[Shared frozen WavLM layer 9]
  B[Streaming learner audio] --> C
  C --> D[Learned 3D projection]
  C --> E[Temporal event detector]
  C --> F[Online alignment]
  G[Target phones and allowed variants] --> F
  G --> H[Contextual quality estimate]
  E --> H
  D --> I[Reference band and live trace]
  F --> I
  F --> H
  H --> J[Checkpoint feedback]
  I --> K[Practice display]
  J --> K
```

Compute the reference offline using the same audio context available to the live encoder. Cache it. Use measured feature width from the checkpoint. A causal prediction head alone cannot remove future context used by the backbone. Replay microphone-sized chunks and log buffering, encoder time, alignment delay and display delay separately.

**Time mode** advances at a fixed rate and preserves pauses. **Progress mode** uses constrained online dynamic time warping on higher-dimensional features to track the learner against the reference. Limit jumps, allow pauses and track skipped sounds explicitly. If alignment becomes uncertain, pause scoring and show “tracking uncertain”. Preserve elapsed time separately so alignment cannot erase timing errors. Use offline alignment as a comparison.

## Six-week prototype roadmap

The weeks are planning estimates. Data access and participant recruitment may extend the schedule.

| Week | Build | Evidence needed to move on |
|---|---|---|
| 1 · Data and replay | Request restricted corpora, inventory recordings, split by speaker and cache WavLM features. Build a chunked replay harness. | Compare live and offline embeddings. Report median and p95 microphone-to-display delay on target hardware. |
| 2 · Compression | Compare uncompressed features, PCA, a reconstruction autoencoder and a contrastive projection at 2, 3, 4, 6, 8 and 32 dimensions. | Plot across-speaker ABX error by contrast and variation across repeated sounds. Separate sustained sounds from brief events. |
| 3 · Checkpoints | Train a temporal head on aligned segments. Detect event presence, identity and timing. Add an expected-phone quality head only where labels support it. | Report event precision, recall, onset error and confusion pairs. Test omissions, unreleased stops and uncertain examples. |
| 4 · Integration | Build reference bands from accepted readings. Connect both branches to the display. Compare time and progress modes on the same recordings. | Replay a slow correct attempt, a substitution and a deletion. Check that the slower reading tracks and errors stay visible. |
| 5 · Model comparison | Run the controlled comparisons below on unseen speakers. Check expert agreement and false alarms on acceptable accents. | Choose the smallest useful display. Record losses by sound, alignment failures and latency alongside average scores. |
| 6 · Learner pilot | Compare practice with and without feedback. Include deaf and hard-of-hearing collaborators in design and testing with informed consent. | Measure listener-rated improvement without feedback and transfer to new words. Use pilot results to revise the interface. |

## Training and evaluation

- **Continuous branch.** Pair accepted renditions of matching sounds across speakers. Use nearby contrasts as negatives, preserve local distances and penalize jitter during holds. Compare against reconstruction alone. Avoid smoothing across stop boundaries.
- **Event branch.** Detect what happened from audio, then compare it with the expected sound and its neighbours. Score timing separately. Class probabilities measure identity confidence. Calibrate quality estimates against human labels before showing percentages.
- **Progress and scoring.** Compare height, radius and colour separately after normalization. Keep the visual palette ordered and provide a shape or text cue for colour differences. Inspect per-channel errors so matching height alone cannot hide a mismatch.
- **Pilot.** Counterbalance condition order, use matched word lists and ask listeners who do not know the practice condition to rate recordings. Track cursor error separately from speech improvement.

### Controlled comparisons

| Run | Cursor | Events | What the comparison tests |
|---|---|---|---|
| A | Learned X, Y, size, colour | Off | Original baseline |
| B | Same as A | On | B vs A isolates checkpoint feedback |
| C | Time, learned Y, size, colour | On | C vs B tests the combined change in layout and available dimensions |
| D | Progress, learned Y, size, colour | On | D vs C isolates alignment mode |
| E | Time, two three-value curves | On | E vs C tests whether added detail helps enough to justify a busier display |

For a separate test of compression alone, compare 3D and 4D trajectories offline with identical alignment, data splits and event masks. For ABX, compare one speaker’s “ba” and “pa” against a second speaker’s “ba”. Count an error when the second “ba” is closer to “pa”. Repeat with both targets and hold out each speaker in turn.

**Decision rule.** Set acceptable error and latency limits before evaluating held-out recordings. Keep one curve if it preserves sustained contrasts and learners can use it. If higher-dimensional scoring improves detection, retain it internally and test a second curve only if learners need the extra cue. If full WavLM features already fail, compare other layers and streaming windows before increasing display dimensions.

## Data and access

| Dataset | Coverage | Best use | Access |
|---|---|---|---|
| [UCLA Consonant-Vowel Tokens](https://www.seas.ucla.edu/spapl/cv.html) | 4 speakers, 18 consonants, 3 vowel contexts, 8 repetitions | Test consonant contrasts and repeatability | Archive links on page. Confirm reuse terms |
| [L2-ARCTIC](https://psi.engr.tamu.edu/l2-arctic-corpus/) | 24 speakers across 6 first languages, about 24 hours of read speech | Locate substitutions, deletions and additions | Registration, CC BY-NC 4.0 |
| [UW/NU Corpus 2.0](https://depts.washington.edu/phonlab/projects/uwnu.php) | 33 speakers, 22,460 recordings of Harvard sentences | Estimate acceptable variation across speakers | Request from [Richard Wright](mailto:rawright@uw.edu) |
| [Speechocean762](https://www.openslr.org/101/) | 5,000 sentences, 250 Mandarin-speaking learners of English, 5 raters | Compare model distances with expert scores | CC BY 4.0, about 520 MB |
| [Memphis Corpus of Deaf Speech](https://www.memphis.edu/csd/research/) | 11 hours of passages from deaf and hearing adults | Evaluate performance for the intended audience | Request from [Lisa Lucks Mendel](mailto:lmendel@memphis.edu) or [Monique Pousson](mailto:mpousson@memphis.edu) |
| [TIMIT](https://catalog.ldc.upenn.edu/products/LDC93S1) | 630 speakers, 6,300 sentences, 8 US dialect regions | Test phonetic discrimination with time-aligned labels | LDC license. Check UCSD access |
| [Speech Accent Archive](https://accent.gmu.edu/download/) | Speakers with varied language backgrounds reading one passage | Check sensitivity to accents | CC BY-NC-SA 4.0 |
| [LibriSpeech](https://www.openslr.org/12/) | 1,000 hours of read English | Expand training if the smaller datasets prove insufficient | CC BY 4.0. Obtain phone alignments separately |


Use UCLA for a pilot and verify the archive count. Its page reports 1,728 tokens but mentions 46 combinations, which would imply 1,472 at 32 tokens each. Use the [manually annotated L2-ARCTIC subset](https://psi.engr.tamu.edu/l2-arctic-corpus-docs/) for errors and inspect automatic UW/NU boundaries before building reference bands. For [Speechocean762](https://github.com/jimbozhang/speechocean762), evaluate scores 1 and 2 as acceptable in the first pass. Reserve Memphis for independent testing. Passage-level ratings cannot validate a particular checkpoint.

**First deliverable.** Record or source two accepted readings of “speak”, a slower reading and an attempt missing /p/. Overlay the traces in both modes and verify that slowing down and skipping a sound produce different feedback. The companion visualization uses simulated data to illustrate the interface.
