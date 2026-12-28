"""Compare the previous and compiled training paths on identical cached clips."""

import json
from pathlib import Path
import statistics
import time
from unittest.mock import patch

import numpy as np
import torch

from fast_dtw import batch_rank
from losses import Autoencoder, ranking_loss
from sweep import train, triplets


def measure(root, rounds=30):
    torch.set_num_threads(1)
    torch.manual_seed(0)
    with np.load(root / "pilot.npz", allow_pickle=False) as f:
        lengths = f["lengths"].tolist()[:24]
        x = torch.from_numpy(f["x32"][: sum(lengths)])
    z = Autoencoder().encoder(x).detach().requires_grad_()

    def reference(batch):
        clips = z.split(lengths)
        return torch.stack([ranking_loss(clips[i], clips[j], clips[k]) for i, j, k in batch]).mean()

    def run(f, batch):
        t = time.perf_counter()
        loss = f(batch)
        grad = torch.autograd.grad(loss, z)[0]
        return loss.detach(), grad, time.perf_counter() - t

    def compiled(batch):
        return batch_rank(z, lengths, batch)

    batches = list(triplets(0, rounds + 1))
    first = run(compiled, batches[0])[2]
    run(reference, batches[0])
    times = {reference: [], compiled: []}
    for i, batch in enumerate(batches[1:]):
        outputs = {}
        for f in [reference, compiled] if i % 2 else [compiled, reference]:
            loss, grad, elapsed = run(f, batch)
            times[f].append(elapsed)
            outputs[f] = (loss, grad)
        torch.testing.assert_close(outputs[reference], outputs[compiled], rtol=1e-5, atol=1e-6)
    old, new = (statistics.median(times[f]) for f in (reference, compiled))
    return dict(
        batches=rounds,
        triplets_per_batch=16,
        first_compiled_call_s=first,
        reference_ms=1000 * old,
        compiled_ms=1000 * new,
        speedup=old / new,
    )


def full_run(root, repeats=2):
    """Time both implementations on the same complete three-branch experiment."""
    with np.load(root / "pilot.npz", allow_pickle=False) as f:
        lengths = f["lengths"].tolist()
        x = torch.from_numpy(f["x32"])

    def reference(z, sizes, batch):
        clips = z.split(sizes)
        return torch.stack([ranking_loss(clips[i], clips[j], clips[k]) for i, j, k in batch]).mean()

    seconds = {"reference": [], "compiled": []}
    for seed in range(repeats):
        results = {}
        for name in list(seconds) if seed % 2 == 0 else reversed(seconds):
            with patch("sweep.batch_rank", reference if name == "reference" else batch_rank):
                start = time.perf_counter()
                results[name] = train((32, (16,), False, False, seed), x, lengths, 500)
                seconds[name].append(time.perf_counter() - start)
        if results["reference"] != results["compiled"]:
            raise AssertionError(results)
    return seconds


if __name__ == "__main__":
    root = Path(__file__).resolve().parents[2] / ".data/trajectory/repeat"
    stats = measure(root)
    stats["training_seconds"] = full_run(root)
    print(json.dumps(stats, indent=2))
