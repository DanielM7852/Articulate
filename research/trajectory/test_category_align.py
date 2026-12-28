import numpy as np
import pytest

import category_align as ca


def test_repeated_targets_and_greedy_blanks():
    x = np.full((5, 40), -20.0)
    x[np.arange(5), [2, 2, 39, 2, 39]] = 0.0
    assert ca.greedy_decode(x) == [2, 2]
    assert ca.viterbi(x, np.array([2, 2])).tolist() == [0, 3]
    with pytest.raises(ValueError, match='impossible'):
        ca.viterbi(x[:2], np.array([2, 2]))


def test_alignment_uses_only_training_data(monkeypatch):
    monkeypatch.setattr(ca, 'EPOCHS', 1)
    torch = pytest.importorskip('torch')
    torch.set_num_threads(1)
    rng = np.random.default_rng(7)
    x = [rng.normal(size=(8, 1024)).astype(np.float32) for _ in range(3)]
    y = [np.array([1, 2], dtype=np.int64), np.array([3, 3], dtype=np.int64), np.array([4], dtype=np.int64)]
    split = np.array([True, True, False])
    first = ca.align(x, y, split)
    x[2] *= 100
    second = ca.align(x, y, split)
    for i in (0, 1):
        np.testing.assert_array_equal(first[0][i], second[0][i])
        np.testing.assert_array_equal(first[1][i], second[1][i])
    assert all(p.shape == (8, 40) and p.dtype == np.float32 for p in first[1])
    assert all(np.allclose(p.sum(axis=1), 1) for p in first[1])
    assert all(c.dtype == np.int64 for c in first[0])


def test_input_validation():
    frame = np.zeros((3, 1024), dtype=np.float32)
    with pytest.raises(ValueError, match='insufficient'):
        ca.align([frame], [np.array([2, 2, 2], dtype=np.int64)], np.array([True]))
    with pytest.raises(ValueError, match='invalid phone'):
        ca.align([frame], [np.array([39], dtype=np.int64)], np.array([True]))
    with pytest.raises(ValueError, match='boolean'):
        ca.align([frame], [np.array([0], dtype=np.int64)], [1])


def test_update_budget(monkeypatch):
    torch = pytest.importorskip("torch")
    steps = []
    original = torch.optim.Adam.step

    def record_step(self, *args, **kwargs):
        steps.append(True)
        return original(self, *args, **kwargs)

    monkeypatch.setattr(torch.optim.Adam, "step", record_step)
    monkeypatch.setattr(ca, "BATCH_SIZE", 2)
    x = [np.ones((4, 1024), dtype=np.float32)] * 3
    targets = [np.array([2, 1])] * 3
    ca.align(x, targets, np.ones(3, dtype=bool), updates=3)
    assert len(steps) == 3


def test_long_prompt_state_index_exceeds_int8():
    targets = np.arange(160) % 39
    logp = np.full((len(targets), 40), -20.)
    logp[np.arange(len(targets)), targets] = 0.
    np.testing.assert_array_equal(ca.viterbi(logp, targets), np.arange(len(targets)))
