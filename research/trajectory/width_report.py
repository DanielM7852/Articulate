"""Validate the digit width sweep and export per-run and aggregated scores."""

import argparse
import csv
from itertools import product
import json
import math
from pathlib import Path
from statistics import mean

INPUTS = (32, 64, 1024)
OUTPUTS = (4, 8, 16)
SEEDS = range(5)
RUN_FIELDS = ("speaker", "inputs", "outputs", "seed", "unseen", "familiar") + tuple(
    f"digit_{i}" for i in range(10)
)
SUMMARY_FIELDS = (
    "inputs",
    "outputs",
    "unseen",
    "familiar",
    "worst_speaker",
    "best_speaker",
    "seed_min",
    "seed_max",
)


def fraction(value):
    if isinstance(value, bool) or not isinstance(value, (int, float)):
        raise ValueError("Scores must be numeric fractions")
    if not math.isfinite(value) or not 0 <= value <= 1:
        raise ValueError("Scores must be finite fractions between zero and one")
    return float(value)


def load_runs(directory):
    runs = {}
    for path in sorted(Path(directory).glob("*.json")):
        record = json.loads(path.read_text())
        try:
            held = record["held"]
            dimensions = record["inputs"], record["outputs"], record["seed"]
            scores = record["scores"]
            if not isinstance(held, str) or not held.strip():
                raise ValueError("Speaker must be a nonempty string")
            if any(type(value) is not int for value in dimensions):
                raise ValueError("Dimensions and seed must be integers")
            if dimensions[0] not in INPUTS or dimensions[1] not in OUTPUTS or dimensions[2] not in SEEDS:
                raise ValueError("Unexpected dimensions or seed")
            unseen = fraction(scores["unseen"])
            familiar = fraction(scores["familiar"])
            digits = scores["digits"]
            if not isinstance(digits, list) or len(digits) != 10:
                raise ValueError("Expected ten digit scores")
            digits = [fraction(value) for value in digits]
            if not math.isclose(unseen, mean(digits), rel_tol=0.0, abs_tol=1e-9):
                raise ValueError("Unseen accuracy differs from mean digit accuracy")
            key = (held, *dimensions)
            if key in runs:
                raise ValueError("Duplicate run")
            runs[key] = {"unseen": unseen, "familiar": familiar, "digits": digits}
        except (KeyError, TypeError, ValueError) as exc:
            raise ValueError(f"Invalid record in {path}: {exc}") from exc
    speakers = sorted({key[0] for key in runs})
    if len(speakers) != 6:
        raise ValueError("Expected exactly six speakers")
    expected = set(product(speakers, INPUTS, OUTPUTS, SEEDS))
    if set(runs) != expected:
        raise ValueError(f"Incomplete sweep, missing {len(expected - set(runs))} runs")
    return speakers, runs


def export(input_dir, output_dir):
    speakers, runs = load_runs(input_dir)
    run_rows = []
    for speaker_index, held in enumerate(speakers, 1):
        for inputs, outputs, seed in product(INPUTS, OUTPUTS, SEEDS):
            score = runs[held, inputs, outputs, seed]
            run_rows.append(
                [
                    f"digits-{speaker_index}",
                    inputs,
                    outputs,
                    seed,
                    score["unseen"],
                    score["familiar"],
                    *score["digits"],
                ]
            )
    summary_rows = []
    for inputs, outputs in product(INPUTS, OUTPUTS):
        records = [runs[held, inputs, outputs, seed] for held, seed in product(speakers, SEEDS)]
        speaker_means = [
            mean(runs[held, inputs, outputs, seed]["unseen"] for seed in SEEDS) for held in speakers
        ]
        seed_means = [
            mean(runs[held, inputs, outputs, seed]["unseen"] for held in speakers) for seed in SEEDS
        ]
        summary_rows.append(
            [
                inputs,
                outputs,
                mean(r["unseen"] for r in records),
                mean(r["familiar"] for r in records),
                min(speaker_means),
                max(speaker_means),
                min(seed_means),
                max(seed_means),
            ]
        )
    output_dir = Path(output_dir)
    output_dir.mkdir(parents=True, exist_ok=True)
    for filename, fields, rows in (
        ("Width-runs.csv", RUN_FIELDS, run_rows),
        ("Width-summary.csv", SUMMARY_FIELDS, summary_rows),
    ):
        with (output_dir / filename).open("w", newline="") as file:
            writer = csv.writer(file)
            writer.writerow(fields)
            writer.writerows(rows)


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("input_dir", type=Path)
    parser.add_argument("output_dir", type=Path)
    args = parser.parse_args()
    export(args.input_dir, args.output_dir)
