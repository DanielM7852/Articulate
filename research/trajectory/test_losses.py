import numpy as np
import pytest
import torch

import abx
import losses


def test_distance_agrees_with_reference_on_variable_lengths_and_ties():
    rng = np.random.default_rng(34)
    for a, b in [(rng.normal(size=(4, 4)), rng.normal(size=(7, 4))), (np.ones((2, 4)), np.ones((5, 4)))]:
        actual = losses.distance(torch.tensor(a), torch.tensor(b))
        assert actual.item() == pytest.approx(abx.dtw(a, b))


def test_loss_formulas_and_gradients():
    a = torch.ones((3, 4), requires_grad=True)
    x = torch.ones((2, 4), requires_grad=True) * 2
    b = torch.ones((4, 4), requires_grad=True) * 4
    assert losses.ranking_loss(x, a, b).item() == pytest.approx(0)
    assert losses.ranking_loss(x, b, a).item() == pytest.approx(0.1 + 1 / 3)
    assert losses.normalized_mse(torch.tensor([[3.0]]), torch.tensor([[1.0]]), 2).item() == 2


def test_training_gradients_reach_encoder_and_decoder():
    torch.manual_seed(2)
    model = losses.Autoencoder()
    x = torch.randn(6, 32)
    a = torch.randn(5, 32)
    b = torch.randn(7, 32)
    zx, reconstructed = model(x)
    za, _ = model(a)
    zb, _ = model(b)
    loss = losses.ranking_loss(zx, za, zb) + 0.1 * losses.normalized_mse(reconstructed, x, 1)
    loss.backward()
    assert all(p.grad is not None and torch.isfinite(p.grad).all() for p in model.parameters())
    assert sum(p.grad.abs().sum().item() for p in model.encoder.parameters()) > 0
    assert sum(p.grad.abs().sum().item() for p in model.decoder.parameters()) > 0


def test_active_ranking_loss_alone_has_gradients():
    # The positive is farther than the negative. The hinge must stay active.
    x, pos, neg = [torch.full((2, 4), v, requires_grad=True) for v in (0.0, 3.0, 1.0)]
    loss = losses.ranking_loss(x, pos, neg)
    assert loss.item() == pytest.approx(0.6)
    loss.backward()
    for path in (x, pos, neg):
        assert torch.isfinite(path.grad).all() and path.grad.abs().sum() > 0
