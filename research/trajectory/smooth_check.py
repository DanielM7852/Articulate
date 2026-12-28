"""Cross-check exported tables against checkpoints, original scorers and saved arrays."""

import csv
import json
from statistics import mean

import numpy as np

from pilot import sha256
from smooth_results import OUT, ARMS
from smooth_run import ROOT, SEEDS, observations, regions, ready
from speaker_folds import fold_inputs


def close(x, y):
    if x in (None, "") or y in (None, ""):
        assert x in (None, "") and y in (None, "")
    else:
        np.testing.assert_allclose(float(x), float(y), atol=1e-11, rtol=1e-10)


def index(table, keys, count):
    with (OUT / f"Smoothness-{table}.csv").open() as f:
        rows = list(csv.DictReader(f))
    out = {tuple(r[k] for k in keys): r for r in rows}
    assert len(rows) == len(out) == count
    return out


def main():
    runs = index("runs", ("corpus", "held", "seed", "arm"), 192)
    folds = index("folds", ("corpus", "held", "arm"), 64)
    totals = index("means", ("corpus", "arm"), 16)
    prompts = index("prompts", ("corpus", "held", "seed", "arm", "kind", "label"), 24 * (60 + 2 * 63))
    obs = observations()
    for fold in json.loads((ROOT / "manifest.json").read_text())["folds"]:
        c, h = fold["corpus"], fold["held"]
        rows, scorer = fold_inputs(c, h)[3::2]
        indices = [i for i, r in enumerate(rows) if r["speaker"] == h]
        stable = [regions(obs[rows[i]["id"]], fold["thresholds"])["stable"] for i in indices]
        for seed in SEEDS:
            folder = ROOT / "runs" / f"{c}-{h}-{seed}"
            assert ready(folder, "warm")
            assert (
                sha256(folder / "prep.npz") == json.loads((folder / "warm.json").read_text())["log"]["prep"]
            )
            prep = np.load(folder / "prep.npz")
            for arm in ARMS:
                name = "A" if arm == "A-filter" else arm
                keys = c, h, str(seed), arm
                row = runs[keys]
                result = json.loads((folder / f"score-{arm}.json").read_text())
                for k, v in result.items():
                    if isinstance(v, dict):
                        for label, value in v.items():
                            close(prompts[keys + (k, label)]["accuracy"], value)
                    elif k == "nonconstant":
                        assert row[k] == str(v)
                    else:
                        close(row[k], v)
                assert ready(folder, name)
                assert len(json.loads((folder / f"{name}.json").read_text())["log"]["ranking"]) == 250
                with np.load(folder / f"paths-{name}.npz") as data:
                    assert data["ids"].tolist() == fold["evaluation"]
                    paths = np.split(data["values"], np.cumsum(data["lengths"])[:-1])
                if arm != "A-filter":
                    original = scorer(paths)
                    close(row["accuracy"], original["accuracy" if c == "cvc" else "unseen"])
                    if c == "cvc":
                        close(row["onset"], 1 - original["pair_error"])
                else:
                    close(row["accuracy"], runs[keys[:-1] + ("A",)]["accuracy"])
                squared = []
                for i, mask in zip(indices, stable, strict=True):
                    height = ((paths[i] - prep["center"]) @ prep["axes"][0]) / prep["scale"][0]
                    if arm == "A-filter":
                        for j in range(1, len(height)):
                            height[j] = (height[j - 1] + height[j]) / 2
                    squared.extend(
                        (height[j - 1] - 2 * height[j] + height[j + 1]) ** 2
                        for j in range(1, len(mask) - 1)
                        if all(mask[j - 1 : j + 2])
                    )
                close(row["hold_frames"], len(squared))
                close(row["jitter"], np.sqrt(mean(squared)) if squared else None)
            prep.close()
        print(h, "original scoring and hold RMS reproduced", flush=True)
    for table, children, indices in ((folds, runs, (0, 1, 3)), (totals, folds, (0, 2))):
        for key, row in table.items():
            sub = [r for k, r in children.items() if tuple(k[i] for i in indices) == key]
            assert len(sub) == (3 if table is folds else 6 if key[0] == "digits" else 2)
            for metric in sub[0].keys() - {"arm", "held", "seed", "corpus", "nonconstant"}:
                xs = [float(r[metric]) for r in sub if r[metric] != ""]
                close(row[metric], mean(xs) if xs else None)
    print("192 scores, 64 speaker rows, 16 means and all prompt/contrast records checked")


if __name__ == "__main__":
    main()
