import numpy as np
import pytest

from sentence_align import selected, windows


def test_transcript_split():
    base = [["a", "s1", "train"], ["b", "s2", "test"]]
    extra = [["c", "s1", "short", 2], ["d", "s1", "long", 6]]
    for mode, n in zip(["short", "long", "both", "original", "expanded"], [1, 1, 2, 1, 3]):
        train, evaluation = selected(extra, base, mode)
        assert len(train) == n and base[1] in evaluation
        assert not {r[0] for r in train} & {r[0] for r in evaluation}
        if mode in ("short", "long", "both"):
            assert evaluation == base
    with pytest.raises(ValueError):
        selected([["c", "s2", "short", 2]], base, "short")
    with pytest.raises(ValueError):
        selected([["a", "s1", "long", 2]], base, "long")


def test_local_windows_and_expected_confidence():
    x = np.arange(6).reshape(3, 2)
    q = np.array([[0.2, 0.8], [0.7, 0.3], [0.9, 0.1]])
    frames, conf = windows([x], [np.array([1, 0])], [np.array([0, 2])], [q])
    np.testing.assert_array_equal(conf, [0.8, 0.9])
    np.testing.assert_array_equal(frames[:, :, 0], [[0, 0, 0, 2, 4], [0, 2, 4, 4, 4]])
    with pytest.raises(ValueError):
        windows([x], [np.array([1, 0])], [np.array([2, 0])], [q])


def test_controlled_low_score_swap():
    from sentence_balance import masks

    train = np.array([True] * 8 + [False] * 2)
    speaker = np.repeat(["a", "b", "c", "d", "e"], 2)
    p = np.repeat([0, 1, 2, 3, 4], 2)
    y = np.array([1, 2] * 5)
    less, more = masks(train, speaker, p, y)
    assert (less[~train] & more[~train]).all()
    assert sum(y[less] <= 1) + 2 == sum(y[more] <= 1)
    assert sorted(zip(speaker[less], p[less])) == sorted(zip(speaker[more], p[more]))
