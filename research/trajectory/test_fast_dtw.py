import pytest
import torch
from fast_dtw import batch_rank
from losses import ranking_loss


@pytest.mark.parametrize("dtype", [torch.float32, torch.float64])
@pytest.mark.parametrize("tied", [False, True])
@pytest.mark.parametrize("width", [4, 8, 16])
def test_parity(dtype, tied, width):
    torch.manual_seed(23)
    lengths = [2, 5, 3, 4]
    z = (
        torch.ones(sum(lengths), width, dtype=dtype)
        if tied
        else torch.randn(sum(lengths), width, dtype=dtype)
    ).requires_grad_()
    trips = [(0, 1, 2), (2, 3, 1), (0, 1, 2)]
    parts = z.split(lengths)
    expected = torch.stack([ranking_loss(parts[x], parts[a], parts[b]) for x, a, b in trips]).mean()
    grad = torch.autograd.grad(expected, z)[0]
    actual = batch_rank(z, lengths, trips)
    actual_grad = torch.autograd.grad(actual, z)[0]
    torch.testing.assert_close(actual, expected, rtol=1e-5, atol=1e-6)
    torch.testing.assert_close(actual_grad, grad, rtol=1e-5, atol=1e-6)
    assert torch.equal(actual, batch_rank(z, lengths, trips))


def test_invalid():
    z = torch.ones(6, 4)
    for lengths, trips in [([3, 3], [(0, 1, 2)]), ([3, 3], [(0, -1, 1)]), ([0, 6], [(0, 1, 0)]), ([6], [])]:
        with pytest.raises(ValueError):
            batch_rank(z, lengths, trips)
