# Glossary

Project terms first, then speech terms. Longer explanations are in [CONCEPTS.md](CONCEPTS.md).

## Words that mean different things in the two research folders

| Word | In `live-feedback` | In `trajectory` | Say instead |
|---|---|---|---|
| Recognizer | The app's pretrained phone recognizer, KoelLabs/xlsr-english-01 | A recognizer trained in that study on WavLM features | "KoelLabs recognizer" or "WavLM-CTC recognizer" |
| Calibration | Adjusting a display to one person | Mapping model outputs to expert grades | "Personal calibration" or "grade calibration" |
| Specialist | A small classifier for one contrast (S vs SH; k, p, t) | One learned projection per sound family | "Contrast classifier" or "family projection" |
| Delay | From the labeled start of a sound to an answer | From the centre of a frame to that frame's path point | Always name the start and end points |
| Height | Where the hiss sits in frequency | A learned value with no fixed phonetic meaning | "Hiss height" or "learned height" |
| Band | A usual range for a sound's position | The spread of accepted reference readings along a path | "Usual range" or "reference band" |
| Error | A wrong label or a mispronunciation | Often distance between paths, or grade error | Name the quantity |

## Project terms

| Term | Meaning | Also called |
|---|---|---|
| Recognizer | The pretrained model that names speech sounds | *Generalist* in the S/SH study and code; *router* in the category and stop studies |
| Route | Decide which sound is happening | |
| Draw | Show a measurement as it happens | |
| Category | A family of sounds with a similar way of making them | *Bucket* |
| Provisional mark | A mark shown before its identity is settled | |
| Committed answer | An answer that later audio can no longer change | *Confirmed* |
| Best-case delay | Delay that credits a settled answer to the first moment it could have been given | |
| Live replay | A recording fed through the live audio path in small chunks | |
| Hiss gate | The rule that decides whether a frame has enough hiss to judge | |
| Centroid | The average frequency of a sound's energy. For hiss, high for S and lower for SH | |
| Calibrated rule | The centroid judged against a person's own typical S and SH | *rule_cal* |
| Gap | The distance between one person's typical S and typical SH | |
| Pair display | A learner's S tries and SH tries shown side by side | |
| Alike / different / swapped | The three verdicts on a set of S and SH tries, from how often S is higher | |
| Target-free | Using only sounds other than the one being taught | |
| Strict split | Test speaker and test sentences both unseen in training | |
| Prompted | The exercise has told the system which kind of sound is due | |
| Expected sound | What the prompt or dictionary says | |
| Produced sound | What the speaker actually said | |

## Speech and measurement terms

| Term | Meaning |
|---|---|
| Abstention | declining to answer when unsure |
| Affine transform | shift and rescale, `y = (x − m)/g` |
| Aliasing | frequencies above Nyquist folding back as false lower ones |
| Antiformant | a frequency where a side cavity (e.g. the mouth during a nasal) cancels energy |
| Approximant | a consonant with a narrowing too wide to make hiss (w, y, r, l) |
| Assimilation | a sound becoming like its neighbour (/s/ → [ʃ] in "this shop") |
| Balanced accuracy | accuracy per class, averaged |
| CI | cochlear implant: an electrode array that stimulates the auditory nerve |
| CMN | cepstral mean normalization: subtracting a long-term average to remove channel colouring |
| Coarticulation | overlap of neighbouring sounds' articulation |
| Coverage | share of real events that get an answer |
| CTC | connectionist temporal classification: a sequence training objective that produces spiky outputs |
| dBFS | decibels relative to digital full scale |
| Detection | deciding whether an event happened |
| Diphthong | a vowel that glides between two positions |
| Enrolment | a setup recording used to calibrate to a person |
| EPG | electropalatography: a sensor plate showing tongue–palate contact |
| False marks per minute | answers given where there was no event |
| FFT | fast Fourier transform |
| Flap | a single quick tongue tap, [ɾ] |
| Forced alignment | automatically timing a known transcript's phones in audio |
| Formant | a vocal-tract resonance (F1, F2, F3…) |
| Fricative / sibilant | hissy consonant / the loud, high-pitched hissy ones (s, ʃ, z, ʒ) |
| Front cavity | the space between the narrowest gap and the lips |
| Gate | rule deciding "classify" vs "unknown" |
| Glottal stop | a closure of the vocal folds, [ʔ] |
| GOP | goodness of pronunciation, a score from recognizer probabilities |
| IPA | International Phonetic Alphabet |
| Look-ahead | audio used from after the instant being judged |
| LPC | linear predictive coding, autoregression used for formant estimation |
| LTAS | long-term average spectrum |
| Manner / place / voicing | how, where and whether-buzzing: the three consonant features |
| Murmur | the steady hum of a nasal consonant |
| Nyquist limit | half the sampling rate, the highest frequency that can be represented |
| Operating point | one threshold setting and the coverage, accuracy and false rate it gives |
| Periodicity | how regularly a waveform repeats; high for voiced sound |
| Phoneme | a sound category that distinguishes words |
| Postalveolar / alveolar | just behind / at the ridge behind the upper teeth |
| Prelingual / postlingual | deafened before / after learning language |
| Rise time | how fast the hiss amplitude rises at the start of a fricative or affricate |
| Spectrogram | spectra over time: time × frequency × energy |
| Text leakage | test sentences reaching training through other speakers |
| Viseme | a group of sounds that look the same on the face |
| Voicing | vocal-fold vibration |
| VOT | voice-onset time: release to voicing |
| VTL / VTLN | vocal-tract length / vocal-tract length normalization |
