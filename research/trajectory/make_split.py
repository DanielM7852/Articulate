"""Prepare a small repeat-held-out pilot. The raw recordings stay local."""

import hashlib
import json
from pathlib import Path

import numpy as np
from sklearn.decomposition import PCA

from abx import dtw

DATA = Path(__file__).resolve().parents[2] / ".data/trajectory"


def project(clips, ntrain, dims):
    train = np.concatenate(clips[:ntrain]).astype(np.float64)
    scale = train.std(0)
    scale[scale == 0] = 1
    mean = train.mean(0)
    train = (train - mean) / scale
    all_frames = (np.concatenate(clips) - mean) / scale
    result = {1024: all_frames.astype(np.float32)}
    for dim in dims:
        model = PCA(dim, svd_solver="randomized", random_state=0).fit(train)
        scores = model.transform(all_frames)
        rms = np.sqrt(np.mean(scores[: len(train)] ** 2))
        result[dim] = (scores / max(rms, 1e-8)).astype(np.float32)
    return result


def recordings(root):
    run = json.loads((root / "cvc/results.json").read_text())
    manifest = root / "cvc/manifest.json"
    if hashlib.sha256(manifest.read_bytes()).hexdigest() != run["source"]["manifest_sha256"]:
        raise ValueError("Mismatched manifest")
    rows = {r["id"]: r for r in json.loads(manifest.read_text())}
    selected = [rows[k] for k in run["ids"]]
    if len(set(r["samples_sha256"] for r in selected)) != 40:
        raise ValueError("Expected 40 distinct recordings")
    groups = {}
    for r in selected:
        key = (
            ["female", "male"].index(r["speaker"]),
            ["fast", "slow"].index(r["speed"]),
            ["puk", "tuk"].index(r["prompt"]),
        )
        groups.setdefault(key, []).append(r)
    if len(groups) != 8 or any(len(cell) != 5 for cell in groups.values()):
        raise ValueError("Expected eight balanced cells")
    # Order the first three takes of each cell before all unseen takes.
    ordered = []
    for start, stop in [(0, 3), (3, 5)]:
        for k in sorted(groups):
            ordered.extend(sorted(groups[k], key=lambda r: r["repetition"])[start:stop])
    clips = []
    for row in ordered:
        with np.load(
            root / "frames" / run["model"]["cache_key"] / (row["sha256"] + ".npz"), allow_pickle=False
        ) as f:
            clips.append(f["frames"])
    return run, ordered, clips


def prepare(root):
    run, ordered, clips = recordings(root)
    out = root / "repeat"
    out.mkdir(exist_ok=True)
    (out / "split.json").write_text(
        json.dumps(
            dict(
                train=[r["id"] for r in ordered[:24]],
                test=[r["id"] for r in ordered[24:]],
                cache=run["model"]["cache_key"],
            ),
            indent=2,
        )
    )
    features = project(clips, 24, [4, 32, 64])
    lengths = list(map(len, clips))
    for file, dims in [("pilot", [32, 64]), ("direct", [1024])]:
        np.savez_compressed(out / (file + ".npz"), lengths=lengths, **{f"x{d}": features[d] for d in dims})
    from sweep import score

    baselines = {d: score(np.split(v, np.cumsum(lengths)[:-1])[24:], dtw) for d, v in features.items()}
    (out / "baseline.json").write_text(json.dumps(baselines, indent=2))
    print(baselines)


if __name__ == "__main__":
    prepare(DATA)
