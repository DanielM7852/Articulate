"""Separate speaker holdouts for the two-voice CVC and six-voice FSDD pilots."""

import argparse
from concurrent.futures import ProcessPoolExecutor
from functools import partial
from itertools import combinations, product
import json
from multiprocessing import get_context
import random

import numpy as np
import torch

from make_split import DATA, project
from many_score import evaluate as cvc_evaluate
from many_words import split
from pilot import write
from sweep import train


def within_voice(seed, steps, prompts):
    """Only one CVC training voice remains. Match distinct takes at each speed."""
    rng = random.Random(seed)
    n = len(prompts)
    hard = [(i, j) for i, j in combinations(range(n), 2) if prompts[i][1:] == prompts[j][1:]]
    for _ in range(steps):
        batch = []
        for speed in range(2):
            for _ in range(4):
                for pos, neg in (rng.sample(range(n), 2), rng.sample(rng.choice(hard), 2)):
                    a, b = rng.sample(range(3), 2)
                    cell = 3 * (speed * n + pos)
                    batch.append((cell + a, cell + b, 3 * (speed * n + neg) + rng.randrange(3)))
        yield batch


def digit_batches(seed, steps):
    rng = random.Random(seed)
    for _ in range(steps):
        batch = []
        for _ in range(16):
            x, ref = rng.sample(range(5), 2)
            pos, neg = rng.sample(range(10), 2)
            batch.append(
                (
                    50 * x + 5 * pos + rng.randrange(5),
                    50 * ref + 5 * pos + rng.randrange(5),
                    50 * ref + 5 * neg + rng.randrange(5),
                )
            )
        yield batch


def digit_split(rows, held):
    others = sorted({r["speaker"] for r in rows} - {held})
    lookup = {(r["speaker"], r["digit"], r["take"]): r for r in rows}
    if len(others) != 5 or len(lookup) != len(rows) or len(lookup) != 660:
        raise ValueError("Incomplete or duplicate speaker cells")
    training = [lookup[k] for k in product(others, range(10), range(5, 10))]
    refs = [lookup[k] for k in product(others, range(10), [10])]
    queries = [lookup[k] for k in product(others + [held], range(10), range(5))]
    return training, refs + queries


def fold_inputs(corpus, held):
    """Return the same ordered clips, ranking sampler and scoring rules for both experiments."""
    if corpus == "digits":
        from digit_score import evaluate

        root = DATA / "digits"
        manifest = json.loads((root / "manifest.json").read_text())
        training, evaluation = digit_split(manifest["rows"], held)
        sampler = digit_batches
    else:
        root = DATA
        manifest = json.loads((DATA / "many/split.json").read_text())
        labels, rows, evaluation = split(json.loads((DATA / "cvc/manifest.json").read_text()))
        if [r["id"] for r in evaluation] != manifest["validation"] or [r["id"] for r in rows] != manifest[
            "train"
        ]:
            raise ValueError("Mismatch with previous CVC selection")
        training = [r for r in rows if r["speaker"] != held]
        idx = ("female", "male").index(held)
        evaluate = partial(cvc_evaluate, prompts=labels, query_speakers=(idx,))
        sampler = partial(within_voice, prompts=labels)
    return root, manifest, training, evaluation, sampler, evaluate


def fold(corpus, held, seeds):
    torch.set_num_threads(1)
    root, manifest, training, evaluation, sampler, evaluate = fold_inputs(corpus, held)
    ordered = training + evaluation
    if any(r["speaker"] == held for r in training) or len({r["sha256"] for r in ordered}) != len(ordered):
        raise ValueError("Speaker overlap or duplicate audio")
    cache = root / "frames" / manifest["model"]["cache_key"]
    clips = []
    for r in ordered:
        with np.load(cache / (r["sha256"] + ".npz"), allow_pickle=False) as entry:
            clips.append(entry["frames"])
    ntrain = len(training)
    lengths = [len(x) for x in clips]
    inputs = project(clips, ntrain, [4, 32])
    scores = {}
    for d in (4, 32, 1024):
        scores[str(d)] = [evaluate(np.split(inputs[d], np.cumsum(lengths)[:-1])[ntrain:])]
    print(corpus, held, "baselines scored", flush=True)
    for seed in range(seeds):
        result = train(
            (32, (16,), False, False, seed),
            torch.from_numpy(inputs[32]),
            lengths,
            500,
            ntrain=ntrain,
            batches=sampler,
            evaluate=evaluate,
        )
        for goal, metrics in result.items():
            scores.setdefault(goal, []).append(metrics)
        print(
            corpus,
            held,
            seed,
            [round(r["unseen" if corpus == "digits" else "accuracy"], 3) for r in result.values()],
            flush=True,
        )
    write(
        DATA / "speaker-folds" / corpus / f"{held}.json",
        dict(
            held=held,
            train=[r["id"] for r in training],
            evaluation=[r["id"] for r in evaluation],
            scores=scores,
        ),
    )


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("corpus", choices=("cvc", "digits"))
    parser.add_argument("--workers", type=int, default=3)
    args = parser.parse_args()
    path = DATA / args.corpus / "manifest.json"
    contents = json.loads(path.read_text())
    rows = contents if args.corpus == "cvc" else contents["rows"]
    speakers = sorted({r["speaker"] for r in rows})
    with ProcessPoolExecutor(max_workers=args.workers, mp_context=get_context("spawn")) as pool:
        futures = [pool.submit(fold, args.corpus, held, 5) for held in speakers]
        for job in futures:
            job.result()
