"""Experimental feature alignment and reference-fitted PCA for replay."""

import numpy as np
from sklearn.decomposition import PCA


def _matrix(value):
    try:
        value = np.asarray(value, dtype=float)
    except (TypeError, ValueError) as exc:
        raise ValueError("expected a finite frame matrix") from exc
    if value.ndim != 2 or not all(value.shape) or not np.isfinite(value).all():
        raise ValueError("expected a nonempty finite frame matrix")
    return value


def _pair(reference, query):
    reference, query = _matrix(reference), _matrix(query)
    if reference.shape[1] != query.shape[1]:
        raise ValueError("feature widths differ")
    return reference, query


def progress(reference, query):
    """Online DTW with committed positions, zero to three reference frames per update.

    Keep several possible paths, including those behind the displayed point.
    A step of two or three skips reference frames at a cost proportional to
    the typical distance between adjacent frames. Only the display commits.
    """
    reference, query = _pair(reference, query)
    previous = np.full(len(reference), np.inf)
    previous[0] = 0.0
    step = np.linalg.norm(np.diff(reference, axis=0), axis=1)
    penalty = 0.25 * np.median(step) if len(step) else 0.0
    position = 0
    result = []
    for frame in query:
        distances = np.linalg.norm(reference - frame, axis=1)
        candidates = previous.copy()
        for jump in range(1, min(4, len(reference))):
            candidates[jump:] = np.minimum(candidates[jump:], previous[:-jump] + (jump - 1) * penalty)
        current = distances + candidates
        best = int(np.argmin(current))
        position = min(max(best, position), position + 3)
        result.append(position)
        previous = current - current[best]
    return np.asarray(result, dtype=int)


def offline_progress(reference, query):
    """Full utterance DTW, with the last reference index for each query frame."""
    reference, query = _pair(reference, query)
    n, m = len(query), len(reference)
    cost = np.full((n + 1, m + 1), np.inf)
    cost[0, 0] = 0
    parent = np.zeros((n, m), dtype=np.uint8)
    for i in range(1, n + 1):
        for j in range(1, m + 1):
            choices = (cost[i - 1, j - 1], cost[i - 1, j], cost[i, j - 1])
            direction = int(np.argmin(choices))
            parent[i - 1, j - 1] = direction
            cost[i, j] = choices[direction] + np.linalg.norm(query[i - 1] - reference[j - 1])
    result = np.zeros(n, dtype=int)
    i, j = n, m
    while i and j:
        result[i - 1] = max(result[i - 1], j - 1)
        direction = parent[i - 1, j - 1]
        if direction != 2:
            i -= 1
        if direction != 1:
            j -= 1
    return result


def project(references, clips):
    """Fit PCA and coordinate ranges solely on the two accepted references."""
    if len(references) != 2:
        raise ValueError("two references required")
    refs = [_matrix(x) for x in references]
    samples = [_matrix(x) for x in clips]
    width = refs[0].shape[1]
    if width < 3 or sum(len(x) for x in refs) < 3 or any(x.shape[1] != width for x in refs + samples):
        raise ValueError("PCA requires matching widths and at least three features and frames")
    model = PCA(n_components=3, svd_solver="full")
    fitted = model.fit_transform(np.concatenate(refs))
    low, high = fitted.min(axis=0), fitted.max(axis=0)
    scale = np.where(high > low, high - low, 1.0)
    return [np.clip((model.transform(x) - low) / scale, 0, 1) for x in samples]
