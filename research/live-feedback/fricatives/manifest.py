"""The manifest: one row per labeled time interval in a recording.

Columns (CSV):
  speaker_id  who spoke (splits are made by speaker, never by row)
  clip_id     one recording; all of a clip's windows stay on the same side of every split
  wav_path    path to the WAV, absolute or relative to the manifest file
  start_s     interval start, seconds from the start of the WAV
  end_s       interval end, seconds
  label       one of LABELS below
  prompt      optional, e.g. "sip" or "sustained s"
  take        optional take number, used to hold out whole takes when there is only one speaker
  source      optional, e.g. "arctic" or "self"

Labels:
  s, sh                    the two target sounds (controlled comparison)
  glide_s_sh, glide_sh_s   a slow, continuous move from one to the other (feedback direction tests)
  voiced_sib               z, ʒ (same tongue positions as s, ʃ but voiced)
  affricate                tʃ, dʒ (contain a ʃ-like release)
  nonsib_fric              f, v, θ, ð, h (hiss-like but not sibilant)
  vowel, nasal, approximant, stop
  silence, noise           no speech; noise = a non-speech sound (fan, keyboard, rustle)
"""
from __future__ import annotations

import csv
from dataclasses import asdict, dataclass, fields
from pathlib import Path

TARGETS = ("s", "sh")
GLIDES = ("glide_s_sh", "glide_sh_s")
LABELS = TARGETS + GLIDES + (
    "voiced_sib", "affricate", "nonsib_fric", "vowel", "nasal", "approximant", "stop", "silence", "noise",
)


@dataclass(frozen=True)
class Interval:
    speaker_id: str
    clip_id: str
    wav_path: str
    start_s: float
    end_s: float
    label: str
    prompt: str = ""
    take: str = ""
    source: str = ""

    @property
    def dur_s(self) -> float:
        return self.end_s - self.start_s


def validate(rows: list[Interval]) -> None:
    clip_speaker: dict[str, str] = {}
    for i, r in enumerate(rows):
        where = f"row {i + 2} ({r.clip_id})"
        if r.label not in LABELS:
            raise ValueError(f"{where}: unknown label {r.label!r}; expected one of {LABELS}")
        if not (0 <= r.start_s < r.end_s):
            raise ValueError(f"{where}: need 0 <= start_s < end_s, got {r.start_s}..{r.end_s}")
        if clip_speaker.setdefault(r.clip_id, r.speaker_id) != r.speaker_id:
            raise ValueError(f"{where}: clip {r.clip_id} appears under two speakers")


def load(path: str | Path) -> list[Interval]:
    path = Path(path)
    with path.open(newline="", encoding="utf-8") as f:
        rows = []
        for d in csv.DictReader(f):
            wav = Path(d["wav_path"])
            if not wav.is_absolute():
                wav = (path.parent / wav).resolve()
            rows.append(Interval(
                speaker_id=d["speaker_id"], clip_id=d["clip_id"], wav_path=str(wav),
                start_s=float(d["start_s"]), end_s=float(d["end_s"]), label=d["label"].strip(),
                prompt=d.get("prompt", "") or "", take=d.get("take", "") or "", source=d.get("source", "") or "",
            ))
    validate(rows)
    return rows


def save(rows: list[Interval], path: str | Path) -> None:
    path = Path(path)
    path.parent.mkdir(parents=True, exist_ok=True)
    names = [f.name for f in fields(Interval)]
    with path.open("w", newline="", encoding="utf-8") as f:
        w = csv.DictWriter(f, fieldnames=names)
        w.writeheader()
        for r in rows:
            w.writerow(asdict(r))


def by_clip(rows: list[Interval]) -> dict[str, list[Interval]]:
    out: dict[str, list[Interval]] = {}
    for r in rows:
        out.setdefault(r.clip_id, []).append(r)
    for v in out.values():
        v.sort(key=lambda r: r.start_s)
    return out


def label_at(intervals: list[Interval], t: float) -> str:
    """Label of the interval containing time t, or '' when t falls in an unlabeled gap."""
    for r in intervals:
        if r.start_s <= t < r.end_s:
            return r.label
    return ""
