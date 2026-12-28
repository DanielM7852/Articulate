import numpy as np
import pytest
import torch

from transfer_space import Projection, contrastive_loss, pair_masks, project


def data():
    rng = np.random.default_rng(9)
    x = rng.normal(size=(12, 1024)).astype(np.float32)
    # Four vowels and four stops from three speakers each.
    p = np.repeat(np.array([0, 1, 15, 16], dtype=np.int64), 3)
    speaker = np.tile(np.array([0, 1, 2], dtype=np.int64), 4)
    return x, p, speaker


def test_routing_starts_equal_and_unused_heads_receive_no_gradient():
    x, p, _ = data()
    x, p = torch.from_numpy(x[:6]), torch.from_numpy(p[:6])
    torch.manual_seed(17)
    shared = Projection(False)
    torch.manual_seed(17)
    routed = Projection(True)
    torch.testing.assert_close(shared(x, p), routed(x, p))
    routed(x, p).sum().backward()
    assert routed.head.weight.grad[:8].abs().sum() > 0
    assert routed.head.weight.grad[8:].abs().sum() == 0


def test_contrastive_objective_and_ineligible_anchors():
    phone = torch.tensor([0, 0, 1, 1, 15])
    speaker = torch.tensor([1, 2, 1, 2, 3])
    pos, neg = pair_masks(phone, speaker)
    assert pos[0, 1] and not pos[0, 0]
    assert neg[0, 3] and not neg[0, 2] and not neg[0, 4]
    good = torch.tensor([[1.0, 0.0], [1.0, 0.0], [0.0, 1.0], [0.0, 1.0], [1.0, 0.0]])
    bad = torch.tensor([[1.0, 0.0], [0.0, 1.0], [1.0, 0.0], [0.0, 1.0], [1.0, 0.0]])
    assert contrastive_loss(good, phone, speaker) < contrastive_loss(bad, phone, speaker)
    assert contrastive_loss(good[:1], phone[:1], speaker[:1]) is None
    changed = contrastive_loss(good, phone, speaker, bad)
    assert changed > contrastive_loss(good, phone, speaker)
    # A family singleton must not create undefined gradients in valid pairs.
    good.requires_grad_()
    contrastive_loss(good, phone, speaker).backward()
    assert torch.isfinite(good.grad).all()


def test_project_is_deterministic_and_does_not_fit_evaluation():
    x, p, s = data()
    for separate in (False, True):
        z1, e1 = project(x, p, s, x[:2], p[:2], seed=11, separate=separate, local=True, steps=4)
        z2, e2 = project(x, p, s, x[:2], p[:2], seed=11, separate=separate, local=True, steps=4)
        z3, _ = project(x, p, s, x[:2] * 100, p[:2], seed=11, separate=separate, local=True, steps=4)
        np.testing.assert_array_equal(z1, z2)
        np.testing.assert_array_equal(e1, e2)
        np.testing.assert_array_equal(z1, z3)
        assert z1.shape == (12, 8) and e1.shape == (2, 8)
        assert np.isfinite(z1).all()
        _, empty = project(x, p, s, x[:0], p[:0], seed=11, separate=separate, local=False, steps=1)
        assert empty.shape == (0, 8)


def test_validation_and_absent_training_signal():
    x, p, s = data()
    with pytest.raises(ValueError, match="float32"):
        project(x.astype(np.float64), p, s, x[:1], p[:1], seed=1, separate=False, local=False)
    with pytest.raises(ValueError, match="phone"):
        project(x, p, s, x[:1], np.array([39]), seed=1, separate=False, local=False)
    with pytest.raises(ValueError, match="cross-speaker"):
        project(x, p, np.zeros_like(s), x[:1], p[:1], seed=1, separate=False, local=False, steps=1)
