"""Matching and repeatability of held-speaker latent trajectories.

Digit consistency is the mean DTW distance between pairs of the held speaker's
five takes of each digit divided by the mean distance between different digits.
It is undefined when the latter is zero, in which case it is returned as None.
"""

from itertools import combinations, product

import numpy as np

from fast_dtw import _paths


def _distances(arrays, pairs):
    values = np.concatenate(arrays)
    offsets = np.cumsum([0] + [len(a) for a in arrays], dtype=np.int64)
    pairs = np.asarray(pairs, dtype=np.int64).reshape(-1, 2)
    distances = np.empty(len(pairs))
    for start in range(0, len(pairs), 16):
        aa, bb, _, counts = _paths(values, offsets, pairs[start : start + 16])
        norms = np.linalg.norm(values[aa] - values[bb], axis=1)
        distances[start : start + 16] = np.add.reduceat(norms, np.cumsum(counts) - counts) / counts
    if not np.isfinite(distances).all():
        raise ValueError("Nonfinite DTW distance")
    return distances


def _arrays(rows, paths):
    if not isinstance(rows, (list, tuple)) or not isinstance(paths, (list, tuple)) or len(rows) != len(paths):
        raise ValueError("Rows and paths must be parallel lists")
    arrays = []
    for path in paths:
        try:
            array = np.asarray(path)
            if np.iscomplexobj(array):
                raise ValueError("Complex paths are not supported")
            array = np.asarray(array, dtype=np.float64)
        except (TypeError, ValueError) as exc:
            raise ValueError("Expected numeric paths") from exc
        if array.ndim != 2 or array.shape[1] != 8 or not len(array) or not np.isfinite(array).all():
            raise ValueError("Paths must be nonempty finite matrices with eight columns")
        arrays.append(array)
    return arrays


def _digits(held, rows, arrays):
    try:
        voices = sorted({r['speaker'] for r in rows})
        others = sorted(set(voices) - {held})
        expected = [(s, d, 10) for s, d in product(others, range(10))]
        expected += [(s, d, t) for s, d, t in product(others + [held], range(10), range(5))]
        actual = [(r['speaker'], r['digit'], r['take']) for r in rows]
    except (KeyError, TypeError) as exc:
        raise ValueError("Invalid digit row") from exc
    if held not in voices or len(others) != 5 or actual != expected:
        raise ValueError("Expected digit rows in speaker_folds evaluation order")
    match = [(300 + d * 5 + t, r * 10 + c)
             for d, t, r, c in product(range(10), range(5), range(5), range(10))]
    within = [(300 + d * 5 + t, 300 + d * 5 + u)
              for d in range(10) for t, u in combinations(range(5), 2)]
    between = [(300 + d * 5 + t, 300 + e * 5 + u)
               for d, e in combinations(range(10), 2) for t, u in product(range(5), repeat=2)]
    all_dist = _distances(arrays, match + within + between)
    matrix = all_dist[:len(match)].reshape(10, 5, 5, 10)
    tied = matrix == matrix.min(axis=-1, keepdims=True)
    credit = np.stack([tied[d, :, :, d] / tied[d].sum(axis=-1) for d in range(10)])
    same = np.stack([matrix[d, :, :, d] for d in range(10)])
    different = matrix[~np.broadcast_to(np.eye(10, dtype=bool)[:, None, None, :], matrix.shape)]
    intra = all_dist[len(match):len(match) + len(within)].mean()
    inter = all_dist[len(match) + len(within):].mean()
    return dict(accuracy=float(credit.mean()), onset=None, fast=None, slow=None,
                same_dtw=float(same.mean()), different_dtw=float(different.mean()),
                consistency=float(intra / inter) if inter else None,
                by_prompt={str(d): float(credit[d].mean()) for d in range(10)}, pairs={})


def _cvc(held, rows, arrays):
    try:
        prompts = sorted({r['prompt'] for r in rows})
        expected = list(product(('female', 'male'), ('fast', 'slow'), prompts))
        actual = [(r['speaker'], r['speed'], r['prompt']) for r in rows]
    except (KeyError, TypeError) as exc:
        raise ValueError("Invalid CVC row") from exc
    if held not in ('female', 'male') or len(prompts) < 2 or actual != expected:
        raise ValueError("Expected CVC rows in speaker_folds evaluation order")
    if any(not isinstance(p, str) or len(p) != 3 for p in prompts):
        raise ValueError("Expected three-letter CVC prompts")
    n = len(prompts)
    query = ('female', 'male').index(held)
    pairs = [(query * 2 * n + speed * n + q, (1 - query) * 2 * n + speed * n + ref)
             for speed, q, ref in product(range(2), range(n), range(n))]
    matrix = _distances(arrays, pairs).reshape(2, n, n)
    tied = matrix == matrix.min(axis=-1, keepdims=True)
    credit = np.diagonal(tied, axis1=1, axis2=2) / tied.sum(axis=-1)
    onset = {}
    for i, j in combinations(range(n), 2):
        if prompts[i][1:] != prompts[j][1:]:
            continue
        delta = np.concatenate((matrix[:, i, i] - matrix[:, i, j],
                                matrix[:, j, j] - matrix[:, j, i]))
        onset['/'.join((prompts[i], prompts[j]))] = float(np.mean((delta < 0) + 0.5 * (delta == 0)))
    if not onset:
        raise ValueError("Expected at least one onset contrast")
    diagonal = np.broadcast_to(np.eye(n, dtype=bool), matrix.shape)
    return dict(accuracy=float(credit.mean()), onset=float(np.mean(list(onset.values()))),
                fast=float(credit[0].mean()), slow=float(credit[1].mean()),
                same_dtw=float(matrix[diagonal].mean()), different_dtw=float(matrix[~diagonal].mean()),
                consistency=None, by_prompt={p: float(credit[:, i].mean()) for i, p in enumerate(prompts)},
                pairs=onset)


def score(corpus, held, rows, paths):
    """Score held-speaker queries against reference trajectories with ties shared."""
    if corpus not in ('digits', 'cvc'):
        raise ValueError("Expected digits or cvc corpus")
    arrays = _arrays(rows, paths)
    return _digits(held, rows, arrays) if corpus == 'digits' else _cvc(held, rows, arrays)
