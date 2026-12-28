"""Render the same five comparisons and frozen axes for every held UCLA reading."""

import json
from pathlib import Path

import numpy as np

from adaptive_eval import gates, apply_filter
from adaptive_run import baseline, folder_for, study
from adaptive_summary import REPORT, read
from smooth_replay import _audio_url
from smooth_run import observations, regions, display, unpack
from speaker_folds import fold_inputs


def main():
    examples = []
    fold = next(f for f in study() if f["held"] == "female")
    prep, _ = baseline(fold, 11)
    _, folder = folder_for(fold, 11)
    obs = observations()
    audio = unpack("pairs.npz", ["audio"])["audio"]
    paths = {}
    for arm in ("A", "S2.5", "P2.5"):
        with np.load(folder / f"paths-{arm}.npz") as f:
            paths[arm] = dict(
                zip(
                    f["ids"].tolist(),
                    display(np.split(f["values"], np.cumsum(f["lengths"])[:-1]), prep),
                    strict=True,
                )
            )
    for r in fold_inputs("cvc", "female")[3]:
        if r["speaker"] != "female":
            continue
        k = r["id"]
        mask = regions(obs[k], fold["thresholds"])
        gate = gates(obs[k], audio[k], fold["thresholds"][0])
        d = {a: values[k] for a, values in paths.items()}
        for arm in ("Fixed12", "G50", "G70", "Past50", "Fixed50"):
            d[arm] = apply_filter(d["A"], gate[arm])
        examples.append(
            dict(
                label=r["prompt"] + " · " + r["speed"],
                audio=_audio_url(audio[k]),
                paths={a: v.round(5).tolist() for a, v in d.items()},
                hold=mask["stable"].tolist(),
                event=mask["event"].tolist(),
                seconds=len(audio[k]) / 16000,
            )
        )
    examples.sort(key=lambda e: (e["label"] != "sig · slow", e["label"]))
    data = dict(examples=examples, means=read(REPORT / "Adaptive-means.csv"))
    template = Path(__file__).with_name("adaptive_replay.html").read_text()
    (REPORT / "Adaptive.html").write_text(
        template.replace("__DATA__", json.dumps(data, allow_nan=False).replace("<", "\\u003c"))
    )


if __name__ == "__main__":
    main()
