"""Freeze the offline study inputs, speaker folds and training-only thresholds."""

import json
from pathlib import Path
import platform

import numpy as np
import torch

from pilot import DATA, sha256, write
from smooth_data import inventory, ROOT
from smooth_regions import acoustic, regions, thresholds
from speaker_folds import fold_inputs

PLAN = Path(__file__).resolve().parents[1] / "Articulate_Progress/Trajectory-smoothness-8h.md"
SEEDS = (11, 23, 47)


def freeze():
    rows, audio, labeled, cache = inventory()
    ids = sorted(audio)
    observations = {key: acoustic(audio[key]) for key in ids}
    folds = []
    for corpus in ("digits", "cvc"):
        for held in sorted({r["speaker"] for r in rows if ("digit" in r) == (corpus == "digits")}):
            _, meta, train, evaluation, _, _ = fold_inputs(corpus, held)
            keys = [r["id"] for r in train]
            val = [r["id"] for r in evaluation]
            if (
                set(keys) - labeled
                or set(val) & labeled
                or len(set(keys + val)) != len(keys + val)
                or any(r["speaker"] == held for r in train)
                or len(train) != (250 if corpus == "digits" else 216)
                or len(evaluation) != (350 if corpus == "digits" else 144)
                or meta["model"]["cache_key"] != cache
            ):
                raise ValueError(f"Invalid split for {held}")
            limits = thresholds([observations[key] for key in keys])
            masks = [regions(observations[key], limits) for key in keys]
            print(corpus, held, limits, sum(m["stable"].any() for m in masks), "training clips with holds")
            folds.append(dict(corpus=corpus, held=held, train=keys, evaluation=val, thresholds=limits))
            if held == "female":
                # Predetermined training-only inspection, two speeds per prompt.
                for prompt in ("puk", "tal", "sig", "sum", "hal", "mis"):
                    for speed in ("fast", "slow"):
                        i = next(
                            i for i, r in enumerate(train) if r["prompt"] == prompt and r["speed"] == speed
                        )
                        mask, obs = masks[i], observations[keys[i]]
                        print(
                            keys[i],
                            "".join(
                                "!"
                                if event
                                else ("V" if voiced else "U")
                                if stable
                                else "."
                                if active
                                else " "
                                for event, voiced, stable, active in zip(
                                    mask["event"], mask["voiced"], mask["stable"], obs["active"], strict=True
                                )
                            ),
                        )
    manifest = dict(
        folds=folds,
        seeds=SEEDS,
        plan=sha256(PLAN),
        cache_key=cache,
        python=platform.python_version(),
        numpy=np.__version__,
        torch=torch.__version__,
        hashes={
            f: sha256(DATA / f)
            for f in (
                "fsdd-1.0.10.zip",
                "ucla-cvc.zip",
                "model/wavlm/pytorch_model.bin",
                "digits/manifest.json",
                "many/split.json",
                "cvc/manifest.json",
            )
        },
        acoustic_code=sha256(Path(acoustic.__code__.co_filename)),
    )
    ROOT.mkdir(exist_ok=True)
    target = ROOT / "manifest.json"
    if target.exists() and json.loads(target.read_text()) != json.loads(json.dumps(manifest)):
        raise ValueError("Manifest changed. Use a new output directory.")
    np.savez(
        ROOT / "observations.npz",
        ids=ids,
        lengths=[len(observations[k]["active"]) for k in ids],
        **{k: np.concatenate([observations[i][k] for i in ids]) for k in ("change", "active", "voiced")},
    )
    write(target, manifest)


if __name__ == "__main__":
    freeze()
