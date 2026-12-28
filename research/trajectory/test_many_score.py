import numpy as np
import pytest

from abx import dtw
from many_score import evaluate


def reference(paths, prompts):
    n = len(prompts)
    d = np.empty((2, 2, n, n))
    for s in range(2):
        for speed in range(2):
            for x in range(n):
                for r in range(n):
                    d[s, speed, x, r] = dtw(paths[(s * 2 + speed) * n + x],
                                             paths[((1 - s) * 2 + speed) * n + r])
    correct = np.zeros((2, 2, n))
    for s in range(2):
        for speed in range(2):
            for x in range(n):
                tied = np.flatnonzero(d[s, speed, x] == min(d[s, speed, x]))
                correct[s, speed, x] = 1 / len(tied) if x in tied else 0
    pairs = {}
    for i, a in enumerate(prompts):
        for j in range(i + 1, n):
            b = prompts[j]
            if a[1:] != b[1:]:
                continue
            errors = []
            for s in range(2):
                for speed in range(2):
                    for x, other in ((i, j), (j, i)):
                        left, right = d[s, speed, x, x], d[s, speed, x, other]
                        errors.append(float(left > right) + 0.5 * float(left == right))
            pairs['/'.join(sorted((a, b)))] = np.mean(errors)
    return dict(accuracy=correct.mean(), pair_error=np.mean(list(pairs.values())),
                pairs=pairs, fast=correct[:, 0].mean(), slow=correct[:, 1].mean())


def test_variable_lengths_agree_with_reference():
    rng = np.random.default_rng(121)
    prompts = ["tuk", "puk", "bak", "ruk"]
    paths = [rng.normal(size=(i % 4 + 1, 5)) for i in range(4 * len(prompts))]
    actual, expected = evaluate(paths, prompts), reference(paths, prompts)
    for key in ("accuracy", "pair_error", "fast", "slow"):
        assert actual[key] == pytest.approx(expected[key])
    assert actual['pairs'] == expected['pairs']
    assert set(actual['pairs']) == {'puk/ruk', 'puk/tuk', 'ruk/tuk'}


def test_exact_ties_share_credit():
    prompts = ['puk', 'tuk', 'ruk']
    paths = [np.zeros((1 + i % 3, 4)) for i in range(12)]
    result = evaluate(paths, prompts)
    assert result['accuracy'] == pytest.approx(1 / 3)
    assert result['fast'] == result['slow'] == result['accuracy']
    assert result['pair_error'] == 0.5
    assert all(v == 0.5 for v in result['pairs'].values())


def test_perfect_matches_and_opposite_speaker_speed_order():
    prompts = ['puk', 'tuk', 'bak']
    # Fast paths match. In slow paths the second speaker swaps the first two labels.
    paths = []
    for speaker in range(2):
        for speed in range(2):
            for index in range(3):
                label = 1 - index if speaker == 1 and speed == 1 and index < 2 else index
                paths.append(np.full((1, 1), label))
    result = evaluate(paths, prompts)
    assert result['fast'] == 1
    assert result['slow'] == pytest.approx(1 / 3)
    assert result['accuracy'] == pytest.approx(2 / 3)
    assert result['pairs'] == {'puk/tuk': 0.5}


@pytest.mark.parametrize('paths,prompts', [
    ([], []),
    ([np.ones((2, 3))] * 8, ['puk', 'puk']),
    ([np.ones((2, 3))] * 8, ['puk', 'bak']),
    ([np.ones((2, 3))] * 7, ['puk', 'tuk']),
    ([np.ones((2, 3))] * 7 + [np.ones((2, 4))], ['puk', 'tuk']),
    ([np.ones((2, 3))] * 7 + [np.array([[np.nan] * 3])], ['puk', 'tuk']),
    ([np.ones((2, 3))] * 7 + [np.ones((0, 3))], ['puk', 'tuk']),
    ([np.ones((2, 3))] * 8, ['puk', 'TuK']),
])
def test_invalid_inputs(paths, prompts):
    with pytest.raises(ValueError):
        evaluate(paths, prompts)
