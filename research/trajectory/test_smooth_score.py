"""Checks against the existing cross-speaker evaluation implementations."""

from itertools import product

import numpy as np
import pytest

from digit_score import evaluate as digit_evaluate
from many_score import evaluate as cvc_evaluate
from masked_metrics import digit_metrics
from smooth_score import score


def digit_data():
    others = list('abcde')
    held = 'f'
    rows = [dict(speaker=s, digit=d, take=t) for s, d, t in product(others, range(10), [10])]
    rows += [dict(speaker=s, digit=d, take=t)
             for s, d, t in product(others + [held], range(10), range(5))]
    rng = np.random.default_rng(17)
    paths = [np.full((2, 8), r['digit'], dtype=float) + rng.normal(0, .1, (2, 8)) for r in rows]
    return held, rows, paths


def cvc_data():
    prompts = ['bak', 'ban', 'pak']
    rows = [dict(speaker=s, speed=v, prompt=p)
            for s, v, p in product(('female', 'male'), ('fast', 'slow'), prompts)]
    rng = np.random.default_rng(32)
    paths = [np.full((2, 8), prompts.index(r['prompt']), dtype=float)
             + rng.normal(0, .2, (2, 8)) for r in rows]
    # One speed error demonstrates that the scores are not pooled across speeds.
    paths[4] = paths[3].copy()
    return prompts, rows, paths


def test_digits_match_reference_and_repetition_ratio():
    held, rows, paths = digit_data()
    result = score('digits', held, rows, paths)
    ref = digit_evaluate(paths)
    old = digit_metrics([paths[i:i + 10] for i in range(0, 50, 10)],
                        [paths[i:i + 5] for i in range(300, 350, 5)])
    assert result['accuracy'] == pytest.approx(ref['unseen'])
    assert list(result['by_prompt'].values()) == pytest.approx(ref['digits'])
    assert result['consistency'] == pytest.approx(old['repeat_ratio'])
    assert result['same_dtw'] < result['different_dtw']
    assert result['onset'] is result['fast'] is result['slow'] is None


def test_cvc_matches_existing_scorer_and_respects_held_speaker():
    prompts, rows, paths = cvc_data()
    for speaker in ('female', 'male'):
        index = ('female', 'male').index(speaker)
        ref = cvc_evaluate(paths, prompts, query_speakers=(index,))
        result = score('cvc', speaker, rows, paths)
        for key in ('accuracy', 'fast', 'slow'):
            assert result[key] == pytest.approx(ref[key])
        assert result['onset'] == pytest.approx(1 - ref['pair_error'])
        assert result['pairs'] == pytest.approx({k: 1 - v for k, v in ref['pairs'].items()})
    female = score('cvc', 'female', rows, paths)
    assert female['fast'] != female['slow']


def test_ties_are_shared_and_constant_digit_consistency_is_undefined():
    held, rows, paths = digit_data()
    paths = [np.zeros_like(x) for x in paths]
    result = score('digits', held, rows, paths)
    assert result['accuracy'] == pytest.approx(.1)
    assert result['consistency'] is None
    prompts, rows, paths = cvc_data()
    paths = [np.zeros_like(x) for x in paths]
    result = score('cvc', 'male', rows, paths)
    assert result['accuracy'] == pytest.approx(1 / len(prompts))
    assert result['onset'] == .5


def test_bad_order_missing_metadata_and_malformed_paths_rejected():
    held, rows, paths = digit_data()
    with pytest.raises(ValueError, match='order'):
        score('digits', held, rows[::-1], paths)
    with pytest.raises(ValueError, match='row'):
        score('digits', held, [{}] * len(rows), paths)
    for invalid in (np.zeros((2, 7)), np.full((2, 8), np.nan), np.empty((0, 8)), np.zeros((2, 8), complex)):
        with pytest.raises(ValueError):
            score('digits', held, rows, [invalid] + paths[1:])
    with pytest.raises(ValueError):
        score('unknown', held, rows, paths)
    _, rows, paths = cvc_data()
    with pytest.raises(ValueError, match='order'):
        score('cvc', 'female', rows[::-1], paths)
