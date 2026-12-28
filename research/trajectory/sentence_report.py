"""Export aggregate results for the grading and transcript experiments."""

import csv
from collections import defaultdict
from contextlib import nullcontext as null_data

import numpy as np

from category_report import REPORT
from sentence_align import MODES
from sentence_frames import OUT


def write(name, rows):
    with (REPORT / f"Scaling-{name}.csv").open("w", newline="") as fp:
        writer = csv.DictWriter(fp, fieldnames=list(rows[0]))
        writer.writeheader()
        writer.writerows(rows)


def recognition():
    totals, errors, rows = [], {}, []
    for mode in MODES:
        with np.load(OUT / mode / "recognition.npz") as data:
            test = data["test"]
            ids, speaker, count, err = [data[k][test] for k in ("ids", "speaker", "counts", "errors")]
            if mode == MODES[0]:
                ref = (ids, speaker, count)
                speakers, idx = np.unique(speaker, return_inverse=True)
                assert len(speakers) == 61 and len(ids) == 488 and count.sum() == 10401
                totals = np.bincount(idx, weights=count)
            for result, expected in zip((ids, speaker, count), ref):
                np.testing.assert_array_equal(result, expected)
            errors[mode] = np.bincount(idx, weights=err)
            with (
                np.load(OUT / mode / "aligned.npz")
                if mode in ("short", "long", "both")
                else null_data() as aligned
            ):
                conf = aligned["confidence"] if aligned else None
                fit = aligned["train"] if aligned else None
                rows.append(
                    dict(
                        condition=mode,
                        updates=int(data["updates"]),
                        utterances=int(data["clips"]),
                        phones=int(data["phones"]),
                        words=int(data["words"]) if data["words"] > 0 else "",
                        approx_minutes=float(data["frames"]) * 0.02 / 60,
                        test_edits=int(err.sum()),
                        test_phones=int(count.sum()),
                        test_error=err.sum() / count.sum(),
                        grading_train_error=data["errors"][~test].sum() / data["counts"][~test].sum()
                        if (~test).any()
                        else "",
                        train_confidence=conf[fit].mean() if conf is not None else "",
                        test_confidence=conf[~fit].mean() if conf is not None else "",
                    )
                )
    write("recognition", rows)
    draws = np.random.default_rng(47).multinomial(61, np.full(61, 1 / 61), size=2000)
    pairs = []
    for a, b in [("long", "short"), ("both", "short"), ("both", "long"), ("expanded", "original")]:
        diff = errors[a] - errors[b]
        lo, hi = np.quantile((draws @ diff) / (draws @ totals), [0.025, 0.975])
        pairs.append(dict(condition=a, reference=b, change=diff.sum() / totals.sum(), lower=lo, upper=hi))
    write("recognition-pairs", pairs)


def grades():
    runs = []
    groups = defaultdict(list)
    for condition in ("fixed", "short", "long", "both"):
        path = OUT / "fixed.csv" if condition == "fixed" else OUT / condition / "grades.csv"
        with path.open() as fp:
            for r in csv.DictReader(fp):
                runs.append(dict(condition=condition, **r))
                groups[(condition, r["n"], r["model"], r["category"])].append(r)
    rows = []
    for (condition, n, model, category), records in groups.items():
        assert sorted(int(r["seed"]) for r in records) == [11, 23, 47]
        assert len(set(r["test_count"] for r in records)) == 1
        row = dict(condition=condition, n=n, model=model, category=category)
        for k in ("train_count", "train_low", "test_count", "train_rmse", "test_rmse", "auc"):
            vals = [float(r[k]) for r in records if r[k]]
            row[k] = np.mean(vals) if len(vals) == 3 else ""
            if k == "test_rmse":
                row["min_rmse"] = min(vals)
                row["max_rmse"] = max(vals)
        rows.append(row)
    assert len(rows) == 288
    with (REPORT / "Category-matched-metrics.csv").open() as fp:
        original = {
            r["model"]: float(r["macro_rmse"]) for r in csv.DictReader(fp) if r["category"] == "overall"
        }
    for r in rows:
        if r["condition"] == "fixed" and r["n"] == "67" and r["category"] == "macro":
            np.testing.assert_allclose(r["test_rmse"], original[r["model"]], atol=1e-6)
    write("grades", rows)
    write("runs", runs)


if __name__ == "__main__":
    recognition()
    grades()
