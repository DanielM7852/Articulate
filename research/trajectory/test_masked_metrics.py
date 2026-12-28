import numpy as np
import pytest

from masked_metrics import digit_metrics


def data(scale=1):
    refs = [[np.full((3, 1), d * scale, dtype=np.float32) for d in range(10)] for _ in range(5)]
    queries = [[np.full((3, 1), d * scale, dtype=np.float32) for _ in range(5)] for d in range(10)]
    return refs, queries


def test_identity_repeats_and_rescaling():
    result = digit_metrics(*data())
    assert result == digit_metrics(*data(3))
    assert all(result[k] == 1 for k in ("ten_way", "seen", "unseen", "unseen_pair"))
    assert result["repeat_ratio"] == result["jitter"] == 0


def test_ties_and_group_scores():
    refs, queries = data()
    for row in refs:
        row[9] = row[0]
    result = digit_metrics(refs, queries)
    assert result["seen"] == 1
    assert result["unseen"] == 0.25
    assert result["unseen_pair"] == 0.5
    assert result["ten_way"] == 0.85


def test_malformed():
    refs, queries = data()
    with pytest.raises(ValueError):
        digit_metrics(refs[:-1], queries)
    queries[0][0][0, 0] = np.nan
    with pytest.raises(ValueError):
        digit_metrics(refs, queries)
    with pytest.raises(ValueError):
        digit_metrics(*data(), held_digits=(0, 0))


def test_collapse_cannot_score_as_perfect_repetition():
    with pytest.raises(ValueError, match="Undefined repeat ratio"):
        digit_metrics(*data(0))
