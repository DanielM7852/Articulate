# Self-recording guide (about 10 minutes)

ARCTIC answers "can each system tell S from SH in running speech, across speakers?" It cannot answer the feedback
questions, because it contains no held sounds and no slow S↔SH slides. These recordings fill that gap. They stay
on your machine: `data/` and all audio files are git-ignored.

## Setup

- A quiet room. Laptop or phone mic 20–30 cm from your mouth, the same position every take.
- Record **at least 3 takes**, ideally at different times of day. Take 1 calibrates; takes 2 and up are tested.
  With only one voice, results are a **personal smoke test**, not evidence about other speakers.

## Record

Guided, using ffmpeg's macOS capture (it prompts for each item and names the files for you):

```sh
ffmpeg -f avfoundation -list_devices true -i ""          # find your microphone's audio index
.venv/bin/python -m fricatives.selfrec record --speaker me --take 1 --device 0
.venv/bin/python -m fricatives.selfrec record --speaker me --take 2 --device 0
.venv/bin/python -m fricatives.selfrec record --speaker me --take 3 --device 0
```

Or record with any app and save mono WAVs as `data/self/<speaker>_t<take>_<item>.wav`. Items:

| item | what to do | seconds |
|---|---|---|
| `sustained_s` | steady "sssss" (as in *sip*) | 4 |
| `sustained_sh` | steady "shhhhh" (as in *ship*) | 4 |
| `glide_s_sh` | start on "sss", **slowly** slide the tongue back to "shh" over ~3 s | 5 |
| `glide_sh_s` | start on "shh", slowly slide forward to "sss" | 5 |
| `word_sip`, `word_ship`, `word_see`, `word_she`, `word_seat`, `word_sheet` | say the word once | 2.5 |
| `vowel_ah` | steady "aaah" | 3 |
| `silence` | stay silent | 3 |
| `noise` | a non-speech sound: rub fingers by the mic, type, rustle paper | 3 |

Leave about half a second of quiet before you start each item.

## Label, check, run

```sh
.venv/bin/python -m fricatives.selfrec label data/self          # -> data/self/manifest.csv
.venv/bin/python -m fricatives.selfrec check data/self/manifest.csv   # -> data/self/label_check.png: look at it
.venv/bin/python -m fricatives.run generalist --manifest data/self/manifest.csv --tag self
.venv/bin/python -m fricatives.run acoustic   --manifest data/self/manifest.csv --tag self
.venv/bin/python -m fricatives.run selftest   --manifest data/self/manifest.csv --tag self
.venv/bin/python -m fricatives.run evaluate   --manifest data/self/manifest.csv --tag self
```

The `selftest` step needs the ARCTIC run done first (population models are trained on all 7 ARCTIC speakers).
Results go to `studies/s_vs_sh/results/summary_self.json` (ignored by git): see `glides_sustained` for glide direction, repeatability across takes,
and jitter on held sounds.

**How the labels are made.** The S/SH/glide identity comes only from the prompt. Timing comes from loudness above
your take's noise floor, plus how much energy is in the hiss band. Neither depends on S vs SH, so the S/SH
comparison stays independent of the systems being tested. Two caveats:

- Coverage of the acoustic gate is optimistic on these recordings, because the boundaries were found with similar
  measures.
- For words, the end of the hiss is found automatically. Check `label_check.png` and fix any obvious misses in the
  CSV by hand.

An example of the resulting manifest is in [example_manifest.csv](example_manifest.csv).
