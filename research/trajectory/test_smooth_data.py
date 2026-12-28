import numpy as np
import pytest

from smooth_data import spans


def test_mask_spans_keep_guards_and_visible_frames():
    rng = np.random.default_rng(481)
    for length in range(5, 32):
        sizes = set()
        for _ in range(300):
            target, guard = spans(length, rng)
            indices = np.flatnonzero(target)
            sizes.add(len(indices))
            assert len(indices) in (2, 4)
            assert np.all(np.diff(indices) == 1)
            assert length - guard.sum() >= 2
            expected = np.zeros(length, bool)
            expected[max(0, indices[0]-1):min(length, indices[-1]+2)] = True
            np.testing.assert_array_equal(guard, expected)
        assert sizes == ({2} if length < 7 else {2, 4})


def test_too_short_and_reproducible():
    for length in range(5):
        with pytest.raises(ValueError):
            spans(length, np.random.default_rng(2))
    a, b = np.random.default_rng(11), np.random.default_rng(11)
    for _ in range(20):
        first, second = spans(12, a), spans(12, b)
        np.testing.assert_array_equal(first[0], second[0])
        np.testing.assert_array_equal(first[1], second[1])
