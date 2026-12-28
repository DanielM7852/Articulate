"""Report speaker-matched comparisons from the completed local width sweep."""

import csv
from itertools import product
from pathlib import Path
from statistics import mean

BASE = Path(__file__).resolve().parent
INPUTS = (32, 64, 1024)
OUTPUTS = (4, 8, 16)
SPEAKERS = [f"digits-{i}" for i in range(1, 7)]


def read(name):
    with (BASE / name).open() as f:
        return list(csv.DictReader(f))


def key(r):
    return int(r["inputs"]), int(r["outputs"])


def name(k):
    return f"{k[0]:,} → {k[1]}"


def main():
    runs = read("Width-runs.csv")
    summary = {key(r): r for r in read("Width-summary.csv")}
    prior = [r for r in read("Speaker-runs.csv") if r["corpus"] == "digits"]
    original = {
        (r["speaker"], int(r["seed"])): r for r in prior if r["method"] == "Ranking"
    }
    raw = mean(
        float(r["held_out_accuracy"]) for r in prior if r["method"] == "Full 1024"
    )
    assert len(runs) == 270 and len(original) == 30
    assert set(summary) == set(product(INPUTS, OUTPUTS))
    records = {(key(r), r["speaker"], int(r["seed"])): r for r in runs}
    assert set(records) == set(product(summary, SPEAKERS, range(5)))
    for (speaker, seed), old in original.items():
        rerun = records[(32, 4), speaker, seed]
        for new_col, old_col in [
            ("unseen", "held_out_accuracy"),
            ("familiar", "familiar_accuracy"),
        ]:
            assert float(rerun[new_col]) == float(old[old_col])
        for d in range(10):
            assert float(rerun[f"digit_{d}"]) == float(old[f"digit_{d}"])

    def rates(k, metric="unseen"):
        return [
            mean(float(records[k, s, seed][metric]) for seed in range(5))
            for s in SPEAKERS
        ]

    cells = {k: rates(k) for k in summary}
    avg = {k: mean(scores) for k, scores in cells.items()}
    for k, row in summary.items():
        assert abs(avg[k] - float(row["unseen"])) < 1e-12
        assert abs(mean(rates(k, "familiar")) - float(row["familiar"])) < 1e-12
    best = max(avg, key=avg.get)
    small = max((k for k in avg if k[1] == 4), key=avg.get)
    header = [
        "| Input | 4 outputs | 8 outputs | 16 outputs |",
        "| --- | ---: | ---: | ---: |",
    ]

    def matrix(metric):
        return "\n".join(
            header
            + [
                f"| {d:,} | "
                + " | ".join(f"{float(summary[d, b][metric]):.2%}" for b in OUTPUTS)
                + " |"
                for d in INPUTS
            ]
        )

    def change(a, b):
        gains = [y - x for x, y in zip(cells[a], cells[b], strict=True)]
        return f"| {name(a)} | {name(b)} | {100 * mean(gains):+.2f} | {sum(v > 1e-10 for v in gains)}/6 | {100 * min(gains):+.2f} to {100 * max(gains):+.2f} |"

    output_changes = [
        change((d, a), (d, b)) for d in INPUTS for a, b in [(4, 8), (8, 16)]
    ]
    input_changes = [
        change((a, b), (d, b))
        for b in OUTPUTS
        for a, d in [(32, 64), (64, 1024), (32, 1024)]
    ]
    with (BASE / "Width-speakers.csv").open("w", newline="") as f:
        writer = csv.writer(f)
        writer.writerow(["speaker", *(name(k) for k in summary)])
        for i, s in enumerate(SPEAKERS):
            writer.writerow([s, *(cells[k][i] for k in summary)])
    improved = sum(a > b for a, b in zip(cells[1024, 4], cells[32, 4], strict=True))
    report = f"""# How many values should we keep?

**{name(best)} had the highest mean accuracy on held-out voices at {avg[best]:.2%}.** The strongest four-output setting was {name(small)} at {avg[small]:.2%}. The original 32 → 4 baseline scored {avg[32, 4]:.2%}. Comparing uncompressed WavLM features directly with the same distance rule gave {raw:.2%}.

[Summary](Width-summary.csv) · [Per speaker](Width-speakers.csv) · [All runs and per-digit results](Width-runs.csv) · [Slides](Articulate-Progress.pdf)

## Accuracy on unfamiliar voices

Each row describes what the encoder sees at each moment. The first two rows use PCA fitted only to training recordings. The last row receives all standardized WavLM layer 9 features. Each column describes how many values the encoder emits per frame. Higher accuracy is better. Chance is 10%.

{matrix("unseen")}

For a four-channel cursor, switching from 32 PCA inputs to all 1,024 inputs changed accuracy by {100*(avg[1024,4]-avg[32,4]):+.2f} percentage points. Accuracy improved for {"all six speakers" if improved == 6 else f"{improved} of six speakers"}. The difference between 1,024 → 4 and 64 → 16 was {100*(avg[1024,4]-avg[64,16]):+.2f} points.

## What changed for each speaker?

All changes are percentage points of held-out accuracy. We averaged each speaker’s five seeds before subtracting scores. The last column shows the smallest and largest changes across the six speakers. Each comparison changes just one width.

| From | To | Mean change | Speakers improved | Range of changes |
| --- | --- | ---: | ---: | ---: |
{chr(10).join(output_changes + input_changes)}

## Accuracy on new recordings from familiar voices

{matrix("familiar")}

## How the numbers were measured

- We used the [same six speaker splits](../trajectory/README.md#six-speakers-reading-digits) from the [Free Spoken Digit Dataset v1.0.10](https://github.com/Jakobovski/free-spoken-digit-dataset/tree/v1.0.10). In each split, five people supplied the training data and the sixth supplied 50 unseen queries. For each query, the model picked the nearest digit path from a different speaker. The ten candidates came from a single reference voice at a time. We averaged over five reference voices for an unseen query and four for a familiar query.
- All nine settings used a 16-unit GELU hidden layer, Adam at 0.001, 500 reconstruction updates and then 500 ranking updates on the encoder. Each ranking batch contained 16 cross-speaker triples. We used five seeds per speaker and setting. The 270 runs reuse 300 held-out query recordings. All 30 original 32 → 4 scores were reproduced, including the per-digit breakdown.
- This compares complete model designs. Wider inputs increase parameter count and change the reconstruction task. Even the full input passes through 16 hidden units. The results cannot isolate information lost to PCA or establish how much pronunciation information WavLM contains.
- This is an exploratory comparison on six speakers already used to develop the approach. The highest mean needs confirmation on new speakers and closer sound contrasts. Matching digit labels does not establish that a four-channel display preserves articulator movements or helps learners.
"""
    (BASE / "Width-comparison.md").write_text(report)
    print(report.split("## Accuracy on new recordings")[0])


if __name__ == "__main__":
    main()
