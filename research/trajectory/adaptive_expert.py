"""Speaker-held-out associations with learner scores; this is not a grader.

The official test split is used only for final evaluation. CV and scaling use
training speakers alone. Associations are observational, not causal evidence.
"""

import csv
from pathlib import Path

import numpy as np
from scipy.stats import rankdata
from sklearn.linear_model import Ridge
from sklearn.model_selection import GroupKFold
from sklearn.preprocessing import StandardScaler

DATA = Path(__file__).resolve().parents[2] / '.data/trajectory'
ALPHAS = np.array([1., 10., 100., 1000., 10000.])
TARGETS = ('accuracy', 'fluency')


def validate(data):
    """Reject incomplete, nonfinite, overlapping, or incorrectly shaped inputs."""
    required = ('ids', 'speakers', 'split', *TARGETS, 'controls', 'raw', 'filtered', 'full')
    missing = set(required) - set(data)
    if missing:
        raise ValueError(f'Missing keys: {sorted(missing)}')
    result = {key: np.asarray(data[key]) for key in required}
    ids = result['ids']
    if ids.ndim != 1 or not len(ids):
        raise ValueError('ids must be a nonempty vector')
    n = len(ids)
    for key in ('ids', 'speakers', 'split'):
        a = result[key]
        if a.shape != (n,) or any(not isinstance(x, (str, np.str_)) or not x.strip() for x in a):
            raise ValueError(f'{key} must be a vector of nonempty strings')
    if len(set(ids)) != n:
        raise ValueError('ids must be unique')
    split, speakers = result['split'], result['speakers']
    if set(split) != {'train', 'test'}:
        raise ValueError('split must contain train and test only')
    if set(speakers[split == 'train']) & set(speakers[split == 'test']):
        raise ValueError('train/test speaker overlap')
    if len(set(speakers[split == 'train'])) < 5:
        raise ValueError('5-fold GroupKFold requires at least five train speakers')
    for key, shape in [('accuracy', (n,)), ('fluency', (n,)), ('controls', (n, 4)),
                       ('raw', (n, 12)), ('filtered', (n, 12)), ('full', (n, 1024))]:
        try:
            a = np.asarray(result[key], dtype=float)
        except (TypeError, ValueError) as exc:
            raise ValueError(f'{key} must be numeric') from exc
        if a.shape != shape or not np.isfinite(a).all():
            raise ValueError(f'{key} must have shape {shape} and finite values')
        if key in TARGETS and ((a < 0).any() or (a > 10).any()):
            raise ValueError(f'{key} scores must be between 0 and 10')
        result[key] = a
    return result


def select_alphas(x, y, groups):
    """Choose each target's alpha by pooled out-of-fold train MAE."""
    errors = np.zeros((len(ALPHAS), y.shape[1]))
    for train, valid in GroupKFold(n_splits=5).split(x, y, groups):
        scaler = StandardScaler().fit(x[train])
        xt, xv = scaler.transform(x[train]), scaler.transform(x[valid])
        center = y[train].mean(axis=0)
        u, singular, vt = np.linalg.svd(xt, full_matrices=False)
        projected = u.T @ (y[train] - center)
        test_v = xv @ vt.T
        for i, alpha in enumerate(ALPHAS):
            predicted = center + (test_v * (singular / (singular**2 + alpha))) @ projected
            errors[i] += np.abs(y[valid] - predicted).sum(axis=0)
    return ALPHAS[np.argmin(errors, axis=0)]


def correlation(a, b):
    a, b = np.asarray(a), np.asarray(b)
    if len(a) < 2 or np.ptp(a) == 0 or np.ptp(b) == 0:
        return None
    return float(np.corrcoef(a, b)[0, 1])


def speaker_stats(y, prediction, speakers):
    unique, inverse = np.unique(speakers, return_inverse=True)
    true_means = np.array([y[inverse == i].mean() for i in range(len(unique))])
    pred_means = np.array([prediction[inverse == i].mean() for i in range(len(unique))])
    return (correlation(y - true_means[inverse], prediction - pred_means[inverse]),
            correlation(true_means, pred_means))


def bootstrap_improvement(y, prediction, control_prediction, speakers, seed=42, draws=2000):
    """Equal-speaker mean control-minus-model MAE, with speaker percentile CI."""
    unique = np.unique(speakers)
    delta = np.array([np.mean(np.abs(y[speakers == s] - control_prediction[speakers == s]))
                      - np.mean(np.abs(y[speakers == s] - prediction[speakers == s]))
                      for s in unique])
    rng = np.random.default_rng(seed)
    means = delta[rng.integers(0, len(delta), size=(draws, len(delta)))].mean(axis=1)
    lo, hi = np.percentile(means, [2.5, 97.5])
    return float(delta.mean()), float(lo), float(hi)


def _analyze(data):
    d = validate(data)
    train, test = d['split'] == 'train', d['split'] == 'test'
    y = np.column_stack([d[t] for t in TARGETS])
    predictions = {'mean': np.tile(y[train].mean(axis=0), (test.sum(), 1))}
    choices = {'mean': [None, None]}
    for name in ('controls', 'raw', 'filtered', 'full'):
        x = d['controls'] if name == 'controls' else np.column_stack((d['controls'], d[name]))
        choices[name] = select_alphas(x[train], y[train], d['speakers'][train])
        scaler = StandardScaler().fit(x[train])
        xt, xv = scaler.transform(x[train]), scaler.transform(x[test])
        predictions[name] = np.column_stack([
            Ridge(alpha=choices[name][i], solver='svd').fit(xt, y[train, i]).predict(xv)
            for i in range(len(TARGETS))
        ])
    rows, pred_rows = [], []
    speakers, ids = d['speakers'][test], d['ids'][test]
    for i, target in enumerate(TARGETS):
        truth = y[test, i]
        for name, pred in predictions.items():
            values = pred[:, i]
            within, macro = speaker_stats(truth, values, speakers)
            improvement, lo, hi = bootstrap_improvement(truth, values, predictions['controls'][:, i], speakers)
            rows.append(dict(target=target, model=name, alpha=None if name == 'mean' else float(choices[name][i]),
                             train_n=int(train.sum()), test_n=int(test.sum()),
                             train_speakers=int(len(set(d['speakers'][train]))), test_speakers=int(len(set(speakers))),
                             mae=float(np.mean(np.abs(truth-values))), rmse=float(np.sqrt(np.mean((truth-values)**2))),
                             pearson_r=correlation(truth, values), spearman_rho=correlation(rankdata(truth), rankdata(values)),
                             within_speaker_pearson=within, speaker_mean_pearson=macro,
                             speaker_macro_mae_improvement=improvement, improvement_ci_low=lo, improvement_ci_high=hi))
            pred_rows.extend(dict(id=str(ident), speaker=str(speaker), target=target, model=name,
                                  truth=float(t), prediction=float(p))
                             for ident, speaker, t, p in zip(ids, speakers, truth, values))
    return rows, pred_rows


def analyze(data):
    """Return JSON-native held-out metrics, one row per target and model."""
    return _analyze(data)[0]


def write_csv(path, rows):
    path.parent.mkdir(parents=True, exist_ok=True)
    with path.open('w', newline='') as out:
        writer = csv.DictWriter(out, fieldnames=list(rows[0]))
        writer.writeheader()
        writer.writerows(rows)


def main():
    with np.load(DATA / 'adaptive' / 'learners.npz', allow_pickle=False) as archive:
        rows, predictions = _analyze(dict(archive))
    write_csv(DATA / 'adaptive' / 'expert.csv', rows)
    write_csv(Path(__file__).resolve().parent / 'expert_predictions.csv', predictions)
    print('Official test split used for final evaluation only; associations are observational.')
    print('Improvement and its speaker bootstrap CI weight each test speaker equally; positive favors the model.')


if __name__ == '__main__':
    main()
