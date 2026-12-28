"""Natural speech checks on the FSDD words excluded from the edited sweeps."""

import argparse
import csv
import hashlib
import io
import json
import zipfile
from collections import Counter
from pathlib import Path

import numpy as np
import soundfile as sf
from scipy.signal import resample_poly

from digit_audio import DIGEST
from feature_probe import pitch_track, rms
from pilot import DATA, LAYER, RATE, sha256

TASKS = ("within", "takes")
CUES = ("pitch", "level")
WORDS = (0, 3, 4, 5, 6, 7, 8, 9)
PROBES = {"pitch": [739, 713], "level": [945, 60, 678]}
CACHE = DATA / "natural-correlations"


def observations(x, seconds, frames):
    """Frame-centred voiced samples plus one 80 ms summary per utterance."""
    t, hz = pitch_track(x)
    if len(t) == 0 or len(seconds) < 5:
        return "short"
    # Look up the nearest 5 ms Praat sample. Keep out-of-range edges unvoiced.
    indices = np.rint((seconds - t[0]) / 0.005).astype(int)
    track = hz[indices.clip(0, len(hz) - 1)]
    ok = (indices >= 0) & (indices < len(hz)) & (track > 0)
    if ok.sum() < 5:
        return "fewer than five voiced frames"
    starts, stops = np.flatnonzero(np.diff(np.r_[False, hz > 0, False])).reshape(-1, 2).T
    longest = np.argmax(stops - starts)
    center = (t[starts[longest]] + t[stops[longest] - 1]) / 2
    first = int(np.clip(round((center * RATE - 199.5) / 320 - 1.5), 0, len(seconds) - 4))
    a = first * 320 + 40
    window = hz[(t >= a / RATE) & (t < (a + 1280) / RATE) & (hz > 0)]
    if len(window) < 10:
        return "fewer than ten pitch measurements in window"
    base = rms(x)
    # 25 ms RMS windows match the feature extractor's convolution geometry.
    energy = np.array([rms(x[i * 320 : i * 320 + 400]) for i in np.flatnonzero(ok)])
    middle = rms(x[a : a + 1280])
    if np.any(energy <= 0) or middle <= 0:
        return "zero RMS"
    acoustic = np.column_stack([12 * np.log2(track[ok]), 20 * np.log10(energy / base)])
    summary = np.array([[12 * np.log2(np.median(window)), 20 * np.log10(middle / base)]])
    return acoustic, frames[ok], summary, frames[first : first + 4].mean(axis=0, dtype=float)[None, :]


def collect():
    archive = DATA / "fsdd-1.0.10.zip"
    manifest = json.loads((DATA / "digits/manifest.json").read_text())
    if sha256(archive) != DIGEST or manifest["archive_sha256"] != DIGEST:
        raise ValueError("Expected the pinned digit release")
    spec = manifest["model"]
    if (spec["checkpoint"], spec["layer"], spec["width"], spec["sample_rate"]) != (
        "microsoft/wavlm-large",
        LAYER,
        1024,
        RATE,
    ):
        raise ValueError("Unexpected speech features")
    root = DATA / "digits/frames" / spec["cache_key"]
    groups = []
    skipped = {}
    with zipfile.ZipFile(archive) as z:
        paths = {Path(n).stem: n for n in z.namelist() if n.endswith(".wav")}
        for row in manifest["rows"]:
            name = row["id"]
            if row["digit"] not in WORDS:
                continue
            x, rate = sf.read(io.BytesIO(z.read(paths[name])), dtype="float32")
            if rate != 8000 or x.ndim != 1:
                raise ValueError("Expected mono 8 kHz digits")
            x = resample_poly(x, 2, 1).astype("<f4")
            key = hashlib.sha256(x.tobytes()).hexdigest()
            if key != row["sha256"] or name != f"{row['digit']}_{row['speaker']}_{row['take']}":
                raise ValueError("Incorrect recording for manifest entry")
            with np.load(root / (key + ".npz")) as data:
                seconds, frames = data["seconds"], data["frames"]
            expected = 1 + (len(x) - 400) // 320
            if frames.shape != (expected, 1024) or not np.allclose(
                seconds, (np.arange(expected) * 320 + 199.5) / RATE
            ):
                raise ValueError("Unexpected feature geometry")
            rec = observations(x, seconds, frames)
            if isinstance(rec, str):
                skipped[name] = rec
            else:
                groups.append((name, *rec))
    speakers = sorted({g[0].split("_")[1] for g in groups})
    expected = {f"{d}_{s}_{t}" for s in speakers for d in WORDS for t in range(11)}
    if (
        len(expected) != 528
        or len(groups) + len(skipped) != 528
        or expected != {g[0] for g in groups} | set(skipped)
    ):
        raise ValueError("Incomplete speaker/word grid")
    CACHE.mkdir(exist_ok=True, parents=True)
    names, x, y, a, b = zip(*groups)
    np.savez(
        CACHE / "observations.npz",
        names=names,
        lengths=[len(v) for v in x],
        within_x=np.vstack(x),
        within_y=np.vstack(y),
        takes_x=np.vstack(a),
        takes_y=np.vstack(b),
    )
    (CACHE / "exclusions.json").write_text(json.dumps(skipped, indent=2))
    print(len(groups), "recordings", sum(map(len, x)), "frames", Counter(skipped.values()))
    print(Counter(n.split("_")[1] for n in names))


def analyze():
    from correlation_stats import correlations, exact_signflip

    with np.load(CACHE / "observations.npz") as data:
        names = data["names"]
        speakers = np.array([n.split("_")[1] for n in names])
        words = np.array([n.split("_")[0] for n in names])
        ids = np.unique(speakers)
        print(
            "usable per speaker per digit",
            [[np.sum((speakers == s) & (words == str(d))) for d in WORDS] for s in ids],
        )
        results = []
        for key in TASKS:
            x, y = data[key + "_x"], data[key + "_y"]
            if key == "within":
                group = np.repeat(names, data["lengths"])
                voice = np.repeat(speakers, data["lengths"])
            else:
                group, voice = words, speakers
            results.append([correlations(x[voice == s], y[voice == s], group[voice == s]) for s in ids])
        counts = [(s, int(np.sum(speakers == s)), int(data["lengths"][speakers == s].sum())) for s in ids]
    estimates = {
        k: np.array([[item[k] for item in task] for task in results]).transpose(1, 0, 2, 3)
        for k in ("pearson", "spearman", "partial")
    }
    p = estimates["partial"]
    raw, adjusted = exact_signflip(p.reshape(len(ids), -1))
    raw, adjusted = raw.reshape(p.shape[1:]), adjusted.reshape(p.shape[1:])
    rows = []
    for t, task in enumerate(TASKS):
        for j, cue in enumerate(CUES):
            effects = p[:, t, j]
            avg = effects.mean(0)
            print(task, cue, "p<=.05", np.sum(adjusted[t, j] <= 0.05))
            for rank, d in enumerate(np.argsort(-abs(avg), kind="stable")):
                r = effects[:, d]
                row = dict(
                    task=task,
                    cue=cue,
                    index=int(d),
                    pearson=estimates["pearson"][:, t, j, d].mean(),
                    spearman=estimates["spearman"][:, t, j, d].mean(),
                    partial=avg[d],
                    sign_agreement=int((np.sign(r) == np.sign(avg[d])).sum()),
                    p=raw[t, j, d],
                    p_adjusted=adjusted[t, j, d],
                    **dict(zip(ids, r, strict=True)),
                )
                rows.append(row)
                if d in PROBES[cue] or rank < 3:
                    print(
                        d,
                        np.round([row["pearson"], row["spearman"], avg[d], row["p"], row["p_adjusted"]], 4),
                        np.round(r, 3),
                    )
    return rows, counts


def distance_share():
    """How much of pooled within-clip squared distance comes from 35 and 510?"""
    with np.load(CACHE / "observations.npz") as data:
        y = data["within_y"].astype(float)
        names, lengths = data["names"], data["lengths"]
    voice = np.repeat([n.split("_")[1] for n in names], lengths)
    centered = y.copy()
    for block in np.split(centered, np.cumsum(lengths)[:-1]):
        block -= block.mean(axis=0)
    for s in np.unique(voice):
        square = (centered[voice == s] ** 2).sum(axis=0)
        scaled = square / y[voice != s].var(axis=0)
        yield s, square[[35, 510]].sum() / square.sum(), scaled[[35, 510]].sum() / scaled.sum()


def export(out):
    rows, counts = analyze()
    out.mkdir(exist_ok=True, parents=True)
    with (out / "Natural-correlations.csv").open("w", newline="") as f:
        writer = csv.DictWriter(f, fieldnames=list(rows[0]))
        writer.writeheader()
        writer.writerows(rows)
    with (out / "Natural-speakers.csv").open("w", newline="") as f:
        writer = csv.writer(f)
        writer.writerow(["speaker", "included", "voiced_frames", "raw_share", "standardized_share"])
        for (s, n, t), (speaker, raw, scaled) in zip(counts, distance_share(), strict=True):
            assert speaker == s
            writer.writerow([s, n, t, raw, scaled])
    for r in rows:
        if r["p_adjusted"] <= 0.05:
            print(r["task"], r["cue"], r["index"], round(r["partial"], 4), r["p_adjusted"])


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--output", type=Path, default=CACHE)
    args = parser.parse_args()
    collect()
    export(args.output)
