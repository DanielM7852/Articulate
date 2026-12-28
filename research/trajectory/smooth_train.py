"""Matched ranking and auxiliary training for the smoothness experiment."""

import copy

import numpy as np
import torch
from torch import nn

from fast_dtw import batch_rank


class Model(nn.Module):
    def __init__(self):
        super().__init__()
        self.input = nn.Sequential(nn.Linear(1024, 32), nn.GELU())
        self.local = nn.Conv1d(32, 32, kernel_size=5, padding=2)
        self.output = nn.Linear(32, 8)

    def forward(self, x, valid):
        h = self.input(x) * valid[..., None]
        delta = self.local(h.transpose(1, 2)).transpose(1, 2)
        return self.output(h + nn.functional.gelu(delta))


def _batch(arrays, ids):
    lengths = [len(arrays[i]) for i in ids]
    x = torch.zeros((len(ids), max(lengths), arrays[0].shape[-1]), dtype=torch.float32)
    valid = torch.zeros((len(ids), max(lengths)), dtype=torch.bool)
    for j, (i, n) in enumerate(zip(ids, lengths, strict=True)):
        x[j, :n] = torch.from_numpy(arrays[i])
        valid[j, :n] = True
    return x, valid, lengths


def _flags(arrays, ids, length):
    result = torch.zeros((len(ids), length), dtype=torch.bool)
    for j, i in enumerate(ids):
        result[j, : len(arrays[i])] = torch.from_numpy(arrays[i])
    return result


def _masked(pred, target, select, variance):
    error = ((pred - target).square() / variance.clamp_min(1e-5)).mean(-1)
    counts = select.sum(1)
    eligible = counts > 0
    if not eligible.any():
        raise ValueError("Masked loss has no hidden frames")
    return ((error * select).sum(1)[eligible] / counts[eligible]).mean()


def _curve(z, valid, stable):
    eligible = valid[:, :-2] & valid[:, 1:-1] & valid[:, 2:]
    eligible &= stable[:, :-2] & stable[:, 1:-1] & stable[:, 2:]
    variance = z[valid].var(0, unbiased=False).detach().clamp_min(1e-5)
    diff = z[:, 2:] - 2 * z[:, 1:-1] + z[:, :-2]
    counts = eligible.sum(1)
    use = counts > 0
    if not use.any():
        return z.sum() * 0, 0, 0
    error = (diff.square() / variance).mean(-1)
    return ((error * eligible).sum(1)[use] / counts[use]).mean(), int(use.sum()), int(counts.sum())


def _ema(teacher, model):
    with torch.no_grad():
        for t, s in zip(teacher.parameters(), model.parameters(), strict=True):
            t.mul_(0.99).add_(s, alpha=0.01)


def _norm(loss, model):
    grads = torch.autograd.grad(loss, tuple(model.parameters()), retain_graph=True, allow_unused=True)
    return float(torch.sqrt(sum((g.square().sum() for g in grads if g is not None), torch.tensor(0.0))))


class Trainer:
    def __init__(self, clean, corrupt, targets, stable, sampler, seed, steps=250):
        if not clean or not (len(clean) == len(corrupt) == len(targets) == len(stable)) or steps <= 0:
            raise ValueError("Expected parallel nonempty clips and positive steps")
        for x, c, t, s in zip(clean, corrupt, targets, stable, strict=True):
            if (
                x.ndim != 2
                or x.shape[1] != 1024
                or not len(x)
                or c.shape != x.shape
                or t.shape != (len(x),)
                or s.shape != (len(x),)
                or t.dtype != np.bool_
                or s.dtype != np.bool_
                or not np.isfinite(x).all()
                or not np.isfinite(c).all()
            ):
                raise ValueError("Invalid input clip, mask, or stable region")
        frames = np.concatenate(clean).astype(np.float64)
        self.mean = frames.mean(0).astype(np.float32)
        self.std = frames.std(0).clip(1e-5).astype(np.float32)
        self.clean = [((x - self.mean) / self.std).astype(np.float32) for x in clean]
        self.corrupt = [((x - self.mean) / self.std).astype(np.float32) for x in corrupt]
        self.targets, self.stable = targets, stable
        self.seed, self.steps = seed, steps
        self.sampler = sampler
        self.batches = list(sampler(seed, 2 * steps))
        if len(self.batches) != 2 * steps:
            raise ValueError("Sampler must produce exactly 2 * steps batches")
        self.log = {"seed": int(seed), "steps": int(steps), "branches": {}}

    def _data(self, batch):
        ids = sorted({i for triple in batch for i in triple})
        lookup = {i: j for j, i in enumerate(ids)}
        triples = [tuple(lookup[i] for i in triple) for triple in batch]
        x, valid, lengths = _batch(self.clean, ids)
        c, _, _ = _batch(self.corrupt, ids)
        mask = _flags(self.targets, ids, x.shape[1]) & valid
        stable = _flags(self.stable, ids, x.shape[1]) & valid
        return x, c, valid, lengths, triples, mask, stable

    def _rank(self, model, data):
        x, _, valid, lengths, triples, _, _ = data
        z = model(x, valid)
        return batch_rank(z[valid].contiguous(), lengths, triples), z

    @staticmethod
    def _update(loss, optimizer, parameters):
        optimizer.zero_grad(set_to_none=True)
        loss.backward()
        nn.utils.clip_grad_norm_(parameters, 1.0, error_if_nonfinite=True)
        optimizer.step()

    def warmup(self):
        torch.manual_seed(self.seed)
        model = Model()
        optimizer = torch.optim.Adam(model.parameters(), lr=0.001)
        losses = []
        for batch in self.batches[: self.steps]:
            rank, _ = self._rank(model, self._data(batch))
            self._update(rank, optimizer, model.parameters())
            losses.append(float(rank.detach()))
        self.log["warmup"] = {"ranking": losses}
        return model

    def _head(self, size):
        # A local RNG makes initialization independent of branch order.
        with torch.random.fork_rng():
            torch.manual_seed(self.seed + (1001 if size == 8 else 1002))
            return nn.Linear(8, size)

    def calibrate(self, base):
        model = copy.deepcopy(base)
        heads = {"mask": self._head(8), "feature": self._head(1024)}
        norms = {k: [] for k in ("rank", "mask", "curve", "feature")}
        # Cycle only when a reduced-step smoke run contains fewer than 20 batches.
        for i in range(20):
            data = self._data(self.batches[self.steps + i % self.steps])
            x, c, valid, _, _, mask, stable = data
            rank, z = self._rank(model, data)
            with torch.no_grad():
                teacher = model(x, valid)
                variance = teacher[valid].var(0, unbiased=False).clamp_min(1e-5)
            masked_z = model(c, valid)
            losses = {
                "rank": rank,
                "mask": _masked(heads["mask"](masked_z), teacher, mask, variance),
                "curve": _curve(z, valid, stable)[0],
                "feature": _masked(heads["feature"](masked_z), x, mask, x[valid].var(0, unbiased=False)),
            }
            for key, loss in losses.items():
                norms[key].append(_norm(loss, model))
        # The hinge is usually saturated by the end of warm-up. If the
        # planned 20-batch median vanishes, estimate the active update size
        # at the SAME checkpoint. Do not change any optimization minibatches.
        original = norms["rank"].copy()
        scanned = 0
        if np.median(original) == 0:
            active = []
            for batch in self.sampler(self.seed + 2000, 5000):
                scanned += 1
                rank, _ = self._rank(model, self._data(batch))
                if rank.detach().item() > 0:
                    value = _norm(rank, model)
                    if not np.isfinite(value):
                        raise ValueError("Nonfinite ranking gradient")
                    if value > 0:
                        active.append(value)
                if len(active) == 20:
                    break
            if len(active) != 20:
                raise ValueError(f"Only {len(active)} active calibration batches in {scanned}")
            norms["rank"] = active
        medians = {k: float(np.median(v)) for k, v in norms.items()}
        self.log["calibration"] = {
            "norms": norms,
            "medians": medians,
            "original_rank": original,
            "extra_batches": scanned,
        }
        bad = [k for k, v in medians.items() if not np.isfinite(v) or v <= 0]
        if bad:
            raise ValueError(f"Zero or nonfinite calibration median for {bad}: {medians}")
        weights = {k: 0.1 * medians["rank"] / medians[k] for k in ("mask", "curve", "feature")}
        self.log["calibration"]["weights"] = weights
        return weights

    def branch(self, base, weights, name):
        if name not in "ABCDE" or len(name) != 1:
            raise ValueError("Branch must be A, B, C, D or E")
        model = copy.deepcopy(base)
        teacher = copy.deepcopy(base).eval()
        teacher.requires_grad_(False)
        head = self._head(1024 if name == "E" else 8) if name in "BDE" else None
        params = list(model.parameters()) + (list(head.parameters()) if head else [])
        optimizer = torch.optim.Adam(params, lr=0.001)
        running_var = None
        diagnostics = {
            "ranking": [],
            "mask": [],
            "curve": [],
            "feature": [],
            "eligible_clips": 0,
            "eligible_frames": 0,
        }
        for batch in self.batches[self.steps :]:
            data = self._data(batch)
            x, c, valid, _, _, mask, stable = data
            rank, z = self._rank(model, data)
            loss = rank
            diagnostics["ranking"].append(float(rank.detach()))
            if name in "BD":
                with torch.no_grad():
                    target = teacher(x, valid)
                    variance = target[valid].var(0, unbiased=False)
                    running_var = variance if running_var is None else 0.99 * running_var + 0.01 * variance
                aux = _masked(head(model(c, valid)), target, mask, running_var)
                loss = loss + weights["mask"] * aux
                diagnostics["mask"].append(float(aux.detach()))
            if name in "CD":
                aux, clips, frames = _curve(z, valid, stable)
                loss = loss + weights["curve"] * aux
                diagnostics["curve"].append(float(aux.detach()))
                diagnostics["eligible_clips"] += clips
                diagnostics["eligible_frames"] += frames
            if name == "E":
                aux = _masked(head(model(c, valid)), x, mask, x[valid].var(0, unbiased=False))
                loss = loss + weights["feature"] * aux
                diagnostics["feature"].append(float(aux.detach()))
            self._update(loss, optimizer, params)
            if name in "BD":
                _ema(teacher, model)
        self.log["branches"][name] = diagnostics
        return model


@torch.inference_mode()
def predict(model, arrays, mean, std):
    result = []
    for array in arrays:
        x = torch.from_numpy(((array - mean) / std).astype(np.float32))[None]
        valid = torch.ones(x.shape[:2], dtype=torch.bool)
        result.append(model(x, valid)[0].numpy())
    return result
