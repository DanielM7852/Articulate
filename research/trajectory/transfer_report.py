"""Aggregate only. Each bootstrap draw uses the same held-out speakers across arms."""

import csv
import numpy as np

from category_report import REPORT, auc, errors
from category_study import ROUTE, GROUPS
from transfer_frames import OUT
from transfer_grade import METHODS


def write(name, rows):
    with (REPORT / f"Transfer-{name}.csv").open("w", newline="") as fp:
        writer = csv.DictWriter(fp, fieldnames=list(rows[0]))
        writer.writeheader()
        writer.writerows(rows)


def summarize():
    metrics, pairs, recognition = [], [], []
    boot, edits = {}, {}
    draws = np.vstack(
        [np.ones(61, dtype=int), np.random.default_rng(47).multinomial(61, np.full(61, 1 / 61), size=2000)]
    )
    for mode in ("learner", "mixed", "bridge"):
        d = np.load(OUT / (mode + "-grades.npz"))
        rec = np.load(OUT / (("mixed" if mode == "bridge" else mode) + ".npz"))
        y, p, s = d["y"], d["phone"], d["speaker"]
        if mode == "learner":
            ref = (y, p, s, rec["test_speaker"], rec["counts"])
        for a, b in zip((y, p, s, rec["test_speaker"], rec["counts"]), ref, strict=True):
            np.testing.assert_array_equal(a, b)
        names, ids = np.unique(s, return_inverse=True)
        assert len(names) == 61 and len(y) == 10401
        test_names, voice = np.unique(rec["test_speaker"], return_inverse=True)
        np.testing.assert_array_equal(test_names, np.char.add("learner-", names))
        size = np.bincount(voice, weights=rec["counts"])
        np.testing.assert_array_equal(np.bincount(ids), size)
        edits[mode] = (draws @ np.bincount(voice, weights=rec["errors"])) / (draws @ size)
        recognition.append(
            dict(
                mode=mode,
                training_phones=int(rec["n"]),
                test_edits=rec["errors"].sum(),
                test_phones=len(y),
                edit_rate=edits[mode][0],
                train_confidence=d["confidence_mean"][0],
                test_confidence=d["confidence_mean"][1],
            )
        )
        if mode == "bridge":
            recognition.pop()
        keys = ids * 39 + p
        cells = [np.flatnonzero(keys == k) for k in np.intersect1d(keys[y <= 1], keys[y == 2])]
        for m in METHODS:
            pred = d[m]
            if not np.isfinite(pred).all() or pred.min() < 0 or pred.max() > 2:
                raise ValueError(m)
            boot[mode, m] = errors(y, pred, ROUTE[p], ids, draws)
            for i, name in enumerate([*GROUPS, "overall"]):
                mask = ROUTE[p] == i if i < 6 else np.ones(len(y), bool)
                score = y[mask]
                estimate = pred[:, mask]
                metrics.append(
                    dict(
                        mode=mode,
                        model=m,
                        category=name,
                        tokens=mask.sum(),
                        eligible_cells=len(cells) if i == 6 else "",
                        within_speaker_phone_auc=np.mean(
                            [auc(y[cell], r[cell]) for cell in cells for r in pred]
                        )
                        if i == 6
                        else "",
                        macro_rmse=boot[mode, m][0].mean() if i == 6 else "",
                        rmse=np.sqrt(((score - estimate) ** 2).mean(1)).mean(),
                        mae=abs(score - estimate).mean(),
                        auc=np.mean([auc(score, r) for r in estimate]),
                        within_family_match=d[m + "_hits"].mean() if i == 6 and m + "_hits" in d else "",
                    )
                )

    def add(a, b, category, delta):
        lo, hi = np.quantile(delta[1:], [0.025, 0.975])
        pairs.append(dict(model=a, reference=b, metric=category, delta=delta[0], lower=lo, upper=hi))

    add("mixed", "learner", "edit_rate", edits["mixed"] - edits["learner"])
    contrasts = []
    for mode in ("learner", "mixed", "bridge"):
        contrasts.extend([((mode, m), (mode, "confidence")) for m in METHODS if m != "confidence"])
        contrasts.extend(
            [
                ((mode, a), (mode, b))
                for a, b in [
                    ("separate", "shared"),
                    ("separate_local", "shared_local"),
                    ("shared_local", "shared"),
                    ("separate_local", "separate"),
                    ("separate_local", "raw"),
                ]
            ]
        )
    contrasts.extend([(("mixed", m), ("learner", m)) for m in METHODS])
    for m in METHODS:
        contrasts.extend([(("mixed", m), ("bridge", m)), (("bridge", m), ("learner", m))])
    for a, b in contrasts:
        diff = boot[a] - boot[b]
        for i, label in enumerate([*GROUPS, "macro"]):
            add("/".join(a), "/".join(b), label, diff[:, i] if i < 6 else diff.mean(1))
    write("recognition", recognition)
    write("grades", metrics)
    write("pairs", pairs)


if __name__ == "__main__":
    summarize()
