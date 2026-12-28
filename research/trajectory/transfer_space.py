"""Transcript-only contrastive projections of fixed speech features."""

import numpy as np
import torch
from torch import nn
from torch.nn import functional as F

from category_study import ROUTE

BATCH_SIZE = 256
TEMPERATURE = 0.1


class Projection(nn.Module):
    """Shared trunk and either a single projection or six routed projections."""

    def __init__(self, separate):
        super().__init__()
        self.trunk = nn.Sequential(nn.Linear(1024, 64), nn.GELU())
        self.head = nn.Linear(64, 8)
        self.separate = separate
        if separate:
            self.head.weight = nn.Parameter(self.head.weight.repeat(6, 1))
            self.head.bias = nn.Parameter(self.head.bias.repeat(6))
            self.head.out_features = 48

    def forward(self, x, phone):
        z = self.head(self.trunk(x))
        if self.separate:
            route = torch.as_tensor(ROUTE, device=phone.device)[phone]
            z = z.reshape(-1, 6, 8)[torch.arange(len(z), device=z.device), route]
        return z


def pair_masks(phone, speaker):
    """Cross-speaker same-phone positives and within-family negatives."""
    family = torch.as_tensor(ROUTE, device=phone.device)[phone]
    cross_speaker = speaker[:, None] != speaker[None, :]
    same_phone = phone[:, None] == phone[None, :]
    same_family = family[:, None] == family[None, :]
    return cross_speaker & same_phone, cross_speaker & same_family & ~same_phone


def contrastive_loss(z, phone, speaker, x=None):
    """Mean supervised contrastive loss for eligible anchors and optional geometry."""
    positive, negative = pair_masks(phone, speaker)
    eligible = positive.any(1) & negative.any(1)
    if not eligible.any():
        return None
    similarity = F.normalize(z, dim=1) @ F.normalize(z, dim=1).T
    logits = similarity / TEMPERATURE
    allowed = positive | negative
    # Avoid logsumexp on empty rows, which produces undefined gradients.
    eligible_logits = logits[eligible]
    denominator = torch.logsumexp(eligible_logits.masked_fill(~allowed[eligible], -torch.inf), dim=1)
    log_prob = eligible_logits - denominator[:, None]
    pos = positive[eligible]
    objective = -(log_prob.masked_fill(~pos, 0).sum(1) / pos.sum(1)).mean()
    if x is not None:
        paired = torch.triu(positive, diagonal=1)
        source = F.normalize(x, dim=1) @ F.normalize(x, dim=1).T
        objective = objective + 0.1 * F.mse_loss(similarity[paired], source[paired])
    return objective


def _validate(x, p, speaker, eval_x, eval_p, seed, separate, local, steps):
    for name, values in (("x", x), ("eval_x", eval_x)):
        if not isinstance(values, np.ndarray) or values.ndim != 2 or values.shape[1] != 1024:
            raise ValueError(f"{name} must have shape (N, 1024)")
        if values.dtype != np.float32 or not np.isfinite(values).all():
            raise ValueError(f"{name} must contain finite float32 values")
    if not len(x):
        raise ValueError("training data must not be empty")
    for name, values, length in (("p", p, len(x)), ("eval_p", eval_p, len(eval_x))):
        if not isinstance(values, np.ndarray) or values.shape != (length,) or values.dtype != np.int64:
            raise ValueError(f"{name} must be an int64 vector matching its features")
        if ((values < 0) | (values >= len(ROUTE))).any():
            raise ValueError(f"{name} contains an invalid phone")
    if not isinstance(speaker, np.ndarray) or speaker.shape != (len(x),):
        raise ValueError("speaker must match training features")
    if not np.issubdtype(speaker.dtype, np.integer):
        raise ValueError("speaker must contain integer IDs")
    if not isinstance(seed, (int, np.integer)) or not isinstance(steps, int) or steps < 1:
        raise ValueError("seed and positive steps must be integers")
    if not isinstance(separate, bool) or not isinstance(local, bool):
        raise ValueError("separate and local must be booleans")


def project(x, p, speaker, eval_x, eval_p, *, seed, separate, local, steps=400):
    """Fit on training vectors only and return train and evaluation projections.

    Each update samples a batch without replacement. The sampling generator and
    initial shared weights match between shared and routed runs for a given seed.
    """
    _validate(x, p, speaker, eval_x, eval_p, seed, separate, local, steps)
    features, phones, speakers = (torch.from_numpy(a) for a in (x, p, speaker.astype(np.int64)))
    eval_features, eval_phones = torch.from_numpy(eval_x), torch.from_numpy(eval_p)
    generator = torch.Generator().manual_seed(int(seed))
    with torch.random.fork_rng():
        torch.manual_seed(int(seed))
        model = Projection(separate)
        optimizer = torch.optim.AdamW(model.parameters(), lr=0.001)
        successful = 0
        for _ in range(steps):
            ids = torch.randperm(len(features), generator=generator)[:BATCH_SIZE]
            loss = contrastive_loss(
                model(features[ids], phones[ids]),
                phones[ids],
                speakers[ids],
                features[ids] if local else None,
            )
            if loss is None:
                continue
            optimizer.zero_grad()
            loss.backward()
            optimizer.step()
            successful += 1
        if not successful:
            raise ValueError("no batch contained cross-speaker positives and within-family negatives")
        with torch.no_grad():

            def predict(a, b):
                return (
                    np.concatenate(
                        [model(a[i : i + 4096], b[i : i + 4096]).numpy() for i in range(0, len(a), 4096)],
                        axis=0,
                    )
                    if len(a)
                    else np.empty((0, 8), dtype=np.float32)
                )

            return predict(features, phones), predict(eval_features, eval_phones)
