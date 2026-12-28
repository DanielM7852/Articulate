"""Self-recordings: a guided recorder, a labeler that turns a folder of takes into a manifest, and the fits used to
evaluate them.

File naming (if you record with another app): <speaker>_t<take>_<item>.wav, e.g. me_t1_sustained_s.wav, with <item>
one of ITEMS. Keep audio local: data/ is git-ignored.

How intervals are labeled: the *identity* of each interval (s, sh, glide direction, vowel, ...) comes only from the
prompt you were given. Only the *timing* is measured, from loudness relative to the take's own noise floor and from
the hiss share. Neither measure favours S over SH, so the S-vs-SH comparison stays independent of every system under
test. One caveat: the acoustic gate uses the same kind of measures, so its *coverage* on self-recordings is
optimistic by construction. Check boundaries by eye with `python -m fricatives.selfrec check`.
"""
from __future__ import annotations

import argparse
import re
import subprocess
import sys
import time
from pathlib import Path

import numpy as np

from . import acoustic as ac
from .audio import load_wav
from .manifest import Interval, save

# item -> (prompt shown, seconds, how to label)
ITEMS = {
    "sustained_s": ("Hold a steady 'sssss' (as in 'sip') for the whole time.", 4, "s"),
    "sustained_sh": ("Hold a steady 'shhhhh' (as in 'ship') for the whole time.", 4, "sh"),
    "glide_s_sh": ("Start on 'sss', then SLOWLY slide the tongue back to 'shh' over about 3 seconds.", 5, "glide_s_sh"),
    "glide_sh_s": ("Start on 'shh', then SLOWLY slide the tongue forward to 'sss' over about 3 seconds.", 5, "glide_sh_s"),
    "word_sip": ("Say 'sip' once, clearly.", 2.5, "word:s"),
    "word_ship": ("Say 'ship' once, clearly.", 2.5, "word:sh"),
    "word_see": ("Say 'see' once, clearly.", 2.5, "word:s"),
    "word_she": ("Say 'she' once, clearly.", 2.5, "word:sh"),
    "word_seat": ("Say 'seat' once, clearly.", 2.5, "word:s"),
    "word_sheet": ("Say 'sheet' once, clearly.", 2.5, "word:sh"),
    "vowel_ah": ("Hold a steady 'aaah' (as in 'father').", 3, "vowel"),
    "silence": ("Stay silent. Don't move.", 3, "silence"),
    "noise": ("Make a non-speech noise: rub your fingers near the mic, type, or rustle paper.", 3, "noise"),
}
NAME_RE = re.compile(r"^(?P<spk>[A-Za-z0-9-]+)_t(?P<take>\d+)_(?P<item>[a-z_]+)$")


def _active(x: np.ndarray, rel_db: float = 12.0) -> tuple[np.ndarray, dict]:
    """Frames louder than the take's noise floor (10th percentile level) + rel_db, cleaned into one main run."""
    f = ac.extract(x)
    if len(f["t"]) == 0:
        return np.zeros(0, bool), f
    floor = np.percentile(f["level_db"], 10)
    on = f["level_db"] >= floor + rel_db
    return on, f


def _longest_run(mask: np.ndarray) -> tuple[int, int] | None:
    best, i, n = None, 0, len(mask)
    while i < n:
        if mask[i]:
            j = i
            while j < n and mask[j]:
                j += 1
            if best is None or j - i > best[1] - best[0]:
                best = (i, j)
            i = j
        else:
            i += 1
    return best


def label_take(path: Path, spk: str, take: str, item: str) -> list[Interval]:
    x, _ = load_wav(path)
    dur = len(x) / 16000
    _, _, how = ITEMS[item]
    base = dict(speaker_id=spk, clip_id=f"{spk}_t{take}_{item}", wav_path=str(path.resolve()), prompt=item, take=take,
                source="self")
    if how in ("silence", "noise"):
        return [Interval(start_s=0.2, end_s=round(dur - 0.2, 3), label=how, **base)]
    on, f = _active(x)
    run = _longest_run(on)
    if run is None:
        raise ValueError(f"{path.name}: nothing louder than the noise floor; re-record")
    t0, t1 = f["t"][run[0]] - ac.WIN_MS / 1000, f["t"][run[1] - 1]
    if not how.startswith("word:"):
        return [Interval(start_s=round(t0, 3), end_s=round(t1, 3), label=how, **base)]
    # word: the hiss is the leading part of the active run where the hiss band dominates; the rest is the vowel
    # (and the final consonant, which is short and labeled with the vowel as 'vowel' here)
    hiss = f["fric_frac"][run[0]:run[1]] >= 0.6
    k = int(np.argmin(hiss)) if not hiss.all() else len(hiss)
    if k < 3:
        raise ValueError(f"{path.name}: no leading hiss found; re-record with a clearer initial S/SH")
    th = f["t"][run[0] + k - 1]
    return [Interval(start_s=round(t0, 3), end_s=round(th, 3), label=how.split(":")[1], **base),
            Interval(start_s=round(th, 3), end_s=round(t1, 3), label="vowel", **base)]


def label_dir(folder: Path) -> list[Interval]:
    rows, problems = [], []
    for p in sorted(folder.glob("*.wav")):
        m = NAME_RE.match(p.stem)
        if not m or m["item"] not in ITEMS:
            problems.append(f"{p.name}: name not <speaker>_t<take>_<item>.wav with a known item")
            continue
        try:
            rows += label_take(p, m["spk"], m["take"], m["item"])
        except ValueError as e:
            problems.append(str(e))
    for msg in problems:
        print("skip:", msg, file=sys.stderr)
    return rows


def record(out: Path, speaker: str, take: str, device: str) -> None:
    """Guided recording through ffmpeg's macOS capture (avfoundation). Mono 48 kHz WAV per item."""
    if not NAME_RE.match(f"{speaker}_t{take}_silence"):
        raise SystemExit("--speaker may use letters, digits and '-' only, and --take must be a number (e.g. 1)")
    out.mkdir(parents=True, exist_ok=True)
    print(f"Recording take {take} for '{speaker}' into {out}. Mic about 20-30 cm away, quiet room.\n")
    for item, (prompt, secs, _) in ITEMS.items():
        path = out / f"{speaker}_t{take}_{item}.wav"
        input(f"[{item}] {prompt}\n  Press Enter, wait for 'GO', then start. ({secs} s) ")
        print("  GO")
        cmd = ["ffmpeg", "-loglevel", "error", "-y", "-f", "avfoundation", "-i", f":{device}", "-t", str(secs + 0.5),
               "-ac", "1", "-ar", "48000", str(path)]
        subprocess.run(cmd, check=True)
        print("  saved", path.name)
        time.sleep(0.2)


def main() -> None:
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    sub = ap.add_subparsers(dest="cmd", required=True)
    r = sub.add_parser("record", help="guided recording of one take")
    r.add_argument("--speaker", required=True)
    r.add_argument("--take", required=True)
    r.add_argument("--out", type=Path, default=Path("data/self"))
    r.add_argument("--device", default="0", help="avfoundation audio device index (ffmpeg -f avfoundation -list_devices true -i '')")
    lb = sub.add_parser("label", help="build a manifest from a folder of takes")
    lb.add_argument("folder", type=Path)
    lb.add_argument("--out", type=Path)
    ck = sub.add_parser("check", help="plot each take with its labeled intervals for a visual check")
    ck.add_argument("manifest", type=Path)
    a = ap.parse_args()
    if a.cmd == "record":
        record(a.out, a.speaker, a.take, a.device)
    elif a.cmd == "label":
        rows = label_dir(a.folder)
        out = a.out or a.folder / "manifest.csv"
        save(rows, out)
        print(f"{len(rows)} intervals from {len({r.clip_id for r in rows})} clips -> {out}")
    elif a.cmd == "check":
        _check_plot(a.manifest)


def _check_plot(path: Path) -> None:
    import matplotlib
    matplotlib.use("Agg")
    import matplotlib.pyplot as plt

    from .manifest import by_clip, load
    clips = by_clip(load(path))
    fig, axes = plt.subplots(len(clips), 1, figsize=(10, 1.3 * len(clips)), squeeze=False)
    for ax, (cid, ivs) in zip(axes[:, 0], clips.items()):
        x, _ = load_wav(ivs[0].wav_path)
        ax.specgram(x, NFFT=400, Fs=16000, noverlap=240, cmap="Greys", vmin=-120)
        for r in ivs:
            ax.axvspan(r.start_s, r.end_s, color="#257de0", alpha=0.15)
            ax.text(r.start_s, 7000, r.label, fontsize=7)
        ax.set_ylabel(cid, rotation=0, ha="right", fontsize=7)
        ax.set_yticks([])
    out = path.with_name("label_check.png")
    fig.savefig(out, dpi=90, bbox_inches="tight")
    print("wrote", out)


if __name__ == "__main__":
    main()
