"""Paired local training, held-speaker scoring and checkpoint verification."""

import argparse
from concurrent.futures import ProcessPoolExecutor
import json
from multiprocessing import get_context
from pathlib import Path
import resource
from time import monotonic

import numpy as np
from sklearn.decomposition import PCA
import torch

from pilot import sha256, write
from smooth_data import ROOT
from smooth_regions import regions, measure, ema
from smooth_score import score
from smooth_setup import PLAN, SEEDS
from smooth_train import Trainer, Model, predict
from speaker_folds import fold_inputs

CORE = ("A", "B", "C", "D")
EXTRAS = ("B2", "D2", "E")


def atomic(path, value):
    tmp = path.with_suffix(".tmp")
    write(tmp, value)
    tmp.replace(path)


def unpack(file, columns):
    with np.load(ROOT / file, allow_pickle=False) as f:
        keys = f["ids"].tolist()
        if len(keys) != len(set(keys)):
            raise ValueError("Duplicate keys")
        out = {}
        for col in columns:
            lens = f["audio_lengths" if col == "audio" else "lengths"]
            values = f[col]
            if len(values) != lens.sum():
                raise ValueError(f"Invalid {col} length")
            out[col] = dict(zip(keys, np.split(values, np.cumsum(lens)[:-1]), strict=True))
        return out


def observations():
    obs = unpack("observations.npz", ("change", "voiced", "active"))
    return {k: {name: col[k] for name, col in obs.items()} for k in obs["change"]}


def projection(z):
    values = np.concatenate(z).astype(np.float64)
    pca = PCA(n_components=3, svd_solver="full").fit(values)
    scale = pca.transform(values).std(axis=0)
    if not np.isfinite(scale).all() or scale.min() < 1e-8:
        raise ValueError("Degenerate warm-up display")
    return dict(center=pca.mean_, axes=pca.components_, scale=scale)


def display(paths, prep):
    return [((p - prep["center"]) @ prep["axes"].T) / prep["scale"] for p in paths]


def restore(folder, name):
    model = Model()
    model.load_state_dict(torch.load(folder / f"{name}.pt", map_location="cpu", weights_only=True))
    return model.eval()


def save_model(folder, name, model, log, seconds):
    tmp = folder / f"{name}.tmp.pt"
    torch.save(model.state_dict(), tmp)
    tmp.replace(folder / f"{name}.pt")
    atomic(
        folder / f"{name}.json",
        dict(
            log=log,
            seconds=seconds,
            checkpoint=sha256(folder / f"{name}.pt"),
            peak_rss_kib=resource.getrusage(resource.RUSAGE_SELF).ru_maxrss,
        ),
    )


def ready(folder, name):
    path = folder / f"{name}.json"
    if not path.exists():
        return False
    if sha256(folder / f"{name}.pt") != json.loads(path.read_text())["checkpoint"]:
        raise ValueError(f"Corrupt checkpoint {folder}/{name}")
    return True


def train(fold, seed, folder, sampler, data, obs, mode):
    ids = fold["train"]
    clean = [data["clean"][k] for k in ids]
    stable = [regions(obs[k], fold["thresholds"])["stable"] for k in ids]

    def trainer(draw):
        corrupt = [data[f"corrupt{draw}"][k] for k in ids]
        masks = [data[f"mask{draw}"][k] for k in ids]
        if any(v.sum() not in (2, 4) for v in masks):
            raise ValueError("Missing training masks")
        return Trainer(clean, corrupt, masks, stable, sampler, seed)

    start = monotonic()
    primary = trainer(1)
    if ready(folder, "warm"):
        base = restore(folder, "warm")
        log = json.loads((folder / "warm.json").read_text())["log"]
        weights = log["calibration"]["weights"]
        if sha256(folder / "prep.npz") != log["prep"]:
            raise ValueError("Preprocessing checksum mismatch")
    else:
        if mode == "extra":
            raise ValueError("Missing core run")
        base = primary.warmup()
        weights = primary.calibrate(base)
        z = predict(base, clean, primary.mean, primary.std)
        np.savez(folder / "prep.npz", mean=primary.mean, std=primary.std, **projection(z))
        primary.log["prep"] = sha256(folder / "prep.npz")
        save_model(folder, "warm", base, primary.log, monotonic() - start)
        print(folder.name, "calibration", primary.log["calibration"]["extra_batches"], weights, flush=True)
    if mode == "extra":
        if not all(ready(folder, name) for name in CORE):
            raise ValueError("Incomplete core run")
        secondary = trainer(2)
    for name in EXTRAS if mode == "extra" else CORE:
        if ready(folder, name):
            continue
        start = monotonic()
        worker = secondary if name.endswith("2") else primary
        model = worker.branch(base, weights, name[0])
        paths = predict(model, clean, primary.mean, primary.std)
        std = np.concatenate(paths).std(axis=0)
        if not np.isfinite(std).all() or std.min() < 1e-8:
            raise ValueError(f"Degenerate training path {folder}/{name}")
        log = worker.log["branches"][name[0]]
        log["training_std"] = std.tolist()
        save_model(folder, name, model, log, monotonic() - start)
        print(folder.name, name, round(monotonic() - start, 2), "s", flush=True)


def evaluate(fold, folder, rows, data, obs, names, verify):
    ids = fold["evaluation"]
    query = [i for i, r in enumerate(rows) if r["speaker"] == fold["held"]]
    masks = [regions(obs[ids[i]], fold["thresholds"]) for i in query]
    if (
        not ready(folder, "warm")
        or sha256(folder / "prep.npz") != json.loads((folder / "warm.json").read_text())["log"]["prep"]
    ):
        raise ValueError("Preprocessing checksum mismatch")
    with np.load(folder / "prep.npz") as saved:
        prep = dict(saved)
    for name in names:
        if not ready(folder, name):
            raise ValueError(f"Missing {folder}/{name}")
        model = restore(folder, name)
        paths = predict(model, [data["clean"][k] for k in ids], prep["mean"], prep["std"])
        values = np.concatenate(paths)
        target = folder / f"paths-{name}.npz"
        if verify:
            with np.load(target) as f:
                np.testing.assert_array_equal(f["values"], values)
                np.testing.assert_array_equal(f["ids"], ids)
                np.testing.assert_array_equal(f["lengths"], list(map(len, paths)))
        else:
            np.savez(target, ids=ids, lengths=list(map(len, paths)), values=values)
        metrics = score(fold["corpus"], fold["held"], rows, paths)
        held_paths = [paths[i] for i in query]
        screens = display(held_paths, prep)
        z = np.concatenate(held_paths).astype(np.float64)
        var = z.var(0).sum()
        if not np.isfinite(var) or var <= 0:
            raise ValueError("Invalid evaluation variance")
        metrics["retained"] = float((z @ prep["axes"].T).var(0).sum() / var)
        for arm in [name, "A-filter"] if name == "A" else [name]:
            shown = [ema(p) for p in screens] if arm == "A-filter" else screens
            result = {**metrics, **measure(held_paths, shown, masks)}
            result["hold_ms"] = int(sum(m["stable"].sum() for m in masks) * 20)
            result["nonconstant"] = bool(all(np.ptp(p[:, 0]) > 1e-8 for p in shown))
            out = folder / f"score-{arm}.json"
            if verify:
                if json.loads(out.read_text()) != result:
                    raise ValueError(f"Score discrepancy in {out}")
            else:
                atomic(out, result)


def job(fold, seed, mode, names):
    torch.set_num_threads(1)
    started = monotonic()
    folder = ROOT / ("pilot" if mode == "pilot" else "runs") / f"{fold['corpus']}-{fold['held']}-{seed}"
    folder.mkdir(exist_ok=True, parents=True)
    _, _, training, rows, sampler, _ = fold_inputs(fold["corpus"], fold["held"])
    if [r["id"] for r in training] != fold["train"] or [r["id"] for r in rows] != fold["evaluation"]:
        raise ValueError("Split changed")
    obs = observations()
    if mode in ("score", "verify"):
        data = unpack("pairs.npz", ["clean"])
        evaluate(fold, folder, rows, data, obs, names, mode == "verify")
    else:
        cols = ["clean", "corrupt1", "mask1"]
        if mode == "extra":
            cols += ["corrupt2", "mask2"]
        data = unpack("pairs.npz", cols)
        train(fold, seed, folder, sampler, data, obs, mode)
    print(folder.name, mode, "complete", round(monotonic() - started, 2), "s", flush=True)


def lock_inputs(manifest):
    base = Path(__file__).parent
    if sha256(PLAN) != manifest["plan"] or sha256(base / "smooth_regions.py") != manifest["acoustic_code"]:
        raise ValueError("Study plan or acoustic code changed")
    lock = ROOT / "lock.json"
    files = [ROOT / f for f in ("manifest.json", "pairs.npz", "observations.npz")]
    files += [
        base / f
        for f in (
            "smooth_train.py",
            "smooth_data.py",
            "speaker_folds.py",
            "fast_dtw.py",
            "smooth_run.py",
            "smooth_score.py",
        )
    ]
    record = {f.name: sha256(f) for f in files}
    if lock.exists() and json.loads(lock.read_text()) != record:
        raise ValueError("Inputs or implementation changed since pilot")
    atomic(lock, record)


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("mode", choices=("pilot", "core", "extra", "score", "verify"))
    parser.add_argument("--workers", type=int, default=4)
    parser.add_argument("--seeds", type=int, nargs="+", default=list(SEEDS), choices=SEEDS)
    parser.add_argument("--core-only", action="store_true")
    args = parser.parse_args()
    manifest = json.loads((ROOT / "manifest.json").read_text())
    lock_inputs(manifest)
    folds = manifest["folds"]
    names = CORE if args.core_only else CORE + EXTRAS
    if args.mode == "pilot":
        job(folds[0], 11, "pilot", CORE)
        return
    if not all(ready(ROOT / "pilot" / "digits-george-11", n) for n in CORE):
        raise ValueError("Complete a training-only pilot first")
    with ProcessPoolExecutor(max_workers=args.workers, mp_context=get_context("spawn")) as pool:
        for seed in args.seeds:
            futures = [pool.submit(job, fold, seed, args.mode, names) for fold in folds]
            for future in futures:
                future.result()


if __name__ == "__main__":
    main()
