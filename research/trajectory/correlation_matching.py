"""Post hoc sensitivity check on the existing direct digit matcher."""

import argparse
import csv
import json
from itertools import product
from pathlib import Path

import numpy as np

from fast_dtw import _paths
from make_split import DATA, project
from speaker_folds import digit_split


def match(values, lengths):
    """50 held-out queries against 5 reference voices, with 10 candidates each."""
    values = np.ascontiguousarray(values, dtype=np.float64)
    offsets = np.cumsum([0] + lengths, dtype=np.int64)
    if len(lengths) != 100 or offsets[-1] != len(values):
        raise ValueError("Expected 50 reference and 50 query trajectories")
    pairs = np.array(list(product(range(50, 100), range(50))), dtype=np.int64)
    distances = []
    for i in range(0, len(pairs), 32):
        a, b, _, counts = _paths(values, offsets, pairs[i : i + 32])
        costs = np.linalg.norm(values[a] - values[b], axis=1)
        distances.extend(np.add.reduceat(costs, np.cumsum(counts) - counts) / counts)
    return np.reshape(distances, (10, 5, 5, 10))


def compare(baseline, masked):
    ties = baseline == baseline.min(axis=-1, keepdims=True)
    other = masked == masked.min(axis=-1, keepdims=True)
    target = np.eye(10)[:, None, None, :]

    def accuracy(t):
        return np.mean((target * t).sum(axis=-1) / t.sum(axis=-1))

    return dict(
        full=accuracy(ties), masked=accuracy(other), changed=int(np.any(ties != other, axis=-1).sum())
    )


def run(directory):
    root = DATA / "digits"
    manifest = json.loads((root / "manifest.json").read_text())
    archive = root / "frames" / manifest["model"]["cache_key"]
    samples = {}
    for row in manifest["rows"]:
        with np.load(archive / (row["sha256"] + ".npz")) as data:
            samples[row["id"]] = data["frames"]
    results = []
    for speaker in sorted({r["speaker"] for r in manifest["rows"]}):
        train, evaluation = digit_split(manifest["rows"], speaker)
        rows = train + evaluation[:50] + evaluation[-50:]
        if any(r["speaker"] == speaker for r in rows[:-50]) or any(
            r["speaker"] != speaker for r in rows[-50:]
        ):
            raise ValueError("Unexpected speaker split")
        clips = [samples[r["id"]] for r in rows]
        lengths = list(map(len, clips[-100:]))
        full = project(clips, len(train), [])[1024][-sum(lengths) :]
        masked = full.copy()
        masked[:, [35, 510]] = 0
        result = compare(match(full, lengths), match(masked, lengths))
        print(speaker, result, flush=True)
        results.append(dict(speaker=speaker, **result))
    print("average accuracy", np.mean([[r["full"], r["masked"]] for r in results], axis=0))
    directory.mkdir(parents=True, exist_ok=True)
    with (directory / "Natural-matching.csv").open("w", newline="") as f:
        out = csv.DictWriter(f, fieldnames=list(results[0]))
        out.writeheader()
        out.writerows(results)


if __name__ == "__main__":
    cmd = argparse.ArgumentParser(description=__doc__)
    cmd.add_argument("--output", type=Path, default=DATA / "natural-correlations")
    run(cmd.parse_args().output)
