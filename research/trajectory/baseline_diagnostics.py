"""Measure the two validation losses separately for the original small model."""

import csv
from functools import lru_cache
from pathlib import Path
import sys

import numpy as np
import torch

from abx import dtw
from make_split import DATA
from sweep import train


def measure(latent, decoded, target, lengths, energy):
    paths = [v.numpy() for v in latent.split(lengths)]
    squared = (decoded - target).square()
    normalized = torch.stack([v.mean() for v in squared.split(lengths)]).mean() / energy

    @lru_cache(maxsize=None)
    def dist(i, j):
        return dtw(paths[i], paths[j])

    margins = []
    for x in range(16):
        for a in range(2):
            for b in range(2):
                same = dist(x, 2 * ((x // 2) ^ 4) + a)
                other = dist(x, 2 * ((x // 2) ^ 5) + b)
                margins.append(0.1 + (same - other) / (same + other + 1e-8))
    return dict(
        normalized_mse=float(normalized),
        ranking_loss=np.maximum(margins, 0).mean(),
        violation_rate=np.mean(np.asarray(margins) > 0),
        min_latent_sd=float(latent.std(0, correction=0).min()),
    )


def run(root):
    with np.load(root / "pilot.npz", allow_pickle=False) as f:
        lengths = f["lengths"].tolist()
        frames = torch.from_numpy(f["x32"])
    for seed in range(5):
        metrics = {}

        def record(label, *data):
            metrics[label] = measure(*data)

        scores = train((32, (16,), False, False, seed), frames, lengths, 500, record)
        for label, score in scores.items():
            yield dict(seed=seed, objective=label, error=score["error"], **metrics[label])


if __name__ == "__main__":
    torch.set_num_threads(1)
    rows = list(run(DATA / "repeat"))
    with Path(sys.argv[1]).open("w", newline="") as f:
        writer = csv.DictWriter(f, fieldnames=list(rows[0]))
        writer.writeheader()
        writer.writerows(rows)
