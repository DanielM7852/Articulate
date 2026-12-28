"""Matched ranking widths for the fixed spoken-digit and UCLA CVC speaker folds."""

import argparse
from concurrent.futures import ProcessPoolExecutor
import hashlib
import json
from multiprocessing import get_context
import time

import numpy as np
import torch

from make_split import DATA, project
from pilot import write
from speaker_folds import fold_inputs
from sweep import train

CONFIG = dict(
    hidden=[16],
    steps=500,
    warmup=500,
    optimizer="Adam",
    activation="GELU",
    torch=str(torch.__version__),
    objective="ranking",
    protocol=1,
)


def one_fold(held, corpus="digits", shard=0, shards=1):
    torch.set_num_threads(1)
    root, manifest, training, testing, sampler, evaluate = fold_inputs(corpus, held)
    original = json.loads((DATA / "speaker-folds" / corpus / f"{held}.json").read_text())
    expected = (250, 350) if corpus == "digits" else (216, 144)
    if (
        original["held"] != held
        or [r["id"] for r in training] != original["train"]
        or [r["id"] for r in testing] != original["evaluation"]
        or any(r["speaker"] == held for r in training)
        or (len(training), len(testing)) != expected
        or len({r["sha256"] for r in training + testing}) != sum(expected)
    ):
        raise ValueError("Fold differs from speaker experiment or has overlapping recordings")
    clips = []
    cache = root / "frames" / manifest["model"]["cache_key"]
    h = hashlib.sha256(json.dumps(CONFIG, sort_keys=True).encode())
    for r in training + testing:
        with np.load(cache / (r["sha256"] + ".npz"), allow_pickle=False) as entry:
            x = entry["frames"]
        h.update(r["id"].encode())
        h.update(x.tobytes())
        clips.append(x)
    lengths = [len(c) for c in clips]
    matrices = project(clips, len(training), [32, 64])
    del clips
    out = DATA / ("widths" if corpus == "digits" else "cvc-widths")
    out.mkdir(exist_ok=True)
    for seed in range(5):
        for inputs in (32, 64, 1024):
            for index, outputs in enumerate((4, 8, 16)):
                if (3 * seed + index) % shards != shard:
                    continue
                file = out / f"{held}-{inputs}-{outputs}-{seed}.json"
                settings = dict(
                    held=held,
                    seed=seed,
                    inputs=inputs,
                    outputs=outputs,
                    fingerprint=h.hexdigest(),
                    config=CONFIG,
                )
                if file.exists():
                    prior = json.loads(file.read_text())
                    if any(prior.get(k) != v for k, v in settings.items()):
                        raise ValueError(f"Stale result {file}")
                    scores = prior["scores"]
                else:
                    start = time.monotonic()
                    scores = train(
                        (inputs, (16,), False, False, seed),
                        torch.from_numpy(matrices[inputs]),
                        lengths,
                        CONFIG["steps"],
                        ntrain=len(training),
                        batches=sampler,
                        evaluate=evaluate,
                        latent_dim=outputs,
                        ranking_only=True,
                    )["ranking"]
                    elapsed = time.monotonic() - start
                    temp = file.with_suffix(".tmp")
                    write(temp, dict(**settings, scores=scores, seconds=elapsed))
                    temp.replace(file)
                    print(
                        file.stem,
                        round(elapsed, 2),
                        scores["unseen" if corpus == "digits" else "accuracy"],
                        flush=True,
                    )
                if (inputs, outputs) == (32, 4) and scores != original["scores"]["ranking"][seed]:
                    raise ValueError(f"Original scores differ: {held}, seed {seed}")


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--workers", type=int, default=6)
    parser.add_argument("--corpus", choices=("digits", "cvc"), default="digits")
    args = parser.parse_args()
    manifest = json.loads((DATA / args.corpus / "manifest.json").read_text())
    rows = manifest["rows"] if args.corpus == "digits" else manifest
    speakers = sorted({r["speaker"] for r in rows})
    shards = 3 if args.corpus == "cvc" else 1
    with ProcessPoolExecutor(max_workers=args.workers, mp_context=get_context("spawn")) as pool:
        futures = [pool.submit(one_fold, s, args.corpus, i, shards) for s in speakers for i in range(shards)]
        for job in futures:
            job.result()
