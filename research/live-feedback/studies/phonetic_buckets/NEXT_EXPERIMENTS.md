# Next experiments, smallest first

None of these has been started. Each one says what it needs:

- **Existing data:** runs on the ARCTIC caches and WAVs already here, CPU only.
- **Recordings:** needs new self-recordings by consenting team members (no participants).
- **Generalist rerun:** needs the recognizer to be run again, which this study was not allowed to do.
- **Participants:** needs deaf or hard-of-hearing participants, ethics review and consent. **Do not start.**

Each line says what result would change the report.

| # | Experiment | Needs | Size | What it settles |
|---|---|---|---|---|
| 1 | **Provisional-glyph agreement.** Build an a-priori manner gate from the cheap cues (silence, hiss share, periodicity, F1). Measure how often a glyph drawn at 40–65 ms would later be overturned by the router, per bucket. | existing data | ~1 h | Whether "draw now, confirm later" restyles rarely (fine) or constantly (confusing). If over ~10% are overturned, the replay-only design wins. |
| 2 | **Prompt-as-route latency.** For each bucket, assume the prompt names the target. Measure the time to the first frame where the target's cue is valid, as section 2 of the S/SH report did for S/SH. | existing data | ~1 h | Gives every card a fast-trace latency to set against the router's 142–195 ms. |
| 3 | **Better voicing cue.** Add VOT (burst to voicing onset) and the preceding vowel's duration [L14, L15] to periodicity. Report within vs pooled separability and the transfer index per manner. | existing data | ~2 h | Whether the shared voicing channel needs more than one cue. Periodicity gives 0.83 within. |
| 4 | **Stop-place and nasal-place cues from the literature.** Blumstein–Stevens burst-shape templates [L18] and murmur-to-release band-energy change [L24], instead of one centroid. | existing data | ~2 h | Whether t/k and n/ng could ever be *drawn*, or should stay router-only. |
| 5 | **Synthetic vowel errors against real normalization candidates.** Apply squeeze and F2-backing to ARCTIC vowels and pass them through Articulate's "uh + group" sizing, not just the ideal transforms tested here. | existing data | ~2 h | How much of a squeezed vowel space each shipped sizing method keeps visible. Feeds the open normalization decision. |
| 6 | **Forced-alignment boundaries for the replay ribbon.** Use Articulate's `/v1/phones/score` CTC alignment to time glyph boundaries, and compare with ARCTIC's labels. | generalist rerun | ~1 h GPU | Whether the replay can get its glyph widths from the router. CTC greedy spikes have no durations. |
| 7 | **Self-recorded held and deliberately wrong sounds, all buckets.** Extend docs/RECORDING_GUIDE.md: held m/n/ŋ; slow w→ee, r→ah, l→ah glides; s→z voicing on/off; released vs unreleased final t; flapped "water"; deliberate errors (devoiced z, nasalized vowels, k fronted to t, w for r, centralised vowels). | recordings (1–3 team members, ~30 min) | half a day | Whether each drawn cue *moves the right way* for deliberate errors, and how much it jitters on held sounds. ARCTIC has neither. |
| 8 | **Multi-device check for the relative cues.** Record the same session on 2–3 devices at once and check that relative level, periodicity and F1 murmur agree across devices. | recordings | combine with #7 | Whether the cues that transfer across speakers here also transfer across microphones. |
| 9 | **Channel load and provisional display with deaf users.** Compare one live channel vs one channel + voicing vs the full ribbon, and replay vs live, on comprehension and speech change. | **participants (do not start)** | study | The real answers to "how many channels" and "does confirm-later confuse". Needs ethics review. |
| 10 | **Clinician and listener ground truth.** Clinicians mark anchor productions and dialect targets; independent listeners rate intelligibility. | **participants (do not start)** | study | Who decides "correct", and whether any drawn cue tracks what listeners hear. |

**Smallest useful next step:** #1 and #2 together, about 2 hours of CPU on data already here. They decide whether the
live lane can show a provisional glyph at all.
