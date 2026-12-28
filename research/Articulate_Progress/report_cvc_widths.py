"""Cross-check and summarize the held-out CVC width experiment."""

import csv
import json
from itertools import combinations, product
from math import isclose
from pathlib import Path
from statistics import mean

BASE = Path(__file__).resolve().parent
DATA = BASE.parents[1] / ".data/trajectory"
INPUTS = (32, 64, 1024)
OUTPUTS = (4, 8, 16)
KEYS = list(product(INPUTS, OUTPUTS))


def read(file):
    with (BASE / file).open() as f:
        return list(csv.DictReader(f))


def dims(row):
    return int(row["inputs"]), int(row["outputs"])


def fmt(key):
    return f"{key[0]:,} → {key[1]}"


def main():
    table = {dims(r): r for r in read("CVC-width-summary.csv")}
    digits = {dims(r): r for r in read("Width-summary.csv")}
    runs = read("CVC-width-runs.csv")
    pairs = read("CVC-width-pairs.csv")
    assert (
        len(runs) == 90 and len(pairs) == 243 and set(table) == set(digits) == set(KEYS)
    )
    prompts = json.loads((DATA / "many/split.json").read_text())["prompts"]
    labels = {f"{a}/{b}" for a, b in combinations(sorted(prompts), 2) if a[1:] == b[1:]}
    assert len(labels) == 27
    by_pair = {}
    for k in KEYS:
        records = [r for r in runs if dims(r) == k]
        assert {(r["speaker"], int(r["seed"])) for r in records} == set(
            product(["female", "male"], range(5))
        )
        for metric in ("accuracy", "fast", "slow", "pair_accuracy"):
            assert isclose(
                float(table[k][metric]), mean(float(r[metric]) for r in records)
            )
        for s in ("female", "male"):
            assert isclose(
                float(table[k][s]),
                mean(float(r["accuracy"]) for r in records if r["speaker"] == s),
            )
        by_pair[k] = {r["pair"]: float(r["accuracy"]) for r in pairs if dims(r) == k}
        assert set(by_pair[k]) == labels and isclose(
            mean(by_pair[k].values()), float(table[k]["pair_accuracy"])
        )
    for held in ("female", "male"):
        old = json.loads((DATA / "speaker-folds/cvc" / f"{held}.json").read_text())
        for seed, scores in enumerate(old["scores"]["ranking"]):
            rerun = json.loads(
                (DATA / f"cvc-widths/{held}-32-4-{seed}.json").read_text()
            )
            assert scores == rerun["scores"]
    best = max(KEYS, key=lambda k: float(table[k]["accuracy"]))
    best_pair = max(KEYS, key=lambda k: float(table[k]["pair_accuracy"]))
    best4 = max(
        (k for k in KEYS if k[1] == 4), key=lambda k: float(table[k]["accuracy"])
    )

    def grid(metric):
        out = [
            "| Input | 4 outputs | 8 outputs | 16 outputs |",
            "| --- | ---: | ---: | ---: |",
        ]
        for dim in INPUTS:
            out.append(
                f"| {dim:,} | "
                + " | ".join(
                    f"{float(table[dim, width][metric]):.2%}" for width in OUTPUTS
                )
                + " |"
            )
        return "\n".join(out)

    details = []
    for k in KEYS:
        row = table[k]
        details.append(
            f"| {fmt(k)} | "
            + " | ".join(
                f"{float(row[m]):.1%}"
                for m in ("female", "male", "fast", "slow", "seed_min", "seed_max")
            )
            + " |"
        )
    report = f"""# Ranking on 36 UCLA syllables

**{fmt(best)} had the highest 36-way accuracy at {float(table[best]["accuracy"]):.2%}.** The best four-value model was {fmt(best4)} at {float(table[best4]["accuracy"]):.2%}. Directly matching the full WavLM features scored 77.78% on these held-out queries.

[All 90 runs](CVC-width-runs.csv) · [Summary](CVC-width-summary.csv) · [27 contrasts per design](CVC-width-pairs.csv) · [Slides](Articulate-Progress.pdf)

## Which of the 36 syllables did the other person say?

Higher accuracy is better. A random choice would be correct 2.8% of the time. Each cell averages both directions of the speaker swap and five random starts.

{grid("accuracy")}

## Which first consonant did the other person say?

The two choices have the same written vowel and ending, as in “puk” and “tuk”. Chance is 50%. Across 27 contrasts, {fmt(best_pair)} had the highest average at {float(table[best_pair]["pair_accuracy"]):.2%}. Full WavLM scored 90.28%. Each pair has just eight comparisons per start. Individual pair percentages can move substantially with a single recording.

{grid("pair_accuracy")}

## How consistent were the 36-way results?

The two voice columns average five starts per held-out speaker. Speed columns average both speakers. The last two columns show the lowest and highest seed means across the two voices.

| Model | Voice 1 | Voice 2 | Fast | Slow | Lowest start | Highest start |
| --- | ---: | ---: | ---: | ---: | ---: | ---: |
{chr(10).join(details)}

## What changed from the digit test?

With four outputs, using all 1,024 standardized features instead of 32 PCA values changed accuracy by {100 * (float(table[1024, 4]["accuracy"]) - float(table[32, 4]["accuracy"])):+.2f} percentage points on syllables and {100 * (float(digits[1024, 4]["unseen"]) - float(digits[32, 4]["unseen"])):+.2f} points on [digits](Width-comparison.md). The two experiments differ in vocabulary, speakers, training examples and sampling.

- Each UCLA fold used 216 training clips from a single speaker, with three takes per prompt and speed. Ranking learned from different takes of that speaker. Half the training triples explicitly contrasted syllables differing only in the first consonant. The remaining triples used randomly selected alternatives. The digit models could learn matches between five training voices.
- Each UCLA fold reserved 72 reference clips from the training speaker and 72 queries from the other speaker. We swapped speakers, reusing the same 144 evaluation recordings. Both the 36-way and paired tests used the other voice at the query speed, with ties sharing credit. Repeating training does not create more independent speakers.
- The model used a 16-unit GELU hidden layer, Adam at 0.001, 500 reconstruction updates and 500 ranking updates. Standardization and PCA were fitted on each training voice alone. Wider inputs add weights and change the reconstruction target. All ten earlier 32 → 4 score records reproduced exactly.
- This is an exploratory model comparison on previously studied recordings. Testing more speakers on similar words is necessary before choosing a scoring model or changing the live cursor.
"""
    (BASE / "CVC-width-comparison.md").write_text(report)
    print(report.split("## What changed")[0])


if __name__ == "__main__":
    main()
