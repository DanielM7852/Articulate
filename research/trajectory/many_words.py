"""Local CVC smoke test across all 36 prompts with held-out repetitions."""

import argparse
from collections import defaultdict
from concurrent.futures import ProcessPoolExecutor
from functools import partial
from itertools import combinations, product
import json
from multiprocessing import get_context
from pathlib import Path
import random

import numpy as np
import torch

from make_split import DATA, project
from pilot import extract, inventory, sha256, write
from sweep import train


def split(rows):
    """Order cells by speaker, speed and prompt, then by take within a cell."""
    prompts = sorted({r["prompt"] for r in rows})
    groups = defaultdict(list)
    for row in rows:
        groups[row["speaker"], row["speed"], row["prompt"]].append(row)
    keys = list(product(("female", "male"), ("fast", "slow"), prompts))
    if set(keys) != groups.keys() or any(len(g) < 4 for g in groups.values()):
        raise ValueError("Need at least four takes per speaker, speed and prompt")
    cells = [sorted(groups[k], key=lambda r: r["repetition"]) for k in keys]
    training = [r for cell in cells for r in cell[:3]]
    validation = [cell[3] for cell in cells]
    if len({r["samples_sha256"] for r in training + validation}) != 4 * len(keys):
        raise ValueError("Duplicate audio")
    return prompts, training, validation


def batches(seed, steps, prompts):
    """Eight arbitrary contrasts and eight onset-only contrasts per step."""
    rng = random.Random(seed)
    n = len(prompts)
    hard = [(a, b) for a, b in combinations(range(n), 2) if prompts[a][1:] == prompts[b][1:]]
    for _ in range(steps):
        batch = []
        for group in range(4):
            for _ in range(2):
                for a, b in (rng.sample(range(n), 2), rng.sample(rng.choice(hard), 2)):
                    ref = (group ^ 2) * n
                    batch.append(
                        (
                            3 * (group * n + a) + rng.randrange(3),
                            3 * (ref + a) + rng.randrange(3),
                            3 * (ref + b) + rng.randrange(3),
                        )
                    )
        yield batch


def fit(seed, prompts, lengths, x):
    from many_score import evaluate

    torch.set_num_threads(1)
    return train(
        (32, (16,), False, False, seed),
        torch.from_numpy(x),
        lengths,
        500,
        ntrain=12 * len(prompts),
        batches=partial(batches, prompts=prompts),
        evaluate=partial(evaluate, prompts=prompts),
    )


def run(root, workers):
    from many_score import evaluate

    torch.set_num_threads(1)
    source = root / "ucla-cvc.zip"
    archive_sha = sha256(source)
    if archive_sha != json.loads((root / "cvc/inventory.json").read_text())["archive_sha256"]:
        raise ValueError("Archive changed since inventory")
    rows, audio, issues = inventory(source, "cvc")
    prompts, training, validation = split(rows)
    if issues or len(prompts) != 36:
        raise ValueError("Unexpected UCLA CVC collection")
    ordered = training + validation
    out = root / "many"
    features, model = extract(ordered, audio, root / "model", root / "frames")
    clips = [features[r["id"]] for r in ordered]
    lengths = [len(c) for c in clips]
    write(
        out / "split.json",
        dict(
            archive_sha256=archive_sha,
            model=model,
            prompts=prompts,
            train=[r["id"] for r in training],
            validation=[r["id"] for r in validation],
        ),
    )
    inputs = project(clips, len(training), [4, 32])
    print(len(training), "train,", len(validation), "validation", flush=True)
    results = {}
    with ProcessPoolExecutor(max_workers=workers, mp_context=get_context("spawn")) as pool:
        futures = [pool.submit(fit, seed, prompts, lengths, inputs[32]) for seed in range(5)]
        for dim in (4, 32, 1024):
            held = np.split(inputs[dim], np.cumsum(lengths)[:-1])[len(training) :]
            metrics = evaluate(held, prompts)
            results[str(dim)] = [metrics]
            print(dim, metrics["accuracy"], metrics["pair_error"], flush=True)
        for seed, future in enumerate(futures):
            for goal, metrics in future.result().items():
                results.setdefault(goal, []).append(metrics)
                print(seed, goal, metrics["accuracy"], metrics["pair_error"], flush=True)
    write(out / "scores.json", results)


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--root", type=Path, default=DATA)
    parser.add_argument("--workers", type=int, default=3)
    args = parser.parse_args()
    run(args.root, args.workers)
