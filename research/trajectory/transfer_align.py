"""Fit two equal-step recognizers, then cache aligned transcript and grading examples."""

import argparse
import json
import numpy as np

from category_align import align
from category_study import distance
from sentence_frames import OUT as SENT, BASE
from transfer_frames import OUT


def material(mixed):
    idx = json.loads((SENT / "index.json").read_text())
    pre = [(k, "learner-" + s, SENT, idx["phones"][k]) for k, s, _, _ in idx["extra"]]
    if mixed:
        pre.extend((k, "read-" + s, OUT, p) for k, s, _, p in json.loads((OUT / "read.json").read_text()))
    grade = [(k, "learner-" + s, BASE, idx["phones"][k]) for k, s, _ in idx["base"]]
    held = [r[2] == "test" for r in idx["base"]]
    if {s for _, s, _, _ in pre} & {r[1] for r, h in zip(grade, held) if h} or len(
        {r[0] for r in pre + grade}
    ) != len(pre) + len(grade):
        raise ValueError("training overlap")
    return pre, grade, np.array(held)


def main(mode):
    pre, grade, held = material(mode == "mixed")
    rows = pre + grade
    n = len(pre)
    x = [np.load(path / (k + ".npy")).astype("f") for k, _, path, _ in rows]
    t = [np.array(p, dtype=np.int64) for _, _, _, p in rows]
    print("recognizer training", mode, n, sum(map(len, t[:n])), flush=True)
    c, q, d = align(x, t, np.arange(len(rows)) < n, updates=2040)
    err = np.array([distance(a, b) for a, b in zip(t[n:], d[n:], strict=True)])
    counts = np.array(list(map(len, t[n:])))
    print("test edits", err[held].sum(), counts[held].sum(), flush=True)
    means = []
    for frames, center in zip(x, c, strict=True):
        at = np.clip(center[:, None] + np.arange(-1, 2), 0, len(frames) - 1)
        means.append(frames[at].astype("e").astype("f").mean(1))
    conf = np.concatenate([prob[pos, seq] for prob, pos, seq in zip(q, c, t, strict=True)])
    sizes = list(map(len, t))
    with np.load(SENT / "both" / "aligned.npz") as old:
        np.testing.assert_array_equal(np.concatenate(t[n:]), old["p"])
        np.testing.assert_array_equal(np.repeat(held, counts), ~old["train"])
        np.testing.assert_array_equal(
            np.repeat([s.removeprefix("learner-") for _, s, _, _ in grade], counts), old["speaker"]
        )
    np.savez(
        OUT / (mode + ".npz"),
        x=np.concatenate(means),
        p=np.concatenate(t),
        conf=conf,
        speaker=np.repeat([s for _, s, _, _ in rows], sizes),
        n=sum(sizes[:n]),
        errors=err[held],
        test_speaker=[r[1] for r, b in zip(grade, held) if b],
        counts=counts[held],
    )


if __name__ == "__main__":
    parser = argparse.ArgumentParser()
    parser.add_argument("mode", choices=["learner", "mixed"])
    main(parser.parse_args().mode)
