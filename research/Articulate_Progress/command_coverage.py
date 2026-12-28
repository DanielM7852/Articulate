"""Read only the filename column of the Google Speech Commands v0.02 validation split."""

import csv
import re
import sys
from collections import Counter, defaultdict
from pathlib import Path


def coverage(paths):
    if len(paths) != 9982 or len(set(paths)) != len(paths):
        raise ValueError(
            "Expected the 9,982 distinct validation paths at the pinned revision"
        )
    counts = defaultdict(Counter)
    for path in paths:
        if path == "_silence_/running_tap.wav":
            continue
        label, speaker, _ = re.fullmatch(
            r"([a-z]+)/([0-9a-f]+)_nohash_(\d+)\.wav", path
        ).groups()
        counts[speaker][label] += 1
    labels = set().union(*counts.values())
    assert len(labels) == 35 and sum(v.total() for v in counts.values()) == 9981
    groups = {
        "All 35 words": sorted(labels),
        "Ten commands": [
            "go",
            "no",
            "on",
            "off",
            "up",
            "down",
            "left",
            "right",
            "yes",
            "stop",
        ],
        "Digits": [
            "zero",
            "one",
            "two",
            "three",
            "four",
            "five",
            "six",
            "seven",
            "eight",
            "nine",
        ],
        "go / no": ["go", "no"],
        "tree / three": ["tree", "three"],
    }
    print(len(counts), "speaker IDs,", len(labels), "labels")
    for group, words in groups.items():
        assert set(words) <= labels
        yield [
            group,
            *[
                sum(all(v[w] >= n for w in words) for v in counts.values())
                for n in range(1, 5)
            ],
        ]


if __name__ == "__main__":
    import pyarrow.parquet as pq

    paths = pq.read_table(sys.argv[1], columns=["file"]).column("file").to_pylist()
    rows = list(coverage(paths))
    with (
        Path(__file__)
        .with_name("Speech-commands-coverage.csv")
        .open("w", newline="") as f
    ):
        writer = csv.writer(f)
        writer.writerow(
            ["words", "at_least_one", "at_least_two", "at_least_three", "at_least_four"]
        )
        writer.writerows(rows)
