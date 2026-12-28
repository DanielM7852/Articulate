"""Fit transcript-only recognizers. No grade values enter training or decoding."""

import argparse
import json

import numpy as np

from category_align import align
from category_study import ROOT, distance
from sentence_frames import OUT, BASE

MODES = ("short", "long", "both", "original", "expanded")


def selected(extra, base, mode):
    if mode not in MODES:
        raise ValueError(mode)
    aux = [r for r in extra if mode in ("expanded", "both", r[2])]
    old = [r for r in base if r[2] == "train"] if mode in ("expanded", "original") else []
    # Keep evaluation recordings outside the recognizer fitting partition.
    evaluate = [r for r in base if not old or r[2] == "test"]
    fit = aux + old
    if len({r[0] for r in fit + evaluate}) != len(fit) + len(evaluate):
        raise ValueError("Repeated recording")
    if {r[1] for r in fit} & {r[1] for r in base if r[2] == "test"}:
        raise ValueError("Held-out voice used for training")
    return fit, evaluate


def windows(frames, targets, centers, probs):
    patches, confidence = [], []
    for x, t, c, q in zip(frames, targets, centers, probs, strict=True):
        if len(c) != len(t) or (np.diff(c) <= 0).any() or min(c) < 0 or max(c) >= len(x):
            raise ValueError("Invalid alignment")
        patches.append(x[np.clip(c[:, None] + np.arange(-2, 3), 0, len(x) - 1)].astype("e"))
        confidence.append(q[c, t])
    return np.concatenate(patches), np.concatenate(confidence)


def main(mode):
    index = json.loads((OUT / "index.json").read_text())
    fit, test = selected(index["extra"], index["base"], mode)
    n = len(fit)
    steps = 1680 if mode in ("expanded", "original") else 1020
    rows = fit + test
    x = [np.load((BASE if r[2] in ("train", "test") else OUT) / (r[0] + ".npy")).astype("f") for r in rows]
    t = [np.asarray(index["phones"][r[0]], dtype=np.int64) for r in rows]
    print(mode, n, sum(map(len, t[:n])), steps, flush=True)
    c, q, d = align(x, t, np.arange(len(rows)) < n, updates=steps)
    folder = OUT / mode
    folder.mkdir(exist_ok=True)
    mask = np.asarray([r[2] == "test" for r in test])
    errors = np.asarray([distance(a, b) for a, b in zip(t[n:], d[n:], strict=True)])
    counts = np.asarray(list(map(len, t[n:])))
    np.savez(
        folder / "recognition.npz",
        ids=[r[0] for r in test],
        speaker=[r[1] for r in test],
        errors=errors,
        counts=counts,
        test=mask,
        updates=steps,
        clips=n,
        phones=sum(map(len, t[:n])),
        frames=sum(map(len, x[:n])),
        words=sum(r[3] for r in fit) if mode in ("short", "long", "both") else -1,
    )
    print(mode, "test edits", errors[mask].sum(), counts[mask].sum(), flush=True)
    if mode in ("original", "expanded"):
        return
    a, b = windows(x[n:], t[n:], c[n:], q[n:])
    with np.load(ROOT / "matched" / "aligned.npz") as old:
        np.testing.assert_array_equal(np.concatenate(t[n:]), old["p"])
        np.testing.assert_array_equal(np.repeat(~mask, counts), old["train"])
        np.testing.assert_array_equal(np.repeat([r[1] for r in test], counts), old["speaker"])
        np.savez(
            folder / "aligned.npz", x=a, confidence=b, **{k: old[k] for k in ("p", "train", "speaker", "y")}
        )


if __name__ == "__main__":
    parser = argparse.ArgumentParser()
    parser.add_argument("mode", choices=MODES)
    main(parser.parse_args().mode)
