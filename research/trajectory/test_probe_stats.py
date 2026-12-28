import numpy as np
import pytest

from probe_stats import rank_components, response


def test_response_matches_independent_fits():
    rng = np.random.default_rng(3)
    x = rng.normal(size=(4, 7))
    y = rng.normal(size=(4, 7, 5))
    y[:, :, 0] = 2 * x + 1
    y[:, :, 1] = -3 * x
    y[:, :, 2] = 4
    r, slope = response(x, y)
    np.testing.assert_allclose(r[:, :2], np.tile([1, -1], (4, 1)))
    assert np.isnan(r[:, 2]).all()
    np.testing.assert_allclose(slope[:, 2], 0)
    for i in range(4):
        for j in (0, 1, 3, 4):
            np.testing.assert_allclose(slope[i, j], np.polyfit(x[i], y[i, :, j], 1)[0])
            np.testing.assert_allclose(r[i, j], np.corrcoef(x[i], y[i, :, j])[0, 1])


def test_ranking_balances_speakers_and_penalizes_tiny_effects():
    r = np.array([[1, 1, -1, np.nan], [1, 1, -1, np.nan], [-1, 1, -1, np.nan]])
    slope = np.array([[5, 0.001, -2, 0], [5, 0.001, -2, 0], [-5, 0.001, -2, 0]])
    order, score = rank_components(r, slope, ["a", "a", "b"], 1)
    np.testing.assert_allclose(score, [0, 0.001, -2, 0])
    np.testing.assert_array_equal(order, [2, 1, 0, 3])
    np.testing.assert_array_equal(rank_components(r, slope, ["a", "a", "b"], [1, 1, 2, 1])[0], order)


@pytest.mark.parametrize(
    "x,y",
    [
        ([[1, 1]], [[[1], [2]]]),
        ([[1, np.nan]], [[[1], [2]]]),
        ([[1, 2]], [[[1]]]),
        ([], []),
    ],
)
def test_invalid_response(x, y):
    with pytest.raises(ValueError):
        response(x, y)


@pytest.mark.parametrize("scale", [0, -1, np.nan, [1, 2]])
def test_invalid_rank(scale):
    with pytest.raises(ValueError):
        rank_components([[1]], [[1]], ["a"], scale)


def test_constant_decimal_levels_and_channels():
    values = np.full((1, 7, 1), 0.1)
    with pytest.raises(ValueError, match="levels must vary"):
        response(values[:, :, 0], values)
    r, slope = response(np.arange(7)[None, :], values)
    assert np.isnan(r[0, 0]) and slope[0, 0] == 0
