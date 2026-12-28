import numpy as np
import pytest
import torch

from masked_features import spans
from masked_study import Model, auxiliary_batches, mse, partition, triplets


def test_disjoint_training_and_test():
    for held in "abcdef":
        train, extra, refs, query = partition("abcdef", held)
        assert list(map(len, [train, extra, refs, query])) == [80, 800, 50, 50]
        assert len(set(train + extra + refs + query)) == 980
        assert all(k.split("_")[1] != held for k in train + extra + refs)
        assert all(k.split("_")[1] == held for k in query)
        assert all(k[0] not in "09" for k in train + extra)
        assert {k[0] for k in refs} == {k[0] for k in query} == set("0123456789")
        for ids, triples in triplets(11, 10):
            for i, j, k in triples:
                a, p, n = (train[ids[t]].split("_") for t in [i, j, k])
                assert a[0] == p[0] != n[0]
                assert a[1] != p[1] == n[1]


def test_same_number_of_updates_and_balanced_replay():
    for size in (80, 800):
        ids = auxiliary_batches(11, 250, size)
        assert ids.shape == (250, 16)
        assert np.all(np.bincount(ids.ravel(), minlength=size) == 4000 // size)


def test_guard_and_target():
    rng = np.random.default_rng(321)
    for n in (5, 7, 8, 9, 10, 11, 20, 31):
        for _ in range(50):
            target, guard = spans(n, rng)
            a, b = np.flatnonzero(target)[[0, -1]]
            assert target.sum() == b - a + 1
            assert np.array_equal(guard, np.convolve(target, np.ones(3), "same") > 0)
            assert (~guard).sum() >= 2
            assert target.sum() in {min(t, n - 4) for t in [2, 4, 8]}
    with pytest.raises(ValueError):
        spans(2, rng)


def test_padding_and_masked_loss():
    torch.manual_seed(12)
    model = Model()
    x = torch.randn(2, 8, 1024)
    valid = torch.arange(8)[None, :] < torch.tensor([5, 8])[:, None]
    select = torch.zeros_like(valid)
    select[0, 2:4] = True
    select[1, :6] = True
    z = model(x, valid)
    torch.testing.assert_close(z[0, :5], model(x[:1, :5], valid[:1, :5])[0])
    y = x.clone()
    y[~select] = 100.0
    loss = mse(model, x, valid, y, select)
    expected = (model.decoder(z) - x).square().mean(-1)
    torch.testing.assert_close(loss, (expected[0, 2:4].mean() + expected[1, :6].mean()) / 2)
    loss.backward()
    assert model.local.weight.grad.abs().sum() > 0
