"""Speaker-subsampled grading curves on fixed, previously aligned phone windows."""

import argparse
import csv
from pathlib import Path

import numpy as np
import torch
from torch.nn import functional as F

from category_report import auc
from category_study import GROUPS, ROUTE, SEEDS, fit, geometry

SIZES = (7, 17, 34, 50, 67)
FIELDS = (
    "seed",
    "n",
    "model",
    "category",
    "train_count",
    "train_low",
    "test_count",
    "train_rmse",
    "test_rmse",
    "auc",
)


def speaker_subsets(speaker, train, seed, sizes=SIZES):
    """Nested speaker sets with a single, deterministic permutation."""
    speaker = np.asarray(speaker)
    train = np.asarray(train, dtype=bool)
    voices = np.unique(speaker[train])
    if np.intersect1d(voices, np.unique(speaker[~train])).size:
        raise ValueError("Training and test speakers overlap")
    if not len(voices) or any(n < 1 or n > len(voices) for n in sizes):
        raise ValueError("Invalid training speaker count")
    permutation = np.random.default_rng(seed).permutation(voices)
    return {n: train & np.isin(speaker, permutation[:n]) for n in sizes}


def control(phone, confidence, score, train):
    """Fit phone intercepts and confidence; unseen phones use the global mean."""
    code = F.one_hot(phone, 39).double()
    design = torch.cat([code, confidence[:, None].double()], 1)
    beta = torch.linalg.lstsq(design[train], score[train].double(), driver="gelsd").solution
    pred = (design @ beta).clamp(0, 2)
    unseen = code[train].sum(0)[phone] == 0
    pred[unseen] = score[train].double().mean()
    return pred


def metrics(y, p, train, test, pred, seed, n, model):
    groups = ROUTE[p]
    rows = []
    for group, name in enumerate([*GROUPS, "overall"]):
        mask = groups == group if group < len(GROUPS) else np.ones(len(y), dtype=bool)
        a, b = mask & train, mask & test
        train_error = float(np.sqrt(np.mean((pred[a] - y[a]) ** 2))) if a.any() else np.nan
        test_error = float(np.sqrt(np.mean((pred[b] - y[b]) ** 2))) if b.any() else np.nan
        area = auc(y[b], pred[b]) if b.any() else np.nan
        rows.append(
            dict(
                seed=seed,
                n=n,
                model=model,
                category=name,
                train_count=int(a.sum()),
                train_low=int((y[a] <= 1).sum()),
                test_count=int(b.sum()),
                train_rmse=train_error,
                test_rmse=test_error,
                auc=area,
            )
        )
    overall = rows[-1]
    family = rows[:-1]
    rows.append(
        dict(
            seed=seed,
            n=n,
            model=model,
            category="macro",
            train_count=overall["train_count"],
            train_low=overall["train_low"],
            test_count=overall["test_count"],
            train_rmse=float(np.mean([r["train_rmse"] for r in family])),
            test_rmse=float(np.mean([r["test_rmse"] for r in family])),
            auc=np.nan,
        )
    )
    return rows


def run(path, output, full_only=False):
    with np.load(path) as data:
        x, p, y, official, conf = [torch.tensor(data[k]) for k in ("x", "p", "y", "train", "confidence")]
        speaker = data["speaker"].copy()
    if official.dtype != torch.bool or not official.any() or official.all():
        raise ValueError("Invalid official split")
    x = x.float()
    test = (~official).numpy()
    rows = []
    for seed in SEEDS:
        for n, mask in speaker_subsets(
            speaker, official.numpy(), seed, (67,) if full_only else SIZES
        ).items():
            train = torch.tensor(mask)
            ref = x[train].flatten(0, 1)
            normalized = (x - ref.mean(0)) / ref.std(0).clamp_min(1e-5)
            proxy = geometry(normalized, torch.tensor(ROUTE)[p])
            inputs = torch.cat([normalized[:, 1:4].mean(1), conf[:, None]], 1)
            predictions = {"confidence": control(p, conf, y, train)}
            for model in ("A", "D"):
                predictions[model], _ = fit(model, seed, inputs, p, y, train, proxy)
            for model, prediction in predictions.items():
                rows.extend(metrics(y.numpy(), p.numpy(), mask, test, prediction.numpy(), seed, n, model))
            print(f"seed={seed} speakers={n}", flush=True)
    with Path(output).open("w", newline="") as fp:
        writer = csv.DictWriter(fp, fieldnames=FIELDS)
        writer.writeheader()
        for row in rows:
            writer.writerow(
                {k: ("" if isinstance(v, float) and not np.isfinite(v) else v) for k, v in row.items()}
            )


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("--input", required=True)
    parser.add_argument("--output", required=True)
    parser.add_argument("--full-only", action="store_true")
    args = parser.parse_args()
    run(args.input, args.output, args.full_only)


if __name__ == "__main__":
    main()
