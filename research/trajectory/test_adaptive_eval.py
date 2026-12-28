import numpy as np
import pytest
from adaptive_eval import past_observation, gates, apply_filter, extra_match
from adaptive_learners import describe, sample
from smooth_regions import acoustic


def test_past_gate_no_future():
    x = np.random.default_rng(12).normal(size=4000)
    y = np.r_[x, 1000 * x]
    a, b = past_observation(x), past_observation(y)
    for key in a:
        np.testing.assert_allclose(a[key], b[key][: len(a[key])])
    coef = gates(acoustic(x), x, 0.5)
    path = np.arange(len(a["active"]) * 3, dtype=float).reshape(-1, 3)
    np.testing.assert_allclose(apply_filter(path, np.zeros(len(path))), path)
    np.testing.assert_allclose(apply_filter(path, coef["Fixed50"])[1], (path[0] + path[1]) / 2)
    assert describe(path).shape == (12,)
    with pytest.raises(ValueError):
        apply_filter(path, np.full(len(path), 1.1))


def test_extended_matching_and_draw():
    refs = [np.full((3, 8), float(i % 10)) for i in range(50)]
    assert extra_match(refs, refs[:2], [0, 1]) == 1
    assert extra_match(refs, refs[:2], [1, 0]) == 0
    assert extra_match([refs[0]] * 50, refs[:2], [0, 1]) == pytest.approx(0.1)
    ids = list(map(str, range(20)))
    assert sample(ids) == sample(ids[::-1]) and len(sample(ids)) == 8
