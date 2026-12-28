import copy
import json

import numpy as np
import pytest
import torch

from smooth_train import Model, Trainer, _batch, _curve, _ema, _masked, predict


def test_padding_curve_and_masked_gradients():
    arrays = [np.ones((5, 1024), np.float32), np.ones((3, 1024), np.float32)]
    x, valid, lengths = _batch(arrays, [0, 1])
    assert lengths == [5, 3] and valid.sum() == 8
    model = Model()
    z = model(x, valid)
    stable = valid.clone()
    stable[0, 2] = False
    curve, clips, frames = _curve(z, valid, stable)
    assert (clips, frames) == (1, 1)
    select = torch.zeros_like(valid)
    select[0, 0] = select[1, :2] = True
    loss = _masked(z, torch.zeros_like(z), select, torch.ones(8)) + curve
    loss.backward()
    assert all(torch.isfinite(p.grad).all() for p in model.parameters())
    with pytest.raises(ValueError, match='no hidden'):
        _masked(z, z, torch.zeros_like(valid), torch.ones(8))


def test_ema():
    model, teacher = Model(), Model()
    before = copy.deepcopy(teacher)
    _ema(teacher, model)
    for t, b, m in zip(teacher.parameters(), before.parameters(), model.parameters(), strict=True):
        torch.testing.assert_close(t, b * 0.99 + m * 0.01)


def test_smoke_and_reproducibility():
    rng = np.random.default_rng(5)
    clean = [rng.normal(size=(5 + i % 2, 1024)).astype(np.float32) for i in range(6)]
    corrupt = [x.copy() for x in clean]
    targets = [np.array([False, True, True] + [False] * (len(x) - 3)) for x in clean]
    for c, mask in zip(corrupt, targets, strict=True):
        c[mask] = 0
    stable = [np.ones(len(x), dtype=bool) for x in clean]

    def sampler(seed, steps):
        del seed
        for i in range(steps):
            yield [(0, 1, 2), (3, 4, 5)] if i == 0 else [(0, 2, 1), (3, 5, 4)]

    trainer = Trainer(clean, corrupt, targets, stable, sampler, 11, steps=1)
    base = trainer.warmup()
    state = copy.deepcopy(base.state_dict())
    weights = trainer.calibrate(base)
    assert set(weights) == {'mask', 'curve', 'feature'}
    first = trainer.branch(base, weights, 'B')
    trainer.branch(base, weights, 'D')
    second = trainer.branch(base, weights, 'B')
    trainer.branch(base, weights, 'E')
    for k, v in state.items():
        torch.testing.assert_close(base.state_dict()[k], v, rtol=0, atol=0)
        torch.testing.assert_close(first.state_dict()[k], second.state_dict()[k], rtol=0, atol=0)
    paths = predict(first, clean[:2], trainer.mean, trainer.std)
    assert [p.shape for p in paths] == [(5, 8), (6, 8)]
    json.dumps(trainer.log, allow_nan=False)
