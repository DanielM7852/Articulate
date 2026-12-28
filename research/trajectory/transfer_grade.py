"""Calibrate confidence and frozen transcript-only distances on separate rated clips."""

import argparse
import numpy as np

from category_study import ROUTE, SEEDS
from sentence_frames import OUT as SENT
from transfer_frames import OUT
from transfer_space import project

METHODS = ["linear", "confidence", "raw", "shared", "shared_local", "separate", "separate_local"]


def unit(x):
    return x / np.maximum(np.linalg.norm(x, axis=1, keepdims=True), 1e-8)


def distances(x, p, t, u):
    if len(np.unique(p)) != 39:
        raise ValueError("Incomplete template inventory")
    normalized = unit(x)
    means = unit(np.stack([normalized[p == i].mean(0) for i in range(39)]))
    sims = unit(t) @ means.T
    expected = sims[np.arange(len(t)), u]
    mask = (ROUTE[u, None] == ROUTE[None, :]) & (u[:, None] != np.arange(39))
    rival = np.where(mask, sims, -np.inf).max(1)
    return np.column_stack([expected, expected - rival])


def calibrate(p, c, y, train, linear=False, extra=None):
    # OLS reference, or fixed ridge with piecewise-linear confidence and phone-specific slopes.
    code = np.eye(39)[p]
    prob = c.astype(float)[:, None]
    if linear:
        design = np.hstack([code, prob])
        beta = np.linalg.lstsq(design[train], y[train], rcond=None)[0]
        return (design[~train] @ beta).clip(0, 2)
    parts = [code, prob, np.maximum(prob - np.array([0.05, 0.2, 0.5, 0.8, 0.95]), 0), code * prob]
    if extra is not None:
        parts.extend([extra, extra[:, 0:1] * code, extra[:, 1:2] * code])
    design = np.hstack(parts)
    # Standardize only continuous non-interaction columns. Rare phones shrink toward global calibration.
    for i in range(39, 45):
        a = design[train, i]
        design[:, i] = (design[:, i] - a.mean()) / max(a.std(), 1e-6)
    if extra is not None:
        for i in (84, 85):
            a = design[train, i]
            design[:, i] = (design[:, i] - a.mean()) / max(a.std(), 1e-6)
    design -= design[train].mean(0)
    prior = y[train].mean(dtype=float)
    a = design[train]
    beta = np.linalg.solve(a.T @ a + 20 * np.eye(a.shape[1]), a.T @ (y[train] - prior))
    return (prior + design[~train] @ beta).clip(0, 2)


def run(mode):
    source = "mixed" if mode == "bridge" else mode
    data = np.load(OUT / (source + ".npz"))
    n = int(data["n"])
    x, p = data["x"], data["p"]
    keep = np.ones(n, dtype=bool)
    if mode == "bridge":
        keep = np.char.startswith(data["speaker"][:n], "learner-")
        with np.load(OUT / "learner.npz") as old:
            np.testing.assert_array_equal(p[:n][keep], old["p"][: int(old["n"])])
    available = np.r_[keep, np.ones(len(p) - n, dtype=bool)]
    conf = data["conf"][n:]
    _, s = np.unique(data["speaker"][:n][keep], return_inverse=True)
    x, p = x[available], p[available]
    n = int(keep.sum())
    x = (x - x[:n].mean(0)) / np.maximum(x[:n].std(0), 1e-5)
    rated = np.load(SENT / "both" / "aligned.npz")
    y, train = rated["y"], rated["train"]
    u, c = p[n:], conf
    np.testing.assert_array_equal(u, rated["p"])
    test = ~train
    out = dict(
        y=y[test],
        speaker=rated["speaker"][test],
        phone=u[test],
        confidence_mean=np.array([c[train].mean(), c[test].mean()]),
    )
    for model in METHODS:
        predictions = []
        hits = []
        for seed in SEEDS if model not in METHODS[:3] else [11]:
            values = None
            if model not in METHODS[:2]:
                a, b = (
                    (x[:n], x[n:])
                    if model == "raw"
                    else project(
                        x[:n],
                        p[:n],
                        s,
                        x[n:],
                        u,
                        seed=seed,
                        separate=model.startswith("separate"),
                        local=model.endswith("local"),
                    )
                )
                values = distances(a, p[:n], b, u)
                hits.append((values[test, 1] > 0).mean())
            predictions.append(calibrate(u, c, y, train, linear=model == "linear", extra=values))
        out[model] = np.stack(predictions)
        if hits:
            out[model + "_hits"] = np.array(hits)
        print(mode, model, flush=True)
    np.savez(OUT / (mode + "-grades.npz"), **out)


if __name__ == "__main__":
    parser = argparse.ArgumentParser()
    parser.add_argument("mode", choices=["learner", "mixed", "bridge"])
    run(parser.parse_args().mode)
