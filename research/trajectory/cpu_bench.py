"""Time the cached CVC pilot on Linux. Both speakers participate, so this is NOT evaluation."""

import argparse
import copy
import hashlib
import json
import random
import resource
import time
from collections import defaultdict
from pathlib import Path

import numpy as np
import torch
from sklearn.decomposition import PCA

from losses import Autoencoder, normalized_mse, ranking_loss


def load_cache(root):
    manifest = root / "cvc/manifest.json"
    run = json.loads((root / "cvc/results.json").read_text())
    if hashlib.sha256(manifest.read_bytes()).hexdigest() != run["source"]["manifest_sha256"]:
        raise ValueError("Stale results. Re-run the pilot on the current manifest.")
    directory = root / "frames" / run["model"]["cache_key"]
    rows = {row["id"]: row for row in json.loads(manifest.read_text())}
    groups = defaultdict(list)
    clips = []
    for key in run["ids"]:
        row = rows[key]
        groups[row["speaker"], row["speed"], row["prompt"]].append(len(clips))
        with np.load(directory / (row["sha256"] + ".npz"), allow_pickle=False) as saved:
            clips.append(saved["frames"].astype(np.float64))
    if len(groups) != 8 or any(len(cell) != 5 for cell in groups.values()):
        raise ValueError("Expected five repetitions per speaker, speed and prompt in the CVC pilot")
    x = np.concatenate(clips)
    scale = x.std(axis=0)
    scale[scale == 0] = 1
    x = (x - x.mean(axis=0)) / scale
    pca = PCA(n_components=32, svd_solver="randomized", random_state=0).fit(x)
    return torch.from_numpy(pca.transform(x).astype(np.float32)), list(map(len, clips)), groups


def sample_batches(groups, steps, seed):
    rng = random.Random(seed)
    for _ in range(steps):
        batch = []
        for (speaker, speed, prompt), cell in sorted(groups.items()):
            other = "male" if speaker == "female" else "female"
            contrast = "puk" if prompt == "tuk" else "tuk"
            for _ in range(2):
                batch.append(
                    (
                        rng.choice(cell),
                        rng.choice(groups[other, speed, prompt]),
                        rng.choice(groups[other, speed, contrast]),
                    )
                )
        yield batch


def benchmark(root, steps, seed):
    torch.set_num_threads(1)
    torch.manual_seed(seed)
    start = time.perf_counter()
    x, lengths, groups = load_cache(root)
    energy = torch.stack([c.square().mean() for c in x.split(lengths)]).mean().item()
    model = Autoencoder()
    opt = torch.optim.Adam(model.parameters(), lr=1e-3)
    output = dict(
        clips=len(lengths),
        frames=len(x),
        parameters=sum(p.numel() for p in model.parameters()),
        steps_per_phase=steps,
        triplets_per_step=16,
        seed=seed,
        setup_s=time.perf_counter() - start,
    )

    def phase(name, net, optimizer, weight):
        start = time.perf_counter()
        for batch in sample_batches(groups, steps, seed):
            optimizer.zero_grad(set_to_none=True)
            z, rec = net(x)
            loss = 0.0
            if weight:
                # Each clip contributes equally regardless of length.
                loss = (
                    weight
                    * torch.stack(
                        [
                            normalized_mse(r, c, energy)
                            for r, c in zip(rec.split(lengths), x.split(lengths), strict=True)
                        ]
                    ).mean()
                )
            if name in ("ranking", "combined"):
                paths = z.split(lengths)
                loss = (
                    loss
                    + torch.stack([ranking_loss(paths[i], paths[j], paths[k]) for i, j, k in batch]).mean()
                )
            if not torch.isfinite(loss):
                raise ValueError("Nonfinite training loss")
            loss.backward()
            optimizer.step()
        output[name + "_s"] = time.perf_counter() - start

    phase("warmup", model, opt, 1.0)
    for name, weight in [("reconstruction", 1.0), ("ranking", 0.0), ("combined", 0.1)]:
        branch = copy.deepcopy(model)
        phase(name, branch, torch.optim.Adam(branch.parameters(), lr=1e-3), weight)
    output["max_rss_mib"] = resource.getrusage(resource.RUSAGE_SELF).ru_maxrss / 1024
    return output


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument(
        "--root", type=Path, default=Path(__file__).resolve().parents[2] / ".data/trajectory"
    )
    parser.add_argument("--steps", type=int, default=100)
    parser.add_argument("--seed", type=int, default=0)
    args = parser.parse_args()
    if args.steps <= 0:
        parser.error("--steps must be positive")
    print(json.dumps(benchmark(args.root, args.steps, args.seed), indent=2))
