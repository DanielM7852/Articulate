"""Two held-out speaker folds for the unsupervised 32 → 16 → 4 control."""

import csv
from pathlib import Path
import sys

import numpy as np
import torch

from abx import dtw
from losses import Autoencoder
from make_split import DATA, project, recordings


def evaluate(ref, query):
    """Within one speed, first five clips in each list are puk and last five tuk."""
    if len(ref) != 10 or len(query) != 10:
        raise ValueError("Need five takes per word for each speaker")
    errors = 0
    for i, x in enumerate(query):
        dist = np.array([dtw(x, y) for y in ref])
        puk, tuk = np.split(dist, 2)
        same, other = (puk, tuk) if i < 5 else (tuk, puk)
        diff = same[:, None] - other
        errors += np.sum(diff > 0) + 0.5 * np.sum(diff == 0)
    return errors / 250


def reconstruct(paths, seed):
    torch.manual_seed(seed)
    net = Autoencoder()
    lengths = list(map(len, paths))
    frames = torch.from_numpy(np.concatenate(paths))
    x = frames[: sum(lengths[:20])]
    weights = torch.repeat_interleave(1 / (20 * torch.Tensor(lengths[:20])), torch.tensor(lengths[:20]))
    energy = (weights * x.square().mean(1)).sum().clamp_min(1e-8)
    for _ in range(2):
        opt = torch.optim.Adam(net.parameters(), lr=0.001)
        for _ in range(500):
            opt.zero_grad(set_to_none=True)
            _, decoded = net(x)
            loss = (weights * (x - decoded).square().mean(1)).sum() / energy
            loss.backward()
            torch.nn.utils.clip_grad_norm_(net.parameters(), 1.0, error_if_nonfinite=True)
            opt.step()
    with torch.no_grad():
        return [v.numpy() for v in net.encoder(frames).split(lengths)]


def control(root):
    _, rows, clips = recordings(root)
    for held in sorted({r["speaker"] for r in rows}):
        order = sorted(
            range(len(rows)),
            key=lambda i: (
                rows[i]["speaker"] == held,
                rows[i]["speed"],
                rows[i]["prompt"],
                rows[i]["repetition"],
            ),
        )
        ordered = [clips[i] for i in order]
        assert all((rows[i]["speaker"] == held) == (j >= 20) for j, i in enumerate(order))
        features = project(ordered, 20, [4, 32])
        paths = {d: np.split(f, np.cumsum(list(map(len, ordered)))[:-1]) for d, f in features.items()}
        methods = [(str(d), "", p) for d, p in paths.items()]
        methods += [("autoencoder", seed, reconstruct(paths[32], seed)) for seed in range(5)]
        for method, seed, values in methods:
            for start, speed in ((0, "fast"), (10, "slow")):
                rate = evaluate(values[start : start + 10], values[start + 20 : start + 30])
                yield [held, method, seed, speed, 250, rate]


if __name__ == "__main__":
    torch.set_num_threads(1)
    output = list(control(DATA))
    with Path(sys.argv[1]).open("w", newline="") as f:
        writer = csv.writer(f)
        writer.writerow(["held_out", "representation", "seed", "speed", "trials", "error"])
        writer.writerows(output)
    for name in ("1024", "32", "4", "autoencoder"):
        print(name, np.mean([row[-1] for row in output if row[1] == name]))
