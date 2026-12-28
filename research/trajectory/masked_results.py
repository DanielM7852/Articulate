"""Export all seed-level scores and per-contrast error rates, preserving paired controls."""

import argparse
import csv
from itertools import product
import json
from pathlib import Path

import numpy as np

from masked_study import ROOT, SEEDS, STEPS

ARMS = ("A", "long", "B", "C", "D", "E", "F", "rec", "mask", "both")
COLUMNS = (
    "ten_way",
    "seen",
    "unseen",
    "unseen_pair",
    "cvc",
    "onset",
    "repeat_ratio",
    "jitter",
    "speak_margin",
    "release",
)


def load():
    results = {}
    for size, base in [(800, ROOT), (80, ROOT / "small")]:
        for path in sorted((base / f"steps-{STEPS}").glob("*.json")):
            obj = json.loads(path.read_text())
            key = (size, obj["held"], obj["seed"])
            if key in results or obj["steps"] != STEPS or set(obj["scores"]) != set(ARMS):
                raise ValueError(f"Unexpected or duplicate record {path}")
            results[key] = obj["scores"]
    speakers = sorted({s for _, s, _ in results})
    if len(speakers) != 6 or set(results) != set(product((80, 800), speakers, SEEDS)):
        raise ValueError("Need all speaker folds, training seeds and pool sizes")
    for s, seed, control in product(speakers, SEEDS, ("A", "long")):
        if results[800, s, seed][control] != results[80, s, seed][control]:
            raise ValueError("Ranking control changed across data budgets")
    return speakers, results


def export(directory):
    speakers, results = load()
    directory.mkdir(exist_ok=True, parents=True)
    with (
        (directory / "Masking-runs.csv").open("w", newline="") as runs,
        (directory / "Masking-pairs.csv").open("w", newline="") as contrasts,
    ):
        rw, cw = csv.writer(runs), csv.writer(contrasts)
        meta = ["pool_size", "held", "seed", "arm"]
        rw.writerow(meta + list(COLUMNS))
        cw.writerow(meta + ["pair", "error"])
        for size, s, seed, arm in product((800, 80), speakers, SEEDS, ARMS):
            row = results[size, s, seed][arm]
            prefix = [size, s, seed, arm]
            if len(row["pairs"]) != 27 or not np.isfinite([row[k] for k in COLUMNS]).all():
                raise ValueError("Incomplete score")
            rw.writerow(prefix + [row[k] for k in COLUMNS])
            for pair, error in sorted(row["pairs"].items()):
                cw.writerow(prefix + [pair, error])
    with (directory / "Masking-means.csv").open("w", newline="") as summary:
        w = csv.writer(summary)
        w.writerow(["pool_size", "arm", *COLUMNS])
        for size, arm in product((800, 80), ARMS):
            scores = np.array(
                [
                    [results[size, s, seed][arm][k] for k in COLUMNS]
                    for s, seed in product(speakers, SEEDS)
                ]
            )
            print(size, arm, scores.mean(0).round(4))
            w.writerow([size, arm, *scores.mean(0)])


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--output", type=Path, required=True)
    export(parser.parse_args().output)
