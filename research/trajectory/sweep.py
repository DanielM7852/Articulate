"""Small CPU sweeps with held-out takes and fixed training budgets."""

import argparse
import copy
import hashlib
import json
from pathlib import Path
import random
import resource
import time

import numpy as np
import torch
from torch import nn
from fast_dtw import batch_rank, _paths


class Gate(nn.Module):
    def __init__(self, d, h):
        super().__init__()
        self.pair = nn.Linear(d, 2 * h)

    def forward(self, x):
        a, b = self.pair(x).chunk(2, dim=-1)
        return nn.functional.silu(a) * b


def mlp(d, widths, out, gated):
    layers = []
    for h in widths:
        layers.extend([Gate(d, h)] if gated else [nn.Linear(d, h), nn.GELU()])
        d = h
    return nn.Sequential(*layers, nn.Linear(d, out))


def jobs(dims, seeds):
    for seed in seeds:
        for h in [(16,), (64,), (11,), (128, 64), (256, 64), (128, 256, 64)]:
            for gated in (False, True):
                if h == (11,) and not gated:
                    continue
                for wd in (False, True):
                    for dim in dims:
                        yield dim, h, gated, wd, seed


def triplets(seed, steps):
    rng = random.Random(seed)
    for _ in range(steps):
        yield [
            (3 * k + rng.randrange(3), 3 * (k ^ 4) + rng.randrange(3), 3 * (k ^ 5) + rng.randrange(3))
            for k in range(8)
            for _ in range(2)
        ]


def score(paths, distance=None):
    """Eight cells in speaker / speed / onset order, two unseen takes in each."""
    if len(paths) != 16:
        raise ValueError("Expected 16 held-out takes")
    pairs = np.array(
        [(i, 2 * ((i // 2) ^ 4) + j) for i in range(16) for j in range(2)]
        + [(i, 2 * ((i // 2) ^ 5) + j) for i in range(16) for j in range(2)],
        dtype=np.int64,
    )
    if distance:
        values = np.array([distance(paths[i], paths[j]) for i, j in pairs])
    else:
        x = np.concatenate(paths).astype(np.float64)
        off = np.cumsum([0] + [len(p) for p in paths])
        a, b, _, counts = _paths(x, off, pairs)
        values = np.add.reduceat(np.linalg.norm(x[a] - x[b], axis=1), np.cumsum(counts) - counts) / counts
    if not np.isfinite(values).all():
        raise FloatingPointError("Nonfinite distance")
    same, other = values.reshape(2, 16, 2)
    delta = same[:, :, None] - other[:, None, :]
    errors = ((delta > 0) + 0.5 * (delta == 0)).reshape(2, 2, 2, 2, 2, 2)
    return dict(
        trials=int(errors.size),
        error=float(errors.mean()),
        fast=float(errors[:, 0].mean()),
        slow=float(errors[:, 1].mean()),
    )


@torch.no_grad()
def clip_gradients(model):
    """Keep the usual fast path. Retry norm reduction in double on overflow."""
    try:
        torch.nn.utils.clip_grad_norm_(model.parameters(), 1.0, error_if_nonfinite=True)
    except RuntimeError as exc:
        if "non-finite" not in str(exc):
            raise
        grads = [p.grad for p in model.parameters() if p.grad is not None]
        norm = torch.linalg.vector_norm(torch.stack([g.double().norm() for g in grads]))
        if not torch.isfinite(norm):
            raise FloatingPointError("Nonfinite gradient") from exc
        scale = min(1.0, 1.0 / (float(norm) + 1e-6))
        for grad in grads:
            grad.mul_(scale)


def train(
    config,
    features,
    lengths,
    steps,
    diagnostic=None,
    *,
    ntrain=24,
    batches=triplets,
    evaluate=score,
    latent_dim=4,
    ranking_only=False,
):
    """Train on the first ntrain clips, with sampling and scoring tied to the split."""
    if not 0 < ntrain < len(lengths):
        raise ValueError("Need separate training and validation clips")
    dim, hidden, gated, wd, seed = config
    torch.manual_seed(seed)
    if latent_dim < 1:
        raise ValueError("Latent width must be positive")
    encoder = mlp(dim, hidden, latent_dim, gated)
    decoder = mlp(latent_dim, hidden[::-1], dim, gated)
    net = nn.Sequential(encoder, decoder)
    train_lengths = lengths[:ntrain]
    x, test = features.split([sum(train_lengths), sum(lengths[ntrain:])])
    weights = torch.repeat_interleave(
        1 / (ntrain * torch.tensor(train_lengths, dtype=x.dtype)), torch.tensor(train_lengths)
    )
    energy = (x.square().mean(1) * weights).sum().clamp_min(1e-8)
    opt_type = torch.optim.AdamW if wd else torch.optim.Adam

    def phase(model, rank, rec_weight):
        optimizer = opt_type(model.parameters(), lr=1e-3, weight_decay=0.01 if wd else 0.0)
        for batch in batches(seed, steps):
            optimizer.zero_grad(set_to_none=True)
            z = model[0](x)
            loss = 0.0
            if rec_weight:
                loss = rec_weight * ((model[1](z) - x).square().mean(1) * weights).sum() / energy
            if rank:
                loss = loss + batch_rank(z, train_lengths, batch)
            if not torch.isfinite(loss):
                raise FloatingPointError("Nonfinite training loss")
            loss.backward()
            clip_gradients(model)
            optimizer.step()

    phase(net, False, 1.0)
    results = {}
    for label, rank, weight in [
        ("reconstruction", False, 1.0),
        ("ranking", True, 0.0),
        ("combined", True, 0.1),
    ]:
        if ranking_only and label != "ranking":
            continue
        branch = copy.deepcopy(net)
        phase(branch, rank, weight)
        with torch.no_grad():
            latent = branch[0](test)
            results[label] = evaluate([v.numpy() for v in latent.split(lengths[ntrain:])])
            if diagnostic is not None:
                diagnostic(label, latent, branch[1](latent), test, lengths[ntrain:], energy)
    return results


def main():
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument("--input", type=Path, required=True)
    p.add_argument("--output", type=Path, required=True)
    p.add_argument("--completed", type=Path, help="Also skip matching results from another worker directory")
    p.add_argument("--index", type=int, default=0)
    p.add_argument("--shards", type=int, default=1)
    p.add_argument("--seeds", nargs="+", type=int, default=[0])
    p.add_argument("--steps", type=int, default=500)
    p.add_argument("--limit", type=int)
    args = p.parse_args()
    if not (0 <= args.index < args.shards and args.steps > 0):
        p.error("Invalid job index or step count")
    torch.set_num_threads(1)
    digest = hashlib.sha256(args.input.read_bytes()).hexdigest()
    with np.load(args.input, allow_pickle=False) as f:
        lengths = f["lengths"].tolist()
        features = {int(k[1:]): torch.from_numpy(f[k]) for k in f.files if k.startswith("x")}
    if len(lengths) != 40 or any(v.shape != (sum(lengths), k) for k, v in features.items()):
        raise ValueError("Bad feature shape")
    args.output.mkdir(exist_ok=True, parents=True)
    todo = list(jobs(sorted(features), args.seeds))[args.index :: args.shards][: args.limit]
    print("Configurations", len(todo), "index", args.index, flush=True)
    for config in todo:
        dim, hidden, gated, wd, seed = config
        name = f"{dim}-{'x'.join(map(str, hidden))}-{'swiglu' if gated else 'gelu'}-{'adamw' if wd else 'adam'}-{seed}"
        target = args.output / (name + ".json")
        existing = target
        if args.completed and not target.exists():
            existing = args.completed / target.name
        if existing.exists():
            prior = json.loads(existing.read_text())
            if (
                prior["source"] != digest
                or prior["steps"] != args.steps
                or prior["config"] != [dim, list(hidden), gated, wd, seed]
            ):
                raise ValueError("Use a fresh output directory")
            continue
        start = time.perf_counter()
        results = train(config, features[dim], lengths, args.steps)
        record = dict(
            config=config,
            source=digest,
            steps=args.steps,
            results=results,
            seconds=time.perf_counter() - start,
            peak_kib=resource.getrusage(resource.RUSAGE_SELF).ru_maxrss,
            torch_version=str(torch.__version__),
        )
        tmp = target.with_suffix(".tmp")
        tmp.write_text(json.dumps(record) + "\n")
        tmp.replace(target)
        print(
            name,
            "s",
            round(record["seconds"], 2),
            "peak KiB",
            record["peak_kib"],
            {k: v["error"] for k, v in results.items()},
            flush=True,
        )


if __name__ == "__main__":
    main()
