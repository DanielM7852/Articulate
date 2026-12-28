"""Descriptive per-recording responses and speaker-balanced component ranking."""

import numpy as np


def response(x, y):
    """Return Pearson correlations and slopes across levels for each clip and component."""
    x, y = np.asarray(x, dtype=float), np.asarray(y, dtype=float)
    if (
        x.ndim != 2
        or y.ndim != 3
        or x.shape != y.shape[:2]
        or not x.shape[0]
        or x.shape[1] < 2
        or not y.shape[2]
        or not np.isfinite(x).all()
        or not np.isfinite(y).all()
    ):
        raise ValueError("expected finite nonempty [clips, levels] and [clips, levels, dims]")
    xc = x - x.mean(axis=1, keepdims=True)
    yc = y - y.mean(axis=1, keepdims=True)
    xx = np.sum(xc * xc, axis=1)
    if np.any(np.ptp(x, axis=1) == 0) or np.any(xx == 0):
        raise ValueError("levels must vary within every clip")
    yc = np.where((np.ptp(y, axis=1) == 0)[:, None, :], 0.0, yc)
    xy = np.sum(xc[:, :, None] * yc, axis=1)
    yy = np.sum(yc * yc, axis=1)
    slope = xy / xx[:, None]
    denom = np.sqrt(xx[:, None] * yy)
    r = np.full_like(slope, np.nan)
    np.divide(xy, denom, out=r, where=denom > 0)
    return r, slope


def rank_components(r, slope, speaker_ids, scale):
    """Rank by equal-speaker mean correlation times absolute standardized slope.

    This descriptive discovery heuristic treats undefined correlations as zero.
    It is not a significance test or evidence of held-out performance.
    """
    r, slope = np.asarray(r, dtype=float), np.asarray(slope, dtype=float)
    ids, scale = np.asarray(speaker_ids), np.asarray(scale, dtype=float)
    if (
        r.ndim != 2
        or slope.shape != r.shape
        or not all(r.shape)
        or ids.ndim != 1
        or len(ids) != len(r)
        or not all(isinstance(v, str) for v in ids)
        or np.isinf(r).any()
        or not np.isfinite(slope).all()
        or scale.shape not in ((), (r.shape[1],))
        or not np.isfinite(scale).all()
        or np.any(scale <= 0)
    ):
        raise ValueError("invalid correlations, slopes, speakers or scale")
    groups = np.unique(ids)
    clean = np.nan_to_num(r, nan=0.0)
    avg_r = np.mean([clean[ids == group].mean(axis=0) for group in groups], axis=0)
    avg_slope = np.mean([slope[ids == group].mean(axis=0) for group in groups], axis=0)
    score = avg_r * np.abs(avg_slope) / scale
    order = np.lexsort((np.arange(r.shape[1]), -np.abs(score)))
    return order, score
