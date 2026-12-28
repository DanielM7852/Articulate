"""Export the wider smoke test from local aggregate scores."""

import csv
import json
from pathlib import Path
from statistics import mean

BASE = Path(__file__).resolve().parent
ROOT = BASE.parents[1] / ".data/trajectory/many"
labels = {
    "1024": "Full 1024",
    "32": "PCA 32",
    "4": "PCA 4",
    "reconstruction": "Reconstruction",
    "ranking": "Ranking",
    "combined": "Combined",
}


def main():
    data = json.loads((ROOT / "scores.json").read_text())
    split = json.loads((ROOT / "split.json").read_text())
    assert set(data) == set(labels)
    assert len(set(split["train"])) == 432 and len(set(split["validation"])) == 144
    assert set(split["train"]).isdisjoint(split["validation"])
    pairs = sorted(data["32"][0]["pairs"])
    assert len(pairs) == 27
    table = []
    for name, label in labels.items():
        group = data[name]
        assert len(group) == (1 if name.isdigit() else 5)
        for seed, row in enumerate(group):
            assert sorted(row["pairs"]) == pairs
            assert abs(mean(row["pairs"].values()) - row["pair_error"]) < 1e-10
            assert abs((row["fast"] + row["slow"]) / 2 - row["accuracy"]) < 1e-10
            table.append(
                [
                    label,
                    "" if name.isdigit() else seed,
                    row["accuracy"],
                    row["fast"],
                    row["slow"],
                    1 - row["pair_error"],
                ]
            )
        print(
            label,
            "36-way, fast, slow, pair",
            *(f"{mean(r[i] for r in table if r[0] == label):.2%}" for i in range(2, 6)),
        )
    with (BASE / "36-syllables.csv").open("w", newline="") as f:
        w = csv.writer(f)
        w.writerow(
            [
                "representation",
                "seed",
                "top1_accuracy",
                "top1_fast",
                "top1_slow",
                "onset_pair_accuracy",
            ]
        )
        w.writerows(table)
    with (BASE / "36-syllable-pairs.csv").open("w", newline="") as f:
        w = csv.writer(f)
        w.writerow(["pair", *labels.values()])
        for pair in pairs:
            w.writerow(
                [
                    pair,
                    *(
                        1 - mean(r["pairs"][pair] for r in data[name])
                        for name in labels
                    ),
                ]
            )


if __name__ == "__main__":
    main()
