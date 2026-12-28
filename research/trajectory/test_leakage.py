import numpy as np
import pytest
from leakage import SEGMENT, LENGTH, aligned_slice, canvas, change_metrics, motion


def test_canvas_preserves_segment_and_surrounding_context():
    context = np.full(LENGTH, .2, dtype=np.float32)
    segment = np.ones(SEGMENT, dtype=np.float32)
    a = canvas(segment, 3200, context)
    b = canvas(segment, 6400, context)
    np.testing.assert_array_equal(a[3200:5760], b[6400:8960])
    assert a[0] == context[0]
    assert context[3200] == .2
    with pytest.raises(ValueError):
        canvas(segment, 3201, context)


def test_shift_matching_and_normalized_motion():
    frames = np.arange(40)[:, None]
    np.testing.assert_array_equal(aligned_slice(frames, 3200).ravel(), [12, 13, 14, 15])
    assert change_metrics(np.ones((4, 2)), np.zeros((4, 2)), [2, 2]) == .5
    measured = motion(np.arange(4)[:, None], [1])
    assert measured == {'drift': 3., 'speed_per_frame': 1., 'acceleration_per_frame2': 0.}
