"""Exploratory label-mix sensitivity with the same speakers and phone counts."""

import csv
from collections import defaultdict
from tempfile import TemporaryDirectory
from pathlib import Path

import numpy as np

from category_report import REPORT
from scale_grades import run
from sentence_frames import OUT


def masks(train, speaker, phone, score):
    groups = defaultdict(list)
    for i in np.flatnonzero(train):
        groups[(speaker[i], phone[i])].append(i)
    rng = np.random.default_rng(47)
    pairs = []
    for group in groups.values():
        indices = rng.permutation(group)
        pairs.extend(zip(indices[score[indices] <= 1], indices[score[indices] > 1]))
    if not pairs:
        raise ValueError("No within-speaker, within-phone pairs")
    chosen = rng.permutation(pairs)[: (len(pairs) + 1) // 2]
    keep = np.ones((2, len(train)), dtype=bool)
    for i in range(2):
        keep[i, chosen[:, i]] = False
    return keep


def main():
    rows = []
    with np.load(OUT / "both" / "aligned.npz") as obj:
        data = dict(obj)
    selected = masks(*(data[k] for k in ("train", "speaker", "p", "y")))
    with TemporaryDirectory(dir=OUT) as folder:
        path = Path(folder) / "subset.npz"
        output = Path(folder) / "results.csv"
        for label, mask in zip(("fewer_low", "all_low"), selected):
            np.savez(path, **{k: v[mask] for k, v in data.items()})
            run(path, output, full_only=True)
            with output.open() as fp:
                rows.extend(dict(condition=label, **row) for row in csv.DictReader(fp))
    with (REPORT / "Scaling-balance.csv").open("w", newline="") as fp:
        writer = csv.DictWriter(fp, fieldnames=list(rows[0]))
        writer.writeheader()
        writer.writerows(rows)


if __name__ == "__main__":
    main()
