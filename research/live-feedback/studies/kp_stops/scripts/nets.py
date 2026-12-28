"""Tiny softmax networks, CPU, one thread, fixed seed. hidden=0 is multinomial logistic regression."""
from __future__ import annotations

import kplib as K  # noqa: F401  (sets the thread environment first)
import numpy as np
import torch

torch.set_num_threads(1)
torch.use_deterministic_algorithms(True)


class Net:
    """Standardize -> (hidden ReLU layer) -> softmax. Kept as plain numpy arrays, so live inference needs no torch."""

    def __init__(self, mu, sd, layers):
        self.mu, self.sd, self.layers = mu, sd, layers

    @property
    def n_params(self) -> int:
        return int(sum(w.size + b.size for w, b in self.layers) + self.mu.size + self.sd.size)

    @property
    def macs(self) -> int:
        return int(sum(w.size for w, _ in self.layers) + self.mu.size)

    def logits(self, X):
        h = (X - self.mu) / self.sd
        for i, (w, b) in enumerate(self.layers):
            h = h @ w + b
            if i < len(self.layers) - 1:
                h = np.maximum(h, 0)
        return h

    def proba(self, X):
        z = self.logits(X)
        z = np.exp(z - z.max(1, keepdims=True))
        return z / z.sum(1, keepdims=True)


def train(X, y, Xv, yv, n_out, hidden=0, seed=0, epochs=15, lr=1e-3, wd=1e-3, batch=512, dropout=0.2, patience=3,
          balance=True) -> tuple[Net, int]:
    """Adam + weight decay; stops when the tuning speaker's loss has not improved for `patience` epochs and keeps the
    best epoch. (Xv, yv) must come from the tuning speaker, never the test speaker."""
    g = torch.Generator().manual_seed(seed)
    torch.manual_seed(seed)
    mu, sd = X.mean(0), X.std(0) + 1e-3
    n = np.bincount(y, minlength=n_out)
    w = torch.tensor((len(y) / (n_out * np.maximum(n, 1))) if balance else np.ones(n_out), dtype=torch.float32)
    T = lambda a: torch.from_numpy(((a - mu) / sd).astype(np.float32))
    A, yt, B, yvt = T(X), torch.from_numpy(y.astype(np.int64)), T(Xv), torch.from_numpy(yv.astype(np.int64))
    d = X.shape[1]
    mods = [torch.nn.Dropout(dropout), torch.nn.Linear(d, hidden), torch.nn.ReLU(), torch.nn.Dropout(dropout),
            torch.nn.Linear(hidden, n_out)] if hidden else [torch.nn.Linear(d, n_out)]
    net = torch.nn.Sequential(*mods)
    opt = torch.optim.AdamW(net.parameters(), lr=lr, weight_decay=wd)
    lossf = torch.nn.CrossEntropyLoss(weight=w)
    best, keep, bad, used = np.inf, None, 0, 0
    for ep in range(epochs):
        net.train()
        for ix in torch.randperm(len(A), generator=g).split(batch):
            opt.zero_grad()
            lossf(net(A[ix]), yt[ix]).backward()
            opt.step()
        net.eval()
        with torch.no_grad():
            v = float(lossf(net(B), yvt))
        if v < best - 1e-4:
            best, bad, used = v, 0, ep + 1
            keep = [(m.weight.detach().numpy().T.copy(), m.bias.detach().numpy().copy())
                    for m in net if isinstance(m, torch.nn.Linear)]
        else:
            bad += 1
            if bad >= patience:
                break
    return Net(mu.astype(np.float32), sd.astype(np.float32), keep), used
