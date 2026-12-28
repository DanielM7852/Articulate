"""Build a manifest from CMU ARCTIC (festvox.org/cmu_arctic, free for any use; see each speaker's COPYING).

Caveats, repeated in the findings:
  * Labels are the *dictionary* pronunciation of each prompt, time-aligned automatically by CMU Sphinx/EHMM. Nobody
    checked what each speaker actually said, and boundaries can be off by a frame or two. An 's' before 'sh'
    ("this shop") may really be pronounced as ʃ.
  * Read, studio-quality speech from 7 adult speakers (4 US, 1 Canadian, 1 Scottish, 1 Indian English; 5 men,
    2 women). It contains no sustained sounds, no glides and no atypical speech.
"""
from __future__ import annotations

import random
from pathlib import Path

from .manifest import Interval

SPEAKERS = ("bdl", "slt", "clb", "rms", "jmk", "awb", "ksp")
SPEAKER_INFO = {
    "bdl": "US English, male", "slt": "US English, female", "clb": "US English, female", "rms": "US English, male",
    "jmk": "Canadian English, male", "awb": "Scottish English, male", "ksp": "Indian English, male",
}
PHONE_CLASS = {
    "s": "s", "sh": "sh", "z": "voiced_sib", "zh": "voiced_sib", "ch": "affricate", "jh": "affricate",
    "f": "nonsib_fric", "v": "nonsib_fric", "th": "nonsib_fric", "dh": "nonsib_fric", "hh": "nonsib_fric",
    "m": "nasal", "n": "nasal", "ng": "nasal", "l": "approximant", "r": "approximant", "w": "approximant",
    "y": "approximant", "p": "stop", "b": "stop", "t": "stop", "d": "stop", "k": "stop", "g": "stop",
    "pau": "silence", "h#": "silence", "ssil": "silence",
}
VOWELS = {"aa", "ae", "ah", "ao", "aw", "ax", "axr", "ay", "eh", "er", "ey", "ih", "iy", "ow", "oy", "uh", "uw"}


def read_lab(path: Path) -> list[tuple[float, float, str]]:
    """Festival .lab: header, '#', then 'end_time colour phone' lines. Returns (start, end, phone)."""
    body = path.read_text().split("#", 1)[1]
    out, prev = [], 0.0
    for line in body.splitlines():
        p = line.split()
        if len(p) == 3:
            end = float(p[0])
            if end > prev:
                out.append((prev, end, p[2]))
            prev = end
    return out


def phone_label(ph: str) -> str:
    return "vowel" if ph in VOWELS else PHONE_CLASS.get(ph, "silence")


def build(root: Path, speakers=SPEAKERS, s_only_per_speaker: int = 150, seed: int = 0) -> list[Interval]:
    """Every clip that contains 'sh' (they are rarer) plus a fixed random sample of clips with 's' but no 'sh'.
    All intervals of each chosen clip go into the manifest so whole-clip activation can be measured."""
    rng = random.Random(seed)
    rows: list[Interval] = []
    for spk in speakers:
        d = root / f"cmu_us_{spk}_arctic"
        labs = sorted((d / "lab").glob("*.lab"))
        parsed = {p.stem: read_lab(p) for p in labs if (d / "wav" / f"{p.stem}.wav").exists()}
        with_sh = [k for k, v in parsed.items() if any(ph == "sh" for _, _, ph in v)]
        s_only = [k for k, v in parsed.items() if k not in with_sh and any(ph == "s" for _, _, ph in v)]
        chosen = sorted(with_sh + rng.sample(s_only, min(s_only_per_speaker, len(s_only))))
        for utt in chosen:
            for a, b, ph in parsed[utt]:
                rows.append(Interval(
                    speaker_id=spk, clip_id=f"{spk}_{utt}", wav_path=str((d / "wav" / f"{utt}.wav").resolve()),
                    start_s=round(a, 4), end_s=round(b, 4), label=phone_label(ph), prompt=ph, source="arctic",
                ))
    return rows
