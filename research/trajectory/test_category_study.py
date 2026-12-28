import numpy as np
import torch
from category_study import PHONES, ROUTE, Grader, distance, partners, geometry
from category_report import auc, errors


def test_phone_inventory_and_pairs():
    assert len(set(PHONES)) == len(PHONES) == 39
    assert [ROUTE[PHONES.index(p)] for p in "AE T S M R JH".split()] == list(range(6))
    p = torch.tensor([2, 1, 4, 2, 4, 4])
    other = partners(p, torch.Generator().manual_seed(0))
    assert torch.equal(p[other], p)
    assert other.sort().values.tolist() == list(range(len(p)))
    assert (other == torch.arange(len(p))).tolist() == [False, True, False, False, False, False]
    assert distance([1, 2, 3], [1, 3]) == 1
    assert distance([], [2]) == 1


def test_matched_start_and_specialist_gradients():
    torch.manual_seed(23)
    a = Grader(8, False)
    torch.manual_seed(23)
    c = Grader(8, True)
    x = torch.randn(7, 1025)
    p = torch.tensor([0, 3, 2, 4, 5, 6, 7])
    route = torch.tensor(ROUTE)[p]
    expected, _ = a(x, p, route)
    actual, z = c(x, p, route)
    torch.testing.assert_close(expected, actual)
    assert z.shape == (7, 8)
    actual.sum().backward()
    assert c.project.weight.grad[:8].abs().sum() > 0
    assert c.project.weight.grad[8:].abs().sum() == 0


def test_proxies():
    x = torch.arange(5, dtype=torch.float32).reshape(1, 5, 1).repeat(6, 1, 1)
    z = geometry(x, torch.arange(6)).flatten()
    torch.testing.assert_close(z, torch.tensor([2.0, 2.0, 2.5**0.5, 2.0, 4.0, 2 + 2.5**0.5]))


def test_bootstrap_and_auc():
    y = np.array([0, 1, 2, 2, 1.8, 1.2])
    assert auc(y, y) == 1
    assert auc(y, -y) == 0
    assert auc(y, np.ones(6)) == 0.5
    y = np.zeros(12)
    pred = np.repeat([1.0, 2.0], 6)
    draws = np.array([[1, 1], [2, 0], [0, 2]])
    err = errors(y, [pred, pred], np.tile(np.arange(6), 2), np.repeat([0, 1], 6), draws)
    np.testing.assert_allclose(err, np.repeat([[2.5**0.5], [1.0], [2.0]], 6, axis=1))
