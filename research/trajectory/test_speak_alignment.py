import numpy as np
import pytest

from speak_alignment import offline_progress, progress, project


def test_identity_slow_pause_gap_and_prefix():
    reference = np.arange(8.0)[:, None]
    np.testing.assert_array_equal(progress(reference, reference), np.arange(8))
    slow = np.repeat(reference, 3, axis=0)
    result = progress(reference, slow)
    np.testing.assert_array_equal(result, np.repeat(np.arange(8), 3))
    np.testing.assert_array_equal(progress(reference, slow[:9]), result[:9])
    gap = progress(reference, reference[[0, 1, 4, 5]])
    assert np.all(np.diff(gap) >= 0) and np.all(np.diff(gap) <= 3)
    assert gap[-1] < len(reference) - 1
    assert np.any(np.diff(gap) > 1)
    np.testing.assert_array_equal(offline_progress(reference, reference), np.arange(8))


def test_projection_reference_fit_independent_of_attempts():
    rng = np.random.default_rng(20)
    refs = [rng.normal(size=(8, 5)), rng.normal(size=(7, 5))]
    clip = rng.normal(size=(6, 5))
    one = project(refs, [clip])[0]
    two = project(refs, [clip, clip * 20])[0]
    np.testing.assert_allclose(one, two)
    assert one.shape == (6, 3) and np.all((one >= 0) & (one <= 1))


@pytest.mark.parametrize("bad", [[], [[float("nan")]], np.zeros((0, 4))])
def test_invalid(bad):
    with pytest.raises(ValueError):
        progress(bad, [[1]])
    with pytest.raises(ValueError):
        project([bad, bad], [])
