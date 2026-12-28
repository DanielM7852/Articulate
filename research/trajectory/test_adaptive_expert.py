import json

import numpy as np
import pytest
from sklearn.linear_model import Ridge
from sklearn.model_selection import GroupKFold
from sklearn.preprocessing import StandardScaler

import adaptive_expert as expert


def sample():
    rng = np.random.default_rng(12)
    n = 24
    controls = rng.normal(size=(n, 4))
    return dict(ids=np.array([f'id{i}' for i in range(n)]),
                speakers=np.repeat([f's{i}' for i in range(8)], 3),
                split=np.repeat(['train'] * 6 + ['test'] * 2, 3),
                accuracy=np.clip(5 + controls[:, 0], 0, 10),
                fluency=np.clip(5 + controls[:, 1], 0, 10), controls=controls,
                raw=rng.normal(size=(n, 12)), filtered=rng.normal(size=(n, 12)),
                full=rng.normal(size=(n, 1024)))


def test_validation():
    d = sample()
    expert.validate(d)
    for key, value in [('ids', np.repeat('same', 24)),
                       ('speakers', np.repeat('same', 24)),
                       ('controls', np.full((24, 4), np.nan)),
                       ('raw', np.zeros((24, 11))),
                       ('split', np.repeat('train', 24))]:
        with pytest.raises(ValueError):
            expert.validate({**d, key: value})
    with pytest.raises(ValueError):
        expert.validate({k: v for k, v in d.items() if k != 'full'})


def test_selection_matches_group_cv_reference():
    d = sample()
    mask = d['split'] == 'train'
    x, y, groups = d['controls'][mask], np.column_stack((d['accuracy'], d['fluency']))[mask], d['speakers'][mask]
    errors = np.zeros((5, 2))
    for train, valid in GroupKFold(5).split(x, y, groups):
        scale = StandardScaler().fit(x[train])
        for i, alpha in enumerate(expert.ALPHAS):
            pred = Ridge(alpha=alpha).fit(scale.transform(x[train]), y[train]).predict(scale.transform(x[valid]))
            errors[i] += np.abs(y[valid] - pred).sum(axis=0)
    np.testing.assert_array_equal(expert.select_alphas(x, y, groups), expert.ALPHAS[errors.argmin(axis=0)])


def test_no_test_label_leakage_and_deterministic():
    d = sample()
    rows, predictions = expert._analyze(d)
    changed = {**d, 'accuracy': d['accuracy'].copy(), 'fluency': d['fluency'].copy()}
    changed['accuracy'][d['split'] == 'test'] = 0
    changed['fluency'][d['split'] == 'test'] = 10
    other_rows, other_predictions = expert._analyze(changed)
    assert [(r['model'], r['target'], r['alpha']) for r in rows] == [
        (r['model'], r['target'], r['alpha']) for r in other_rows]
    assert [r['prediction'] for r in predictions] == [r['prediction'] for r in other_predictions]
    assert rows == expert.analyze(d)
    json.dumps(rows, allow_nan=False)
    mean = next(r for r in rows if r['model'] == 'mean')
    assert mean['pearson_r'] is None and mean['spearman_rho'] is None


def test_bootstrap_paired_by_speaker_and_constant():
    y = np.zeros(5)
    speakers = np.array(['a', 'a', 'a', 'b', 'b'])
    control = np.array([2., 2., 2., 4., 4.])
    prediction = np.ones(5)
    result = expert.bootstrap_improvement(y, prediction, control, speakers)
    assert result == expert.bootstrap_improvement(y, prediction, control, speakers)
    assert result == (2., 1., 3.)
    assert expert.correlation([1, 1], [1, 2]) is None
    assert expert.speaker_stats(np.ones(5), prediction, speakers) == (None, None)
