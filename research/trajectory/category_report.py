"""Export aggregates only. Bootstrap whole speakers, preserving all their phones."""

import csv
import json
from pathlib import Path

import numpy as np
from scipy.stats import rankdata

from category_study import ROOT, GROUPS, ROUTE, SEEDS, MODELS, TIME_MODELS

REPORT = Path(__file__).resolve().parents[1] / "Articulate_Progress"


def auc(y, pred):
    keep = (y <= 1) | (y == 2)
    low = y[keep] <= 1
    m, n = low.sum(), (~low).sum()
    if not m or not n:
        return np.nan
    ranks = rankdata(-pred[keep])
    return (ranks[low].sum() - m * (m + 1) / 2) / (m * n)


def errors(y, preds, groups, speaker, draws):
    # evaluate the full sample first, followed by paired speaker bootstrap samples
    size = draws.shape[1]
    idx = speaker * 6 + groups
    count = np.bincount(idx, minlength=size * 6).reshape(size, 6)
    totals = draws @ count
    if (totals == 0).any():
        raise ValueError("Empty category in bootstrap")
    values = []
    for pred in preds:
        squared = np.bincount(idx, weights=(pred - y) ** 2, minlength=size * 6).reshape(size, 6)
        values.append(np.sqrt((draws @ squared) / totals))
    return np.mean(values, axis=0)


def write(name, records):
    with (REPORT / f"Category-{name}.csv").open("w", newline="") as fp:
        writer = csv.DictWriter(fp, fieldnames=list(records[0]))
        writer.writeheader()
        writer.writerows(records)


def main(folder=ROOT, prefix=""):
    data = np.load(folder / "predictions.npz")
    y = data["y"]
    groups = ROUTE[data["p"]]
    speakers, speaker = np.unique(data["speaker"], return_inverse=True)
    size = len(speakers)
    assert size == 61
    draws = np.vstack(
        [
            np.ones(size, dtype=int),
            np.random.default_rng(47).multinomial(size, np.full(size, 1 / size), size=2000),
        ]
    )
    metrics, comparisons, boot = [], [], {}
    temporal = np.load(folder / "temporal.npz")
    for key in ["p", "speaker", "y"]:
        np.testing.assert_array_equal(temporal[key], data[key])
    for model in ["mean", "confidence", *MODELS, *("time_" + k for k in TIME_MODELS)]:
        if model.startswith("time_"):
            preds = np.stack([temporal[f"{model[5:]}_{s}"] for s in SEEDS])
        else:
            preds = np.stack([data[f"{model}_{s}"] for s in SEEDS] if model in MODELS else [data[model]])
        if not np.isfinite(preds).all() or preds.min() < 0 or preds.max() > 2:
            raise ValueError(model)
        boot[model] = errors(y, preds, groups, speaker, draws)
        for g, label in enumerate([*GROUPS, "overall"]):
            take = groups == g if g < 6 else np.ones(len(y), dtype=bool)
            a, b = y[take], preds[:, take]
            rmse = np.sqrt(np.mean((a - b) ** 2, axis=1))
            metrics.append(
                dict(
                    model=model,
                    category=label,
                    phones=len(a),
                    low=int((a <= 1).sum()),
                    perfect=int((a == 2).sum()),
                    speakers=len(np.unique(speaker[take])),
                    rmse=rmse.mean(),
                    mae=np.abs(a - b).mean(),
                    auc=np.mean([auc(a, row) for row in b]),
                    macro_rmse=boot[model][0].mean() if g == 6 else "",
                    seed_min=rmse.min(),
                    seed_max=rmse.max(),
                )
            )
        print(model, boot[model][0].round(4), round(boot[model][0].mean(), 4))
    for left, right in [
        ("D", "A"),
        ("C", "A"),
        ("B", "A"),
        ("D", "C"),
        ("D", "B"),
        ("C", "random"),
        ("D", "random_aux"),
        ("student", "small"),
        ("A", "confidence"),
        ("D", "confidence"),
        ("time_D", "time_A"),
        ("time_B", "time_A"),
        ("time_C", "time_A"),
        ("time_D", "time_random_aux"),
        ("time_A", "A"),
        ("time_D", "D"),
    ]:
        diff = boot[left] - boot[right]
        for k, label in enumerate([*GROUPS, "macro"]):
            vals = diff[:, k] if k < 6 else diff.mean(1)
            lo, hi = np.quantile(vals[1:], [0.025, 0.975])
            comparisons.append(
                dict(model=left, reference=right, category=label, delta=vals[0], lower=lo, upper=hi)
            )
    write(prefix + "metrics", metrics)
    write(prefix + "comparisons", comparisons)
    print(json.loads((folder / "alignment.json").read_text()))


if __name__ == "__main__":
    main()
    if (ROOT / "matched" / "temporal.npz").exists():
        main(ROOT / "matched", "matched-")
