"""Offline CVC alignment experiment; these are not learner outcomes.

Offline DTW is unconstrained and uses the entire query. Same-suffix trials share
queries across contrasts, so their accuracy observations are not independent.
All frame distances use features standardized on the training fold; display
coordinates use the frozen warm-up projection without clipping or query scaling.
"""

import csv
from itertools import combinations
import json

import numpy as np
import torch

from pilot import DATA, sha256
from smooth_data import ROOT
from smooth_run import display, ready, restore, unpack
from smooth_setup import SEEDS
from smooth_train import predict
from speak_alignment import offline_progress, progress
from speaker_folds import fold_inputs

MODES = ("time", "online", "offline")
CHANNELS = ("height_mae", "radius_mae", "colour_mae")


def select(training, evaluation, held):
    """Select the training-only fast reference takes and held fourth queries."""
    prompts = sorted({r["prompt"] for r in training})
    refs = {
        p: sorted(
            (r for r in training if r["speaker"] != held and r["speed"] == "fast" and r["prompt"] == p),
            key=lambda r: r["repetition"],
        )
        for p in prompts
    }
    queries = {(r["speed"], r["prompt"]): r for r in evaluation if r["speaker"] == held}
    if (
        held not in ("female", "male")
        or len(prompts) != 36
        or any(len(v) != 3 for v in refs.values())
        or len(queries) != 72
        or set(queries) != {(s, p) for s in ("fast", "slow") for p in prompts}
        or len({r["speaker"] for group in refs.values() for r in group}) != 1
    ):
        raise ValueError("Unexpected CVC split")
    pairs = [(a, b) for a, b in combinations(prompts, 2) if a[1:] == b[1:]]
    if len(pairs) != 27:
        raise ValueError("Expected 27 same-suffix contrasts")
    return refs, queries, pairs


def reference(features, screens):
    """Align other takes onto the first take's timeline (template is query)."""
    aligned = [screens[0]]
    for x, screen in zip(features[1:], screens[1:], strict=True):
        aligned.append(screen[offline_progress(x, features[0])])
    stack = np.stack(aligned)
    return stack.mean(axis=0), stack[:, :, 0].min(axis=0), stack[:, :, 0].max(axis=0)


def indices(mode, template, query):
    if mode == "time":
        return np.minimum(np.arange(len(query)), len(template) - 1)
    if mode == "online":
        return progress(template, query)
    if mode == "offline":
        return offline_progress(template, query)
    raise ValueError(mode)


def metrics(template, query, target, low, high, screen, mode):
    idx = indices(mode, template, query)
    errors = np.abs(screen - target[idx]).mean(axis=0)
    return dict(zip(CHANNELS, map(float, errors), strict=True)) | {
        "all_mae": float(errors.mean()),
        "within_band": float(np.mean((screen[:, 0] >= low[idx]) & (screen[:, 0] <= high[idx]))),
        "final_progress": float(idx[-1] / (len(template) - 1)) if len(template) > 1 else 1.0,
        "duration_ratio": len(query) / len(template),
        "full_distance": float(np.abs(query - template[idx]).mean()),
    }


def summarize(rows):
    output = []
    for held in ("female", "male"):
        for seed in SEEDS:
            for mode in MODES:
                for speed in ("fast", "slow"):
                    group = [
                        r
                        for r in rows
                        if (r["held"], r["seed"], r["mode"], r["speed"]) == (held, seed, mode, speed)
                    ]
                    matches = [r for r in group if r["matching"]]
                    lookup = {(r["query"], r["target"]): r for r in group}
                    if len(group) != 90 or len(matches) != 36 or len(lookup) != len(group):
                        raise ValueError("Incomplete contrast rows")
                    result = dict(held=held, seed=seed, mode=mode, speed=speed)
                    for key in (*CHANNELS, "all_mae", "within_band", "final_progress"):
                        result[key] = float(np.mean([r[key] for r in matches]))
                    for key, name in (
                        ("all_mae", "accuracy_all"),
                        ("height_mae", "accuracy_height"),
                        ("full_distance", "accuracy_full"),
                    ):
                        alternatives = [r for r in group if not r["matching"]]
                        credits = []
                        for alt in alternatives:
                            correct = lookup[alt["query"], alt["query_prompt"]][key]
                            credits.append((correct < alt[key]) + 0.5 * (correct == alt[key]))
                        result[name] = float(np.mean(credits))
                    output.append(result)
    return output


def write_csv(path, rows):
    path.parent.mkdir(parents=True, exist_ok=True)
    temp = path.with_suffix(".tmp")
    with temp.open("w", newline="") as stream:
        writer = csv.DictWriter(stream, fieldnames=list(rows[0]))
        writer.writeheader()
        writer.writerows(rows)
    temp.replace(path)


def main(arm="A"):
    from adaptive_eval import gates, apply_filter
    from adaptive_run import OUT
    from smooth_run import observations

    audio = unpack("pairs.npz", ("audio",))["audio"]
    obs = observations()
    torch.set_num_threads(1)
    manifest = json.loads((ROOT / "manifest.json").read_text())
    data = unpack("pairs.npz", ("clean",))["clean"]
    rows = []
    for held in ("female", "male"):
        fold = next(f for f in manifest["folds"] if f["corpus"] == "cvc" and f["held"] == held)
        _, _, training, evaluation, _, _ = fold_inputs("cvc", held)
        if [r["id"] for r in training] != fold["train"] or [r["id"] for r in evaluation] != fold[
            "evaluation"
        ]:
            raise ValueError("Split changed")
        refs, queries, pairs = select(training, evaluation, held)
        coefficients = (
            {
                k: gates(obs[k], audio[k], fold["thresholds"][0])[arm]
                for k in fold["train"] + fold["evaluation"]
            }
            if arm in ("G50", "G70", "Past50")
            else {}
        )
        for seed in SEEDS:
            folder = ROOT / "runs" / f"cvc-{held}-{seed}"
            if (
                not ready(folder, "warm")
                or not ready(folder, "A")
                or sha256(folder / "prep.npz")
                != json.loads((folder / "warm.json").read_text())["log"]["prep"]
            ):
                raise ValueError(f"Missing or corrupt model/preprocessing: {folder}")
            with np.load(folder / "prep.npz") as saved:
                prep = dict(saved)
            selected = [r for group in refs.values() for r in group] + list(queries.values())
            ids = [r["id"] for r in selected]
            features = {k: (data[k] - prep["mean"]) / prep["std"] for k in ids}
            with torch.inference_mode():
                source, model = (OUT / "runs" / folder.name, arm) if arm == "P2.5" else (folder, "A")
                if not ready(source, model):
                    raise ValueError("Missing branch")
                paths = predict(restore(source, model), [data[k] for k in ids], prep["mean"], prep["std"])
            screens = dict(zip(ids, display(paths, prep), strict=True))
            if coefficients:
                screens = {k: apply_filter(v, coefficients[k]) for k, v in screens.items()}
            targets = {}
            for p, group in refs.items():
                keys = [r["id"] for r in group]
                targets[p] = (
                    features[keys[0]],
                    *reference([features[k] for k in keys], [screens[k] for k in keys]),
                )
            alternatives = {p: set() for p in refs}
            for a, b in pairs:
                alternatives[a].add(b)
                alternatives[b].add(a)
            for (speed, prompt), query in queries.items():
                qid = query["id"]
                for target in sorted({prompt} | alternatives[prompt]):
                    template, mean, low, high = targets[target]
                    for mode in MODES:
                        row = dict(
                            held=held,
                            seed=seed,
                            mode=mode,
                            speed=speed,
                            query=qid,
                            query_prompt=prompt,
                            target=target,
                            matching=prompt == target,
                        )
                        row.update(metrics(template, features[qid], mean, low, high, screens[qid], mode))
                        rows.append(row)
            print(held, seed, "complete", flush=True)
    if arm != "A":
        write_csv(OUT / f"alignment_{arm}.csv", summarize(rows))
        return
    write_csv(DATA / "adaptive" / "alignment.csv", rows)
    write_csv(DATA / "adaptive" / "alignment_summary.csv", summarize(rows))


if __name__ == "__main__":
    import argparse

    parser = argparse.ArgumentParser()
    parser.add_argument("--extensions", action="store_true")
    if parser.parse_args().extensions:
        for name in ("G50", "G70", "Past50", "P2.5"):
            main(name)
    else:
        main()
