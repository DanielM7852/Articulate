"""Export matched speaker results and an offline replay for the smoothness pilot."""

import csv
from collections import defaultdict
import hashlib
import json
from pathlib import Path
from statistics import mean

import numpy as np

from pilot import DATA
from smooth_regions import acoustic, ema, regions
from smooth_replay import export, METHODS
from smooth_run import ROOT, SEEDS, EXTRAS, display, observations, predict, restore, unpack
from speak_replay import load_audio
from speaker_folds import fold_inputs

OUT = Path(__file__).resolve().parents[1] / "Articulate_Progress"
ARMS = METHODS + EXTRAS


def table(name, records):
    with (OUT / f"Smoothness-{name}.csv").open("w", newline="") as f:
        writer = csv.DictWriter(f, fieldnames=records[0].keys())
        writer.writeheader()
        writer.writerows(records)


def aggregate(rows, keys):
    groups = defaultdict(list)
    for r in rows:
        groups[tuple(r[k] for k in keys)].append(r)
    results = []
    for labels, group in groups.items():
        result = dict(zip(keys, labels, strict=True))
        for k in rows[0]:
            if k in ("corpus", "seed", "held", "arm"):
                continue
            values = [r[k] for r in group if r[k] is not None]
            result[k] = mean(values) if values else None
        results.append(result)
    return results


def summarize(folds):
    runs, prompts, calibration = [], [], []
    for fold in folds:
        corpus, held = fold["corpus"], fold["held"]
        for seed in SEEDS:
            folder = ROOT / "runs" / f"{corpus}-{held}-{seed}"
            cal = json.loads((folder / "warm.json").read_text())["log"]["calibration"]
            calibration.append(
                dict(
                    corpus=corpus,
                    held=held,
                    seed=seed,
                    **cal["weights"],
                    raw_rank_median=float(np.median(cal["original_rank"])),
                    extra_batches=cal["extra_batches"],
                    rank=cal["medians"]["rank"],
                )
            )
            for arm in ARMS:
                meta = dict(corpus=corpus, held=held, seed=seed, arm=arm)
                result = json.loads((folder / f"score-{arm}.json").read_text())
                for kind in ("by_prompt", "pairs"):
                    for label, value in result.pop(kind).items():
                        prompts.append(dict(**meta, kind=kind, label=label, accuracy=value))
                runs.append(dict(**meta, **result))
    speakers = aggregate(runs, ("corpus", "held", "arm"))
    totals = aggregate(speakers, ("corpus", "arm"))
    for corpus in ("digits", "cvc"):
        base = {r["held"]: r for r in speakers if r["corpus"] == corpus and r["arm"] == "A"}
        if len(base) != (6 if corpus == "digits" else 2):
            raise ValueError("Incomplete speaker panel")
        for r in speakers:
            if r["corpus"] == corpus:
                for k in ("hold_clips", "hold_frames", "events", "hold_ms"):
                    if r[k] != base[r["held"]][k]:
                        raise ValueError("Unmatched acoustic regions")
        a = next(r for r in totals if r["corpus"] == corpus and r["arm"] == "A")
        for r in totals:
            if r["corpus"] != corpus:
                continue
            members = [x for x in speakers if x["corpus"] == corpus and x["arm"] == r["arm"]]
            paired = [(x["jitter"], base[x["held"]]["jitter"]) for x in members if x["jitter"] is not None]
            r["hold_folds"] = len(paired)
            r["wins"] = sum(x < y for x, y in paired)
            r["adequate"] = all(x["hold_clips"] >= 10 and x["events"] >= 10 for x in members)
            r["jitter_reduction"] = 1 - r["jitter"] / a["jitter"] if a["jitter"] else None
            r["movement_kept"] = r["movement"] / a["movement"] if a["movement"] else None
            r["range_kept"] = r["height_range"] / a["height_range"]
            r["delay_change_ms"] = r["delay_ms"] - a["delay_ms"] if a["delay_ms"] is not None else None
            r["accuracy_pp"] = 100 * (r["accuracy"] - a["accuracy"])
            r["onset_pp"] = 100 * (r["onset"] - a["onset"]) if corpus == "cvc" else None
            print(
                corpus,
                r["arm"],
                *(
                    round(r[k], 4) if r[k] is not None else "-"
                    for k in (
                        "jitter_reduction",
                        "wins",
                        "accuracy_pp",
                        "onset_pp",
                        "movement_kept",
                        "delay_change_ms",
                        "range_kept",
                        "adequate",
                    )
                ),
            )
    table("runs", runs)
    table("folds", speakers)
    table("means", totals)
    table("prompts", prompts)
    table("calibration", calibration)
    return speakers


def replay(manifest):
    # All examples use the same seed and display, fitted on the male UCLA training takes.
    fold = next(f for f in manifest["folds"] if f["held"] == "female")
    folder = ROOT / "runs" / "cvc-female-11"
    with np.load(folder / "prep.npz") as saved:
        prep = dict(saved)
    audio = load_audio()
    titles = dict(us="Speak · US", uk="Speak · UK", slow="Speak · slowed", seek="Seek · comparison")
    features = {}
    for key, samples in audio.items():
        digest = hashlib.sha256(samples.tobytes()).hexdigest()
        with np.load(DATA / "speak/frames" / manifest["cache_key"] / (digest + ".npz")) as saved:
            features[key] = saved["frames"]
    cache = unpack("pairs.npz", ("audio", "clean"))
    rows = fold_inputs("cvc", "female")[3]
    for speed in ("fast", "slow"):
        for prompt in ("puk", "tuk", "kal", "tal", "mis", "sig"):
            row = next(
                r for r in rows if r["speaker"] == "female" and r["speed"] == speed and r["prompt"] == prompt
            )
            key = row["id"]
            audio[key], features[key] = cache["audio"][key], cache["clean"][key]
            titles[key] = f"{prompt} · {speed} · UCLA"
    paths = {}
    for arm in METHODS:
        if arm == "A-filter":
            paths[arm] = [ema(p) for p in paths["A"]]
        else:
            z = predict(restore(folder, arm), list(features.values()), prep["mean"], prep["std"])
            paths[arm] = display(z, prep)
    examples = []
    stored = observations()
    for i, (key, samples) in enumerate(audio.items()):
        obs = stored[key] if key in stored else acoustic(samples)
        masks = regions(obs, fold["thresholds"])
        detail = {
            "us": "Dictionary reference",
            "uk": "Second dictionary reference",
            "slow": "Same US source, slowed to 68% speed",
            "seek": "Separate word illustrating the missing /p/ contrast",
        }.get(key, f"Held-out recording · {key}")
        examples.append(
            dict(
                id=key,
                label=titles[key],
                detail=detail,
                audio=samples,
                displays={a: v[i] for a, v in paths.items()},
                stable=masks["stable"],
                event=masks["event"],
            )
        )
    export(OUT / "Smoothness.html", examples)


if __name__ == "__main__":
    manifest = json.loads((ROOT / "manifest.json").read_text())
    summarize(manifest["folds"])
    replay(manifest)
