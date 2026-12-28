"""Compare fixed and gated filters with trained projections, on original and extra takes."""

import argparse
from concurrent.futures import ProcessPoolExecutor
import json
from multiprocessing import get_context

import numpy as np
import torch

from adaptive_fit import weights
from adaptive_run import BRANCHES, OUT, SEEDS, baseline, folder_for, lock, study
from pilot import sha256
from smooth_run import atomic, display, measure, observations, predict, ready, regions, restore, unpack
from smooth_score import _distances, score
from speaker_folds import fold_inputs

FILTERS = ("Fixed12", "Fixed50", "G35", "G50", "G70", "Past50", "Future50", "Shift50")
ARMS = ("A",) + BRANCHES + FILTERS


def past_observation(samples):
    """Reproduce the spectral measure with activity relative to peak-so-far RMS."""
    frames = np.lib.stride_tricks.sliding_window_view(samples.astype(float), 400)[::320]
    rms = np.sqrt(np.mean(frames**2, axis=1))
    active = (rms > 0) & (rms >= np.maximum.accumulate(rms) * 10 ** (-35 / 20))
    mag = np.abs(np.fft.rfft(frames * np.hanning(400), axis=1))
    mag /= np.maximum(np.linalg.norm(mag, axis=1, keepdims=True), 1e-20)
    change = np.r_[np.nan, np.linalg.norm(np.diff(mag, axis=0), axis=1)]
    change[1:][~(active[1:] & active[:-1])] = np.nan
    return dict(change=change, active=active)


def gates(obs, audio, tau):
    w = weights(obs, tau, 0)
    past = weights(past_observation(audio), tau, 0)
    return dict(
        Fixed12=np.full(len(w), 0.125),
        Fixed50=np.full(len(w), 0.5),
        G35=0.35 * w,
        G50=0.5 * w,
        G70=0.7 * w,
        Past50=0.5 * past,
        Future50=0.5 * weights(obs, tau, 2),
        Shift50=0.5 * np.roll(w, len(w) // 2),
    )


def apply_filter(path, gate):
    if len(path) != len(gate) or not np.all((gate >= 0) & (gate <= 1)):
        raise ValueError("Invalid per-frame filter")
    d = path.copy()
    for t in range(1, len(d)):
        g = float(gate[t])
        d[t] = (1 - g) * path[t] + g * d[t - 1]
    return d


def extra_data(held):
    with np.load(OUT / "extension.npz") as f:
        ids = f["ids"].tolist()
        lengths = f["lengths"]
        ii = [i for i, k in enumerate(ids) if k.split("_")[1] == held]
        if len(ii) != 390:
            raise ValueError("Expected all 39 additional takes per digit")
        result = {}
        for key in ("clean", "audio", "change", "active", "voiced"):
            split = np.split(f[key], np.cumsum(f["audio_lengths"] if key == "audio" else lengths)[:-1])
            result[key] = {ids[i]: split[i].copy() for i in ii}
    return result


def extra_match(references, paths, labels):
    # Each of five voices supplies ten candidate labels in numeric order.
    if len(references) != 50 or len(paths) != len(labels) or not paths:
        raise ValueError("Invalid 10-way trial")
    pairs = [(50 + i, j) for i in range(len(paths)) for j in range(50)]
    values = [p.astype(float) for p in references + paths]
    d = _distances(values, pairs).reshape(len(paths), 5, 10)
    tied = d == d.min(-1, keepdims=True)
    correct = np.take_along_axis(tied, np.asarray(labels)[:, None, None], axis=2)[:, :, 0]
    return float((correct / tied.sum(-1)).mean())


def panel(fold, seed, verify=False):
    torch.set_num_threads(1)
    c, h = fold["corpus"], fold["held"]
    old, folder = folder_for(fold, seed)
    cfg = json.loads((folder / "config.json").read_text())
    for name, digest in cfg["inputs"].items():
        if sha256((OUT if name == "fit-lock.json" else old) / name) != digest:
            raise ValueError("Training inputs changed")
    prep, _ = baseline(fold, seed)
    features = unpack("pairs.npz", ["clean", "audio"])
    obs = observations()
    rows = fold_inputs(c, h)[3]
    indices = [i for i, r in enumerate(rows) if r["speaker"] == h]
    keys = fold["evaluation"]
    if keys != [r["id"] for r in rows]:
        raise ValueError("Split changed")
    panels = {c: [keys[i] for i in indices]}
    if c == "digits":
        ext = extra_data(h)
        extra = sorted(ext["clean"])
        if set(extra) & set(features["clean"]):
            raise ValueError("Extension overlap")
        panels["extra"] = extra
        for k in extra:
            obs[k] = {name: ext[name][k] for name in ("active", "voiced", "change")}
        for name in ("clean", "audio"):
            features[name].update(ext[name])
    masks = {k: [regions(obs[i], fold["thresholds"]) for i in ids] for k, ids in panels.items()}
    filters = {
        k: [gates(obs[i], features["audio"][i], fold["thresholds"][0]) for i in ids]
        for k, ids in panels.items()
    }
    results = []
    allkeys = keys + panels.get("extra", [])
    inputs = [features["clean"][i] for i in allkeys]
    for name in ("A",) + BRANCHES:
        source = old if name == "A" else folder
        if not ready(source, name):
            raise ValueError(f"Missing {source}/{name}")
        z = predict(restore(source, name), inputs, prep["mean"], prep["std"])
        if name == "A":
            with np.load(old / "paths-A.npz") as saved:
                np.testing.assert_array_equal(saved["values"], np.concatenate(z[: len(keys)]))
        pathfile = folder / f"paths-{name}.npz"
        if verify:
            with np.load(pathfile) as saved:
                np.testing.assert_array_equal(saved["values"], np.concatenate(z))
                np.testing.assert_array_equal(saved["ids"], allkeys)
                np.testing.assert_array_equal(saved["lengths"], list(map(len, z)))
        else:
            np.savez(pathfile, ids=allkeys, values=np.concatenate(z), lengths=list(map(len, z)))
        matching = score(c, h, rows, z[: len(keys)])
        for corpus, ids in panels.items():
            held_paths = z[len(keys) :] if corpus == "extra" else [z[i] for i in indices]
            if corpus == "extra":
                if [r["digit"] for r in rows[:50]] != list(range(10)) * 5:
                    raise ValueError("Reference order")
                accuracy = extra_match(z[:50], held_paths, [int(i.split("_")[0]) for i in ids])
            else:
                accuracy = matching["accuracy"]
            paths = display(held_paths, prep)
            for arm in (name,) + FILTERS if name == "A" else (name,):
                shown = (
                    paths
                    if arm == name
                    else [apply_filter(p, g[arm]) for p, g in zip(paths, filters[corpus], strict=True)]
                )
                stats = measure(held_paths, shown, masks[corpus])
                if not all(np.ptp(p[:, 0]) > 1e-8 for p in shown):
                    raise ValueError("Flat height")
                if corpus != "extra" and arm in ("A", "Fixed50"):
                    prior = json.loads(
                        (old / ("score-A.json" if arm == "A" else "score-A-filter.json")).read_text()
                    )
                    if any(stats[k] != prior[k] for k in stats) or accuracy != prior["accuracy"]:
                        raise ValueError("Prior metric mismatch")
                results.append(
                    dict(
                        panel=corpus,
                        held=h,
                        seed=seed,
                        arm=arm,
                        clips=len(ids),
                        accuracy=accuracy,
                        onset=matching["onset"],
                        **stats,
                    )
                )
    target = folder / "metrics.json"
    if verify:
        if json.loads(target.read_text()) != results:
            raise ValueError("Results changed")
    else:
        atomic(target, results)
    print(folder.name, "verified" if verify else "scored", len(results), flush=True)


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--workers", type=int, default=3)
    parser.add_argument("--seeds", nargs="+", type=int, choices=SEEDS, default=list(SEEDS))
    parser.add_argument("--verify", action="store_true")
    args = parser.parse_args()
    lock()
    if sha256(OUT / "extension.npz") != json.loads((OUT / "extension.json").read_text())["sha256"]:
        raise ValueError("Extension drift")
    with ProcessPoolExecutor(max_workers=args.workers, mp_context=get_context("spawn")) as pool:
        for seed in args.seeds:
            jobs = [pool.submit(panel, f, seed, args.verify) for f in study()]
            for job in jobs:
                job.result()
