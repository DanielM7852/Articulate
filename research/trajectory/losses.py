"""Small autoencoder and trajectory losses for the resource benchmark."""

import numpy as np
from scipy.spatial.distance import cdist
import torch
from torch import nn


class Autoencoder(nn.Module):
    def __init__(self):
        super().__init__()
        self.encoder = nn.Sequential(nn.Linear(32, 16), nn.GELU(), nn.Linear(16, 4))
        self.decoder = nn.Sequential(nn.Linear(4, 16), nn.GELU(), nn.Linear(16, 32))

    def forward(self, x):
        z = self.encoder(x)
        return z, self.decoder(z)


def normalized_mse(x_hat, x, energy):
    return (x_hat - x.detach()).square().mean() / max(float(energy), 1e-8)


def distance(a, b):
    if a.ndim != 2 or b.ndim != 2 or not a.numel() or not b.numel() or a.shape[1] != b.shape[1]:
        raise ValueError("Expected nonempty frame matrices of equal width")
    costs = cdist(a.detach().cpu().numpy(), b.detach().cpu().numpy())
    if not np.isfinite(costs).all():
        raise ValueError("Expected finite values")
    n, m = costs.shape
    total = np.full((n + 1, m + 1), np.inf)
    total[0, 0] = 0
    parents = np.zeros((n + 1, m + 1), dtype=np.uint8)
    for i in range(1, n + 1):
        for j in range(1, m + 1):
            candidates = (total[i - 1, j - 1], total[i - 1, j], total[i, j - 1])
            # Preserve the evaluator's diagonal / up / left tie order.
            direction = candidates.index(min(candidates))
            parents[i, j] = direction
            total[i, j] = costs[i - 1, j - 1] + candidates[direction]
    ia, ib = [], []
    i, j = n, m
    while i and j:
        ia.append(i - 1)
        ib.append(j - 1)
        direction = parents[i, j]
        if direction != 2:
            i -= 1
        if direction != 1:
            j -= 1
    return torch.linalg.vector_norm(a[ia] - b[ib], dim=1).mean()


def ranking_loss(x, a, b):
    positive = distance(x, a)
    negative = distance(x, b)
    return torch.relu(0.1 + (positive - negative) / (positive + negative + 1e-8))
