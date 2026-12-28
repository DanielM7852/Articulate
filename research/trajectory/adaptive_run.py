"""Reproduce A and fit new display losses without touching the prior study."""

import argparse
from concurrent.futures import ProcessPoolExecutor
import json
from multiprocessing import get_context
from pathlib import Path
from time import monotonic

import numpy as np
import torch

from adaptive_fit import Adaptive
from pilot import DATA, sha256
from smooth_run import ROOT, SEEDS, atomic, observations, ready, restore, save_model, unpack
from speaker_folds import fold_inputs

OUT = DATA / "adaptive"
PLAN = Path(__file__).resolve().parents[3] / "Articulate_Progress/Adaptive-protocol.md"
BRANCHES = ("H2.5", "S1", "S2.5", "S5", "P1", "P2.5", "P5")


def study():
    return json.loads((ROOT / "manifest.json").read_text())["folds"]


def folder_for(fold, seed):
    suffix = f"{fold['corpus']}-{fold['held']}-{seed}"
    return ROOT / "runs" / suffix, OUT / "runs" / suffix


def baseline(fold, seed):
    old, _ = folder_for(fold, seed)
    for arm in ("warm", "A"):
        if not ready(old, arm):
            raise ValueError("Missing prior checkpoint")
    record = json.loads((old / "warm.json").read_text())["log"]
    if sha256(old / "prep.npz") != record["prep"]:
        raise ValueError("Prior preprocessing changed")
    with np.load(old / "prep.npz") as f:
        prep = dict(f)
    return prep, record["calibration"]["medians"]["rank"]


def exact(left, right):
    for a, b in zip(left.parameters(), right.parameters(), strict=True):
        torch.testing.assert_close(a, b, atol=0, rtol=0)


def run(fold, seed, replay=False):
    start = monotonic()
    torch.set_num_threads(1)
    old, folder = folder_for(fold, seed)
    folder.mkdir(parents=True, exist_ok=True)
    prep, norm = baseline(fold, seed)
    _, _, rows, _, sampler, _ = fold_inputs(fold["corpus"], fold["held"])
    ids = [r["id"] for r in rows]
    if ids != fold["train"] or any(r["speaker"] == fold["held"] for r in rows):
        raise ValueError("Training split mismatch")
    data = unpack("pairs.npz", ["clean"])["clean"]
    obs = observations()
    features = [data[i] for i in ids]
    np.testing.assert_array_equal(
        np.concatenate(features).astype(float).mean(0).astype(np.float32), prep["mean"]
    )
    ref = restore(old, "A")
    trainer = Adaptive(
        features,
        [obs[k] for k in ids],
        fold["thresholds"],
        sampler,
        seed,
        restore(old, "warm"),
        ref,
        prep,
        norm,
    )
    coefficients = trainer.calibrate()
    config = dict(
        coefficients=coefficients,
        seed=seed,
        rank_norm=norm,
        held=fold["held"],
        corpus=fold["corpus"],
        inputs={
            p.name: sha256(p)
            for p in [old / "A.pt", old / "warm.pt", old / "prep.npz", OUT / "fit-lock.json"]
        },
    )
    cfg = folder / "config.json"
    if cfg.exists() and config != json.loads(cfg.read_text()):
        raise ValueError("Training settings or reference changed")
    if not cfg.exists():
        # Exact equality here tests sampler order, masking, optimization and weights.
        replayed, log = trainer.fit("A", coefficients)
        exact(replayed, ref)
        assert log["ranking"] == json.loads((old / "A.json").read_text())["log"]["ranking"]
        atomic(cfg, config)
    print(folder.name, "baseline reproduced", coefficients, flush=True)
    for name in BRANCHES:
        if not replay and ready(folder, name):
            continue
        now = monotonic()
        model, log = trainer.fit(name, coefficients)
        if replay:
            exact(restore(folder, name), model)
            assert log == json.loads((folder / f"{name}.json").read_text())["log"]
        else:
            save_model(folder, name, model, log, monotonic() - now)
        print(folder.name, name, "replayed" if replay else "trained", round(monotonic() - now, 2), flush=True)
    print(folder.name, "complete", round(monotonic() - start, 2), flush=True)


def lock():
    here = Path(__file__).parent
    files = [
        here / name
        for name in (
            "adaptive_fit.py",
            "adaptive_run.py",
            "smooth_train.py",
            "smooth_regions.py",
            "smooth_run.py",
            "speaker_folds.py",
            "fast_dtw.py",
        )
    ]
    files += [PLAN, ROOT / "manifest.json", ROOT / "observations.npz", ROOT / "pairs.npz"]
    hashes = {p.name: sha256(p) for p in files}
    prior = json.loads((ROOT / "lock.json").read_text())
    for name in prior.keys() & hashes.keys():
        if prior[name] != hashes[name]:
            raise ValueError(f"Baseline mismatch {name}")
    OUT.mkdir(exist_ok=True)
    path = OUT / "fit-lock.json"
    if path.exists() and hashes != json.loads(path.read_text()):
        raise ValueError("Input drift")
    if not path.exists():
        atomic(path, hashes)


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--seeds", nargs="+", type=int, choices=SEEDS, default=list(SEEDS))
    parser.add_argument("--workers", type=int, default=4)
    parser.add_argument("--held")
    parser.add_argument("--replay", action="store_true")
    args = parser.parse_args()
    lock()
    folds = [f for f in study() if not args.held or f["held"] == args.held]
    if not folds:
        parser.error("Unknown speaker")
    with ProcessPoolExecutor(max_workers=args.workers, mp_context=get_context("spawn")) as pool:
        for seed in args.seeds:
            jobs = [pool.submit(run, f, seed, args.replay) for f in folds]
            for job in jobs:
                job.result()
