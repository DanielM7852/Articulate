import copy

import numpy as np
import pytest
import torch

from adaptive_fit import Adaptive, _losses, weights
from smooth_train import Model, Trainer


def test_weights_lookahead_and_silence():
    obs = {'change': np.array([np.nan, .1, .2, 1., .1]),
           'active': np.array([False, True, True, True, True])}
    future = weights(obs, .5)
    causal = weights(obs, .5, future=0)
    assert future.dtype == np.float32 and future[0] == 0
    assert future[1] == pytest.approx(np.exp(-4))
    assert causal[1] == pytest.approx(np.exp(-.04))
    assert causal[2] == pytest.approx(np.exp(-.16))
    with pytest.raises(ValueError):
        weights(obs, 0)


def test_losses_mask_padding_floor_and_gradient():
    d = torch.tensor([[[0., 0, 0], [1., 0, 0], [3., 0, 0], [100., 0, 0]]], requires_grad=True)
    ref = torch.tensor([[[0., 0, 0], [3., 0, 0], [6., 0, 0], [999., 0, 0]]])
    valid = torch.tensor([[True, True, True, False]])
    active = torch.tensor([[True, True, True, True]])
    stable = active.clone()
    w = torch.tensor([[0., .5, 0., 1.]])
    losses, coverage = _losses(d, ref, valid, active, stable, w)
    assert losses['soft'].item() == pytest.approx(1 / 6)
    assert losses['hard'].item() == pytest.approx(1 / 3)
    assert losses['protect'].item() == pytest.approx((.5 * 1.7**2 + .7**2) / 2)
    assert coverage['soft'] == {'clips': 1, 'frames': 1}
    sum(losses.values()).backward()
    assert d.grad[0, :3].abs().sum() > 0 and d.grad[0, 3].abs().sum() == 0
    active[0, 1] = False
    losses, coverage = _losses(d, ref, valid, active, stable, w)
    assert all(v.item() == 0 for v in losses.values())
    assert all(v['frames'] == 0 for v in coverage.values())


def test_matched_a_and_anchors(monkeypatch):
    rng = np.random.default_rng(4)
    clean = [rng.normal(size=(6, 1024)).astype(np.float32) for _ in range(3)]
    obs = [dict(change=np.array([np.nan, .1, .1, .1, .1, .1]),
                active=np.ones(6, dtype=bool), voiced=np.ones(6, dtype=bool)) for _ in clean]
    def sampler(seed, n):
        return [[(0, 1, 2)]] * n
    torch.manual_seed(2)
    base, reference = Model(), Model()
    prep = dict(mean=np.zeros(1024), std=np.ones(1024), center=np.zeros(8),
                axes=np.eye(8)[:3], scale=np.ones(3))
    old_base, old_ref, old_prep = copy.deepcopy(base.state_dict()), copy.deepcopy(reference.state_dict()), copy.deepcopy(prep)
    adaptive = Adaptive(clean, obs, (.2, .9), sampler, 3, base, reference, prep, 1.)
    # A must match the prior trainer's final-250 update sequence exactly.
    trainer = Trainer(clean, clean, [np.ones(6, dtype=bool)] * 3,
                      [np.ones(6, dtype=bool)] * 3, sampler, 3)
    trainer.clean = adaptive.clean
    a, log = adaptive.fit('A', dict(soft=1., hard=1., protect=1.))
    previous = trainer.branch(base, {}, 'A')
    assert all(torch.equal(a.state_dict()[k], previous.state_dict()[k]) for k in a.state_dict())
    assert len(log['ranking']) == 250
    assert all(torch.equal(base.state_dict()[k], old_base[k]) for k in old_base)
    assert all(torch.equal(reference.state_dict()[k], old_ref[k]) for k in old_ref)
    assert all(np.array_equal(prep[k], old_prep[k]) for k in prep)
    projection = adaptive._display(torch.ones(1, 8))
    assert torch.equal(projection, torch.ones(1, 3))

    # Calibration coefficients all refer to one percent of the fixed rank norm.
    monkeypatch.setattr('adaptive_fit._norm', lambda loss, model: 2.0)
    assert adaptive.calibrate() == pytest.approx(dict(soft=.005, hard=.005, protect=.005))
    monkeypatch.setattr('adaptive_fit._norm', lambda loss, model: 0.0)
    with pytest.raises(ValueError, match='calibration'):
        adaptive.calibrate()
