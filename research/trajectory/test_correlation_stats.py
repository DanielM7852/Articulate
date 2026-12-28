import numpy as np
import pytest
from scipy.stats import rankdata

from correlation_stats import correlations, exact_signflip


def test_grouped_and_partial_against_independent_regression():
    rng = np.random.default_rng(4)
    x = rng.normal(size=(24, 2))
    y = np.column_stack((2 * x[:, 0] + x[:, 1] + rng.normal(size=24), x[:, 1]))
    groups = np.repeat([0, 1, 2], 8)
    result = correlations(x, y, groups)
    design = np.column_stack((np.ones(24), groups == 1, groups == 2))

    def residual(a):
        return a - design @ np.linalg.lstsq(design, a, rcond=None)[0]

    a, b = residual(x), residual(y)
    assert result["pearson"][0, 0] == pytest.approx(np.corrcoef(a[:, 0], b[:, 0])[0, 1])
    xr = a[:, 0] - a[:, 1] * (a[:, 1] @ a[:, 0]) / (a[:, 1] @ a[:, 1])
    yr = b[:, 0] - a[:, 1] * (a[:, 1] @ b[:, 0]) / (a[:, 1] @ a[:, 1])
    assert result["partial"][0, 0] == pytest.approx(np.corrcoef(xr, yr)[0, 1])
    assert np.isnan(result["partial"][0, 1])


def test_ranks_ties_and_constants():
    x = np.array([[1, 0], [1, 2], [3, 1], [4, 2], [5, 0], [5, 2]], float)
    y = np.column_stack((x[:, 0], np.ones(6) * 0.1))
    result = correlations(x, y, [0, 0, 0, 1, 1, 1])
    assert result["spearman"][0, 0] == pytest.approx(1)
    assert rankdata(x[:3, 0]).tolist() == [1.5, 1.5, 3]
    assert np.isnan(result["pearson"][0, 1])


def test_exact_speaker_signs_and_correction():
    raw, adjusted = exact_signflip([[1, 1], [1, -1], [1, 0]])
    np.testing.assert_allclose(raw, [0.25, 1])
    np.testing.assert_allclose(adjusted, [0.25, 1])
    assert np.all(adjusted >= raw)


def test_invalid():
    with pytest.raises(ValueError):
        correlations([[1, 2]], [[float("nan")]], [1])
    with pytest.raises(ValueError):
        exact_signflip(np.ones((21, 2)))
