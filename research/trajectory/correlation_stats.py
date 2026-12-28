"""Within-group correlations and exact speaker-level sign-flip tests."""

from itertools import product

import numpy as np
from scipy.stats import rankdata


def _corr(a, b):
    dot = a.T @ b
    aa = np.linalg.norm(a, axis=0)
    bb = np.linalg.norm(b, axis=0)
    denominator = aa[:, None] * bb[None, :]
    result = np.full(dot.shape, np.nan)
    np.divide(dot, denominator, out=result, where=denominator > 0)
    return np.clip(result, -1, 1)


def correlations(x, y, groups):
    """Correlate within-group residuals, independently for one speaker."""
    x, y, groups = np.asarray(x, dtype=float), np.asarray(y, dtype=float), np.asarray(groups)
    if (
        x.ndim != 2
        or x.shape[1] != 2
        or y.ndim != 2
        or not y.shape[1]
        or not len(x)
        or len(y) != len(x)
        or groups.ndim != 1
        or len(groups) != len(x)
        or not np.isfinite(x).all()
        or not np.isfinite(y).all()
    ):
        raise ValueError("expected finite x [n,2], y [n,d], and groups [n]")
    if groups.dtype.kind in "fc" and not np.isfinite(groups).all():
        raise ValueError("group labels must be finite")
    raw = np.column_stack([x, y])
    centered, ranks = np.empty_like(raw), np.empty_like(raw)
    for group in np.unique(groups):
        mask = groups == group
        values = raw[mask]
        centered[mask] = np.where(np.ptp(values, axis=0) == 0, 0, values - values.mean(axis=0))
        ranked = rankdata(values, axis=0, method="average")
        ranks[mask] = ranked - ranked.mean(axis=0)
    a, b = centered[:, :2], centered[:, 2:]
    partial = np.full((2, y.shape[1]), np.nan)
    for i in range(2):
        target, other = a[:, i], a[:, 1 - i]
        denom = other @ other
        if denom:
            xr = target - other * (other @ target / denom)
            yr = b - np.outer(other, other @ b / denom)
        else:
            xr, yr = target, b
        # Roundoff from perfect predictions must not create a spurious result.
        if np.linalg.norm(xr) <= 1e-12 * np.linalg.norm(target):
            continue
        invalid = np.linalg.norm(yr, axis=0) <= 1e-12 * np.linalg.norm(b, axis=0)
        partial[i] = _corr(xr[:, None], yr)[0]
        partial[i, invalid] = np.nan
    return dict(pearson=_corr(a, b), spearman=_corr(ranks[:, :2], ranks[:, 2:]), partial=partial)


def exact_signflip(r):
    """Enumerate shared speaker sign flips and two-sided max-statistic p values."""
    r = np.asarray(r, dtype=float)
    if r.ndim != 2 or not all(r.shape) or not np.isfinite(r).all() or len(r) > 20:
        raise ValueError("expected finite [speakers, tests] with at most 20 speakers")
    observed = np.abs(r.mean(axis=0))
    raw = np.zeros(r.shape[1], dtype=int)
    maximum = np.zeros(r.shape[1], dtype=int)
    for signs in product((-1, 1), repeat=len(r)):
        value = np.abs(np.asarray(signs) @ r / len(r))
        tol = 1e-12 * np.maximum(1, observed)
        raw += value >= observed - tol
        maximum += np.max(value) >= observed - tol
    return raw / (2 ** len(r)), maximum / (2 ** len(r))
