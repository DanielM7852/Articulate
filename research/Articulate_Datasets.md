# Articulate | Speech datasets and experiment plan

Articulate turns a reference pronunciation into a path that a learner can follow with a voice-controlled cursor. A shared encoder maps WavLM layer 9 frames to position, size and colour. The model learns which speech features drive each visual property.

**Start with UCLA for a controlled consonant test and L2-ARCTIC for real pronunciation errors.** The first question is whether a four-dimensional trajectory keeps “ba” closer to another speaker’s “ba” than to “pa”. The next question is whether seeing that difference helps someone adjust their speech.

## Dataset shortlist

Each dataset name links to its access page. Sizes are provider reports. This guide does not include audio or verify individual downloads.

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

## Experiment 1 — Can four dimensions preserve consonants?

1. **Inventory the UCLA files.** The page reports 1,728 recordings but also lists 46 combinations. At 32 recordings per combination, that would yield 1,472. Count the actual files by speaker, consonant, vowel and repetition. Decode the raw audio as headerless 16 kHz big-endian signed 16-bit samples.
2. **Hold out one speaker at a time.** Fit normalization, PCA and learned encoders on the other three speakers. Rotate through all four speakers and report each result. Four speakers make this a pilot.
3. **Cache frame sequences.** Preserve timestamps and the actual feature width returned by the WavLM checkpoint. Averaging a syllable into one vector can hide a short consonant release.
4. **Compare representations.** Keep uncompressed layer 9 as the baseline. Compare PCA, a reconstruction autoencoder and a contrastive encoder at 2, 3, 4, 5, 8, 16 and 32 dimensions. Use the same recordings and alignment settings for each.
5. **Run a cross-speaker ABX test.** Take A = “ba” and B = “pa” from one speaker. Take X = “ba” from the held-out speaker. Count an error if X is closer to B than A, and half an error for ties. Repeat with X = “pa”. Use path-length-normalized dynamic time warping (DTW) distance. See the [ZeroSpeech ABX protocol](https://zerospeech.com/tasks/task_1/metrics/).
6. **Report results by contrast.** Include /p–b/, /t–d/, /k–g/, /s–ʃ/, /s–θ/ and /f–v/ where available. Compare distances across repetitions of the same syllable with distances across contrasting syllables.

**Decision rule.** Plot ABX error against dimensions. Set an acceptable loss relative to the full representation before comparing models. If 4D loses key contrasts that 8D retains, test a higher-dimensional scoring model with a learned 4D display. If the full representation also struggles, compare WavLM layers and streaming context before increasing the bottleneck.

## Experiment 2 — Does the cursor depart from the path at the right moment?

### Learn from L2-ARCTIC

The [annotation guide](https://psi.engr.tamu.edu/l2-arctic-corpus-docs/) describes the phone and word boundaries. Roughly 150 utterances per speaker have manual annotations, including 100 shared sentences. Start with this subset.

- Match correctly produced sounds across speakers in similar phonetic contexts.
- Use an annotated substitution as a difficult negative example. The prompt alone cannot establish what sound the speaker produced.
- Train the encoder to put matching segments closer together than substitutions. Keep speakers disjoint across training, validation and testing.
- Test whether local distance peaks overlap annotated errors. Report substitutions, deletions and additions separately. Check that alignment cannot skip a missing consonant without penalty.

### Build a reference corridor with UW/NU

Use several acceptable readings of the same sentence. The two groups read 720 and 620 sentences respectively. Select shared prompts and inspect the automatically generated TextGrids around short consonants. Exclude flagged reading errors from reference examples.

Align the readings and choose the recording with the lowest average distance to the others as the reference. Estimate a tolerance band from the spread of aligned distances at each point. Keep the learner being scored out of that calculation.

## Experiment 3 — Does visual distance agree with listeners?

- **Speechocean762.** The [scoring guide](https://github.com/jimbozhang/speechocean762) assigns 2 for correct, 1 for correct with a strong accent and 0 for incorrect or missing. Compare 0 against 1–2 first. Report false alarms separately for 1 and 2. Obtain timing alignments before comparing individual segments.
- **Memphis.** Reserve the recordings for an independent evaluation. Check for systematic differences in tracking failures and agreement with intelligibility ratings. The [corpus paper](https://digitalcommons.memphis.edu/facpubs/15338/) describes the speakers and recordings. Passage-level intelligibility ratings cannot establish which individual consonant was produced incorrectly.
- **Speech Accent Archive.** Compare false alarms on acceptable variants of the shared passage. A difference from one reference speaker may reflect a valid pronunciation.

## Experiment 4 — Can learners use the feedback?

Recruit deaf and hard-of-hearing participants for a consent-based pilot. Compare practice with and without the cursor, counterbalance the order and use independent listeners to rate recordings without seeing the condition.

| Exercise | Measure |
|---|---|
| Sustain a vowel for five seconds | Cursor jitter and delay |
| Gradually shift from /s/ toward /ʃ/ | Continuity and repeatability of movement |
| Repeat a syllable ten times | Variation across attempts |
| Say the same word at different speeds | Tracking failures and skipped sounds |
| Practise a word, then repeat it without feedback | Retention of pronunciation improvements |
| Try an unfamiliar word with the same contrast | Transfer beyond the training examples |

Replay recordings through the live pipeline using only the audio available at each moment. Measure microphone-to-display latency and compare live paths with offline paths. A lower tracking error alone cannot establish that pronunciation improved.

## First tasks

- [ ] Request access to L2-ARCTIC, UW/NU and Memphis. Record usage and redistribution terms.
- [ ] Verify UCLA archive contents and build a manifest with speaker, prompt, repetition, audio path and annotation source.
- [ ] Cache WavLM features and record checkpoint, layer, sample rate, frame timestamps and lookahead.
- [ ] Produce the ABX error plot and a per-consonant results table.
- [ ] Overlay two acceptable readings and one annotated substitution on the same timeline.
- [ ] Test live tracking before adding more visual dimensions.
