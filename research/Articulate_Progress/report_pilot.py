"""Build the short pilot report using only the saved aggregate results."""

import csv
from pathlib import Path
from statistics import mean

HERE = Path(__file__).resolve().parent


def read(name):
    with (HERE / name).open() as f:
        return list(csv.DictReader(f))


def average(rows, key):
    return mean(float(r[key]) for r in rows)


def rates(label, rows):
    values = [f"{average(rows, k + '_error'):.2%}" for k in ("reconstruction", "ranking", "combined")]
    return f"| {label} | {len(rows)} | " + " | ".join(values) + " |"


def table(items):
    return "\n".join(
        [
            "| Group | Runs | Rebuild input | Match word | Both |",
            "| --- | ---: | ---: | ---: | ---: |",
            *(rates(label, group) for label, group in items),
        ]
    )


runs = read("Autoencoder-runs.csv")
control = read("Unseen-speaker-control.csv")
diagnostics = read("Baseline-diagnostics.csv")
assert len(runs) == 242 and len(control) == 32 and len(diagnostics) == 15
assert sum(r["host"] == "nrp" for r in runs) == 24
assert len(
    {tuple(r[k] for k in ("inputs", "hidden", "activation", "optimizer", "seed")) for r in runs}
) == len(runs)
small = [r for r in runs if r["inputs"] in ("32", "64")]
by_size = table([(d, [r for r in small if r["inputs"] == d]) for d in ("32", "64")])


def original_design(r):
    return r["hidden"] != "128x256x64" or r["activation"] != "SwiGLU"


assert len(small) == 220
retry = [r for r in runs if r["inputs"] == "1024" and not original_design(r)]
assert len(retry) == 2
retry_note = (
    "Both retries finished. The run CSV marks them in the `initial_norm_overflow` column. "
    + "Their mean matching errors for reconstruction, ranking and both were "
    + ", ".join(f"{average(retry, key + '_error'):.2%}" for key in ("reconstruction", "ranking", "combined"))
    + ", respectively."
)
once = table(
    [
        (d, [r for r in runs if r["inputs"] == d and r["seed"] == "0" and original_design(r)])
        for d in ("32", "64", "1024")
    ]
)
pairs = [r for r in small if r["hidden"] != "11"]
choices = table(
    [
        (v, [r for r in pairs if r[k] == v])
        for k in ("activation", "optimizer")
        for v in sorted({r[k] for r in pairs})
    ]
)
seed_rows = table([(s, [r for r in small if r["seed"] == s]) for s in "01234"])
baseline = [
    r
    for r in small
    if r["inputs"] == "32" and r["hidden"] == "16" and r["activation"] == "GELU" and r["optimizer"] == "Adam"
]
assert len(baseline) == 5
for row in diagnostics:
    record = next(r for r in baseline if r["seed"] == row["seed"])
    assert record[row["objective"] + "_error"] == row["error"]
details = []
for key in ("reconstruction", "ranking", "combined"):
    sub = [r for r in diagnostics if r["objective"] == key]
    details.append(
        f"| {key.title()} | {average(sub, 'error'):.2%} | {average(sub, 'normalized_mse'):.3f} | {average(sub, 'violation_rate'):.1%} |"
    )
details = "\n".join(details)
held = []
for key, title in (
    ("1024", "Full 1,024"),
    ("32", "PCA 32"),
    ("4", "PCA 4"),
    ("autoencoder", "Learned 4, reconstruction only"),
):
    sub = [r for r in control if r["representation"] == key]
    values = [average([r for r in sub if r["speed"] == speed], "error") for speed in ("fast", "slow")]
    held.append(f"| {title} | {values[0]:.1%} | {values[1]:.1%} | {average(sub, 'error'):.1%} |")
held = "\n".join(held)
report = f"""# Autoencoder pilot · 18 December 2026

**Keep the 32 → 16 → 4 model with GELU and Adam as the small baseline.** Carry both ranking and combined training into the next experiment. A four-value reconstruction model alone lost much of the distinction between “puk” and “tuk” on a new speaker. No change to the live cursor is justified yet.

[Run table](Autoencoder-runs.csv) · [Speaker control](Unseen-speaker-control.csv) · [Loss diagnostics](Baseline-diagnostics.csv) · [Reproduction instructions](../trajectory/README.md) · [Progress deck](Articulate-Progress.pdf)

## Can it match a new recording of a familiar voice?

These tables show average word-matching error. Lower is better. For each of two speakers, two speeds and two words, the first three takes trained the model and the last two formed the validation set. Preprocessing used the 24 training clips alone. Each of the 16 validation recordings was compared to four pairs of recordings by the other speaker at the same speed. Ties count half. These **64 comparisons reuse 16 clips**. Multiple training seeds measure sensitivity to initialization and sampling on this fixed split. They add no speakers or words.

Each run shares 500 reconstruction updates, then trains three separate branches for 500 updates each. Ranking asks the model to put matching words closer together. Combined training adds 0.1 times normalized reconstruction loss to ranking. All learned paths have four values per frame. Before training, 32 PCA values, 64 PCA values and full features each missed 3 of 64 comparisons. Four PCA values missed 31.

### Five starts per design at each input size

{by_size}

### Same settings at all three input sizes, first start only

{once}

The full-width comparison has one seed. The deepest full-width SwiGLU model hit a nonfinite gradient norm with both optimizers. We excluded that design at all three widths in this table, leaving 20 matched settings each. We retried both runs with a double-precision norm calculation on overflow and the same stopping rule for genuinely nonfinite gradients. {retry_note}

### Matched training choices at 32 and 64 inputs

{choices}

These comparisons use the same five hidden-layer layouts for each activation. The extra width-11 SwiGLU control is excluded here. Equal hidden widths give SwiGLU more parameters. Adam uses zero weight decay and AdamW uses 0.01, so this also changes regularization. Small differences on these clips cannot establish an optimizer winner.

### Sensitivity to the random start across 32 and 64 inputs

{seed_rows}

### How well does the original small model do both jobs?

| Goal | Matching error | Normalized reconstruction error | Below target margin |
| --- | ---: | ---: | ---: |
{details}

These five-start averages cover only the 32 → 16 → 4 GELU model with Adam. The diagnostics reran this model locally and checked all 15 matching scores against the run table. Rebuilding error uses equal clip weights and training-set input energy. During ranking alone the decoder stays at its warm-up weights. This measure describes that decoder and cannot determine how much information another decoder could recover. A correct match can still fall short of the 0.10 training margin.

## Does it work on a new speaker?

We separately trained on one voice and compared the other voice against it, then swapped. Each fold fitted one transform across both speeds, so earlier results with separate transforms per speed are a different experiment. Each method has 1,000 related comparisons across the same 40 recordings per pass. The small reconstruction model averages five starts.

| Representation | Fast | Slow | Overall error |
| --- | ---: | ---: | ---: |
{held}

Cross-speaker ranking uses two training voices. A third is needed for a new-speaker test and a fourth would allow independent validation. Only one contrast was tested. Word matching does not establish that the path follows speech movements or improves learning.

## Compute and cleanup

The laptop completed {len(runs) - 24} runs and two NRP CPU workers completed 24, for {len(runs)} distinct runs and {3 * len(runs)} scored branches. Each NRP worker requested one CPU and 2 GiB of memory. A usage sample showed roughly 97% CPU and 342–352 MiB of memory per worker. Worker peak resident memory reached 438 MiB. The two pods shared one physical node and reserved no GPUs. We stopped the indexed Job early after the smaller models, verified the returned records and finished the remaining cases locally. The Job, workers, staging pod and 1 GiB volume were removed. The [training](nrp/pilot.yaml) and [staging](nrp/stage.yaml) manifests document this run.

Only the training scripts and the reduced 32/64-dimensional feature arrays with clip lengths went to the temporary volume. Audio, original 1,024-dimensional frame caches and model weights stayed local. Redistribution rights remain unresolved. No checkpoints were kept.

The [local alignment test](Alignment-timing.json) compared 30 batches of 16 triples and verified losses and gradients. Median time dropped from 20.29 to 0.78 ms. A [separate matched training benchmark](Alignment-training-timing.json) averaged 46.2 to 5.7 seconds for one small run, **8.1× faster**, with identical scores for both seeds. This includes all three branches and scoring on cached features. Both benchmarks ran alongside other work. The per-run CSV records elapsed seconds and the worker's cumulative peak memory in KiB. Neither is an isolated performance comparison across machines.
"""
(HERE / "Autoencoder-pilot.md").write_text(report)
