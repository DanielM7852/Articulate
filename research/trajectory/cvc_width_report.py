"""Validate the UCLA CVC width sweep and export aggregated scores."""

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
SPEAKERS = ("female", "male")
RUN_FIELDS = ("speaker", "inputs", "outputs", "seed", "accuracy", "fast", "slow", "pair_accuracy")
SUMMARY_FIELDS = (
    "inputs",
    "outputs",
    "accuracy",
    "fast",
    "slow",
    "pair_accuracy",
    "female",
    "male",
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
    labels = None
    for path in sorted(Path(directory).glob("*.json")):
        try:
            record = json.loads(path.read_text())
            held = record["held"]
            dimensions = record["inputs"], record["outputs"], record["seed"]
            if held not in SPEAKERS:
                raise ValueError("Unexpected speaker")
            if any(type(value) is not int for value in dimensions):
                raise ValueError("Dimensions and seed must be integers")
            if dimensions[0] not in INPUTS or dimensions[1] not in OUTPUTS or dimensions[2] not in SEEDS:
                raise ValueError("Unexpected dimensions or seed")
            score = record["scores"]
            accuracy, fast, slow, error = (
                fraction(score[k]) for k in ("accuracy", "fast", "slow", "pair_error")
            )
            if not math.isclose(accuracy, (fast + slow) / 2, rel_tol=0, abs_tol=1e-9):
                raise ValueError("Accuracy differs from mean speed accuracy")
            pairs = score["pairs"]
            if not isinstance(pairs, dict) or len(pairs) != 27:
                raise ValueError("Expected 27 pair scores")
            if any(not isinstance(label, str) or not label for label in pairs):
                raise ValueError("Invalid pair label")
            pair_values = {label: fraction(value) for label, value in pairs.items()}
            if not math.isclose(error, mean(pair_values.values()), rel_tol=0, abs_tol=1e-9):
                raise ValueError("Pair error differs from mean pair error")
            if labels is None:
                labels = set(pair_values)
            elif labels != set(pair_values):
                raise ValueError("Inconsistent pair labels")
            key = (held, *dimensions)
            if key in runs:
                raise ValueError("Duplicate run")
            runs[key] = dict(
                accuracy=accuracy, fast=fast, slow=slow, pair_accuracy=1 - error, pairs=pair_values
            )
        except (KeyError, TypeError, ValueError) as exc:
            raise ValueError(f"Invalid record in {path}: {exc}") from exc
    expected = set(product(SPEAKERS, INPUTS, OUTPUTS, SEEDS))
    if set(runs) != expected:
        raise ValueError(f"Incomplete sweep, missing {len(expected - set(runs))} runs")
    return runs, sorted(labels)


def export(input_dir, output_dir):
    runs, labels = load_runs(input_dir)
    run_rows = []
    for held, inputs, outputs, seed in product(SPEAKERS, INPUTS, OUTPUTS, SEEDS):
        score = runs[held, inputs, outputs, seed]
        run_rows.append(
            [held, inputs, outputs, seed, *(score[k] for k in ("accuracy", "fast", "slow", "pair_accuracy"))]
        )
    summary_rows, pair_rows = [], []
    for inputs, outputs in product(INPUTS, OUTPUTS):
        records = [runs[held, inputs, outputs, seed] for held, seed in product(SPEAKERS, SEEDS)]
        by_speaker = [
            mean(runs[held, inputs, outputs, seed]["accuracy"] for seed in SEEDS) for held in SPEAKERS
        ]
        by_seed = [mean(runs[held, inputs, outputs, seed]["accuracy"] for held in SPEAKERS) for seed in SEEDS]
        summary_rows.append(
            [
                inputs,
                outputs,
                *(mean(r[k] for r in records) for k in ("accuracy", "fast", "slow", "pair_accuracy")),
                *by_speaker,
                min(by_seed),
                max(by_seed),
            ]
        )
        pair_rows.extend(
            [inputs, outputs, label, 1 - mean(r["pairs"][label] for r in records)] for label in labels
        )
    output = Path(output_dir)
    output.mkdir(parents=True, exist_ok=True)
    for name, fields, rows in (
        ("CVC-width-runs.csv", RUN_FIELDS, run_rows),
        ("CVC-width-summary.csv", SUMMARY_FIELDS, summary_rows),
        ("CVC-width-pairs.csv", ("inputs", "outputs", "pair", "accuracy"), pair_rows),
    ):
        with (output / name).open("w", newline="") as file:
            writer = csv.writer(file)
            writer.writerow(fields)
            writer.writerows(rows)


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("input_dir", type=Path)
    parser.add_argument("output_dir", type=Path)
    args = parser.parse_args()
    export(args.input_dir, args.output_dir)
