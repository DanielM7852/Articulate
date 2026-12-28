"""Batched differentiable ranking with compiled detached DTW paths."""

import numpy as np
import torch
from numba import njit


@njit(cache=True)
def _paths(values, offsets, pairs):
    aa = []
    bb = []
    owners = []
    counts = np.zeros(len(pairs), dtype=np.int64)
    for p in range(len(pairs)):
        left, right = pairs[p]
        lo, ro = offsets[left], offsets[right]
        n, m = offsets[left + 1] - lo, offsets[right + 1] - ro
        costs = np.full((n + 1, m + 1), np.inf)
        parent = np.zeros((n + 1, m + 1), dtype=np.uint8)
        costs[0, 0] = 0.0
        for i in range(1, n + 1):
            for j in range(1, m + 1):
                best = costs[i - 1, j - 1]
                direction = 0
                if costs[i - 1, j] < best:
                    best = costs[i - 1, j]
                    direction = 1
                if costs[i, j - 1] < best:
                    best = costs[i, j - 1]
                    direction = 2
                delta = 0.0
                for k in range(values.shape[1]):
                    d = float(values[lo + i - 1, k]) - float(values[ro + j - 1, k])
                    delta += d * d
                costs[i, j] = best + np.sqrt(delta)
                parent[i, j] = direction
        i, j = n, m
        while i and j:
            aa.append(lo + i - 1)
            bb.append(ro + j - 1)
            owners.append(p)
            counts[p] += 1
            direction = parent[i, j]
            if direction != 2:
                i -= 1
            if direction != 1:
                j -= 1
    return np.array(aa), np.array(bb), np.array(owners), counts


def batch_rank(z, lengths, triplets):
    if (
        z.device.type != "cpu"
        or z.ndim != 2
        or z.shape[1] <= 0
        or not z.is_contiguous()
        or z.dtype not in (torch.float32, torch.float64)
    ):
        raise ValueError("z must be a contiguous CPU float32 or float64 matrix with at least one column")
    if (
        not lengths
        or any(not isinstance(x, int) or isinstance(x, bool) or x <= 0 for x in lengths)
        or sum(lengths) != len(z)
    ):
        raise ValueError("lengths must be positive and sum to the number of frames")
    if not triplets or any(
        len(t) != 3
        or any(not isinstance(i, int) or isinstance(i, bool) or i < 0 or i >= len(lengths) for i in t)
        for t in triplets
    ):
        raise ValueError("triplets must contain valid clip indices")
    if not torch.isfinite(z).all():
        raise ValueError("z must contain finite values")
    pairs = np.array([(x, y) for x, a, b in triplets for y in (a, b)], dtype=np.int64)
    offsets = np.array([0] + list(np.cumsum(lengths)), dtype=np.int64)
    aa, bb, owners, counts = _paths(z.detach().numpy().astype(np.float64, copy=False), offsets, pairs)
    distance = torch.linalg.vector_norm(z[aa] - z[bb], dim=1)
    sums = torch.zeros(len(pairs), dtype=z.dtype).index_add(0, torch.from_numpy(owners), distance)
    distances = sums / torch.from_numpy(counts).to(z.dtype)
    positive, negative = distances[::2], distances[1::2]
    return torch.relu(0.1 + (positive - negative) / (positive + negative + 1e-8)).mean()
