"""Matched adaptive display-space smoothing and motion-preservation ablations.

All projections and the reference model are fixed at their supplied checkpoints.
"""
import copy

import numpy as np
import torch

from smooth_regions import regions
from smooth_train import Trainer, _batch, _flags, _norm
from fast_dtw import batch_rank


def weights(obs, tau, future=2):
    """Return conservative acoustic weights, optionally without lookahead."""
    change = np.asarray(obs['change'], dtype=float)
    active = np.asarray(obs['active'], dtype=bool)
    if change.ndim != 1 or change.shape != active.shape or not np.isfinite(tau) or tau <= 0:
        raise ValueError('Invalid observations or tau')
    if not isinstance(future, int) or future < 0 or np.isinf(change).any():
        raise ValueError('Invalid lookahead or changes')
    result = np.zeros(len(change), dtype=np.float32)
    for t in np.flatnonzero(active & np.isfinite(change)):
        window = change[max(0, t - 2):t + future + 1]
        maximum = np.max(window[np.isfinite(window)])
        result[t] = np.exp(-(maximum / tau) ** 2)
    return result


def _losses(display, reference, valid, active, stable, weight):
    """Return equal-clip losses and eligible clip/frame coverage."""
    active = active & valid
    triples = active[:, :-2] & active[:, 1:-1] & active[:, 2:]
    hard = triples & stable[:, :-2] & stable[:, 1:-1] & stable[:, 2:]
    pairs = active[:, :-1] & active[:, 1:]
    dd = (display[:, 2:] - 2 * display[:, 1:-1] + display[:, :-2]).square().mean(-1)
    v = torch.linalg.vector_norm(display[:, 1:] - display[:, :-1], dim=-1)
    vr = torch.linalg.vector_norm(reference[:, 1:] - reference[:, :-1], dim=-1)
    floor = torch.relu(0.9 * vr - v).square() * (1 - weight[:, 1:])

    def average(values, mask):
        counts = mask.sum(1)
        use = counts > 0
        if not use.any():
            return display.sum() * 0
        return ((values * mask).sum(1)[use] / counts[use]).mean()

    losses = {'soft': average(dd * weight[:, 1:-1], triples),
              'hard': average(dd, hard), 'protect': average(floor, pairs)}
    coverage = {key: {'clips': int((mask.sum(1) > 0).sum()), 'frames': int(mask.sum())}
                for key, mask in [('soft', triples), ('hard', hard), ('protect', pairs)]}
    return losses, coverage


class Adaptive:
    """Train branches on the exact final clean ranking batches of the prior study."""
    def __init__(self, clean, observations, limits, sampler, seed, base, reference, prep, rank_norm):
        if not clean or len(clean) != len(observations):
            raise ValueError('Expected parallel nonempty clips')
        self.mean, self.std = (np.asarray(prep[k], dtype=np.float32) for k in ('mean', 'std'))
        center, axes, scale = (np.asarray(prep[k], dtype=np.float32) for k in ('center', 'axes', 'scale'))
        if (self.mean.shape != (1024,) or self.std.shape != (1024,) or center.shape != (8,)
                or axes.shape != (3, 8) or scale.shape != (3,)
                or not all(np.isfinite(x).all() for x in (self.mean, self.std, center, axes, scale))
                or (self.std <= 0).any() or (scale <= 0).any()
                or not np.isfinite(rank_norm) or rank_norm <= 0):
            raise ValueError('Invalid fixed normalization or ranking norm')
        self.center, self.axes, self.scale = map(torch.from_numpy, (center.copy(), axes.copy(), scale.copy()))
        self.clean, self.active, self.stable, self.weight = [], [], [], []
        for x, obs in zip(clean, observations, strict=True):
            x = np.asarray(x)
            if x.ndim != 2 or x.shape[1] != 1024 or not len(x) or x.dtype != np.float32 or not np.isfinite(x).all():
                raise ValueError('Invalid clean clip')
            active = np.asarray(obs['active'], dtype=bool)
            if active.shape != (len(x),):
                raise ValueError('Observation length mismatch')
            self.clean.append(((x - self.mean) / self.std).astype(np.float32))
            self.active.append(active.copy())
            self.stable.append(regions(obs, limits)['stable'])
            self.weight.append(weights(obs, limits[0]))
        self.base, self.reference = copy.deepcopy(base), copy.deepcopy(reference).eval()
        self.reference.requires_grad_(False)
        with torch.no_grad():
            self.reference_display = []
            for clip in self.clean:
                x = torch.from_numpy(clip)[None]
                valid = torch.ones(x.shape[:2], dtype=torch.bool)
                self.reference_display.append(self._display(self.reference(x, valid))[0].numpy().copy())
        self.rank_norm = float(rank_norm)
        self.batches = list(sampler(seed, 500))
        if len(self.batches) != 500:
            raise ValueError('Sampler must produce exactly 500 batches')
        self.batches = self.batches[250:]

    def _data(self, batch):
        ids = sorted({i for triple in batch for i in triple})
        lookup = {i: j for j, i in enumerate(ids)}
        triples = [tuple(lookup[i] for i in triple) for triple in batch]
        x, valid, lengths = _batch(self.clean, ids)
        active = _flags(self.active, ids, x.shape[1])
        stable = _flags(self.stable, ids, x.shape[1])
        weight = torch.zeros(valid.shape)
        for j, i in enumerate(ids):
            weight[j, :len(self.weight[i])] = torch.from_numpy(self.weight[i])
        ref, _, _ = _batch(self.reference_display, ids)
        return x, valid, lengths, triples, active, stable, weight, ref

    def _display(self, z):
        return ((z - self.center) @ self.axes.T) / self.scale

    def _compute(self, model, data):
        x, valid, lengths, triples, active, stable, weight, ref = data
        z = model(x, valid)
        rank = batch_rank(z[valid].contiguous(), lengths, triples)
        losses, coverage = _losses(self._display(z), ref, valid, active, stable, weight)
        return rank, losses, coverage

    def calibrate(self):
        model = copy.deepcopy(self.base)
        model.requires_grad_(True)
        norms = {k: [] for k in ('soft', 'hard', 'protect')}
        for batch in self.batches[:20]:
            _, losses, _ = self._compute(model, self._data(batch))
            for key, loss in losses.items():
                norms[key].append(_norm(loss, model))
        medians = {key: float(np.median(value)) for key, value in norms.items()}
        if any(not np.isfinite(values).all() for values in norms.values()) or any(
            not np.isfinite(v) or v <= 0 for v in medians.values()
        ):
            raise ValueError(f'Zero or nonfinite calibration median: {medians}')
        return {key: 0.01 * self.rank_norm / value for key, value in medians.items()}

    def fit(self, name, coefficients):
        branches = {'A': (0, 0, 0), 'S1': (1, 0, 0), 'S2.5': (2.5, 0, 0),
                    'S5': (5, 0, 0), 'P1': (1, 0, 2.5), 'P2.5': (2.5, 0, 2.5),
                    'P5': (5, 0, 2.5), 'H2.5': (0, 2.5, 0)}
        if name not in branches or any(k not in coefficients or not np.isfinite(coefficients[k]) or coefficients[k] <= 0
                                       for k in ('soft', 'hard', 'protect')):
            raise ValueError('Invalid branch or coefficients')
        model = copy.deepcopy(self.base)
        model.requires_grad_(True)
        optimizer = torch.optim.Adam(model.parameters(), lr=0.001)
        log = {'ranking': [], 'soft': [], 'hard': [], 'protect': [],
               'coverage': {k: {'clips': 0, 'frames': 0} for k in ('soft', 'hard', 'protect')}}
        factors = dict(zip(('soft', 'hard', 'protect'), branches[name], strict=True))
        for batch in self.batches:
            rank, losses, coverage = self._compute(model, self._data(batch))
            total = rank
            for key, loss in losses.items():
                if factors[key]:
                    total = total + factors[key] * coefficients[key] * loss
                log[key].append(float(loss.detach()))
                for field in ('clips', 'frames'):
                    log['coverage'][key][field] += coverage[key][field]
            log['ranking'].append(float(rank.detach()))
            if not torch.isfinite(total) or any(not torch.isfinite(v) for v in losses.values()):
                raise ValueError('Nonfinite training loss')
            Trainer._update(total, optimizer, model.parameters())
        return model, log
