"""Metrics for held-speaker digit trajectories."""

import numpy as np

from fast_dtw import _paths


def digit_metrics(refs, queries, held_digits=(0, 9)):
    """Score query trajectories against five reference speakers per digit."""
    try:
        if len(refs) != 5 or any(len(row) != 10 for row in refs):
            raise ValueError("Expected five reference speakers and ten digits")
        if len(queries) != 10 or any(len(row) != 5 for row in queries):
            raise ValueError("Expected ten query digits and five takes")
        held = tuple(held_digits)
        if (
            len(held) != 2
            or len(set(held)) != 2
            or any(
                not isinstance(i, (int, np.integer)) or isinstance(i, (bool, np.bool_)) or not 0 <= i < 10
                for i in held
            )
        ):
            raise ValueError("Expected two distinct held digit indices")
        arrays = []
        for x in [x for row in refs for x in row] + [x for row in queries for x in row]:
            if np.iscomplexobj(x):
                raise ValueError("Complex paths are unsupported")
            a = np.asarray(x, dtype=np.float64)
            if a.ndim != 2 or min(a.shape) == 0 or not np.isfinite(a).all():
                raise ValueError("Paths must be nonempty finite matrices")
            arrays.append(a)
        if len({a.shape[1] for a in arrays}) != 1:
            raise ValueError("Path widths must match")
    except (TypeError, IndexError) as exc:
        raise ValueError("Malformed trajectories") from exc
    values = np.concatenate(arrays)
    offsets = np.cumsum([0] + [len(a) for a in arrays], dtype=np.int64)
    pairs = [
        (50 + d * 5 + t, r * 10 + c)
        for d in range(10)
        for t in range(5)
        for r in range(5)
        for c in range(10)
    ]
    within = [
        (50 + d * 5 + t, 50 + d * 5 + u) for d in range(10) for t in range(5) for u in range(t + 1, 5)
    ]
    between = [
        (50 + d * 5 + t, 50 + e * 5 + u)
        for d in range(10)
        for e in range(d + 1, 10)
        for t in range(5)
        for u in range(5)
    ]
    all_pairs = np.asarray(pairs + within + between, dtype=np.int64)
    dist = np.empty(len(all_pairs))
    for start in range(0, len(all_pairs), 16):
        aa, bb, _, counts = _paths(values, offsets, all_pairs[start : start + 16])
        ds = np.linalg.norm(values[aa] - values[bb], axis=1)
        dist[start : start + 16] = np.add.reduceat(ds, np.cumsum(counts) - counts) / counts
    scores = dist[: len(pairs)].reshape(10, 5, 5, 10)
    ties = scores == scores.min(axis=-1, keepdims=True)
    credit = np.stack([ties[d, :, :, d] / ties[d].sum(axis=-1) for d in range(10)])
    pair_scores = scores[list(held)][..., list(held)]
    pair_ties = pair_scores == pair_scores.min(axis=-1, keepdims=True)
    pair_credit = np.stack([pair_ties[i, :, :, i] / pair_ties[i].sum(axis=-1) for i in range(2)])
    first = (
        np.concatenate([np.diff(a, axis=0).ravel() for a in arrays[50:] if len(a) >= 2])
        if any(len(a) >= 2 for a in arrays[50:])
        else np.array([])
    )
    second = (
        np.concatenate([np.diff(a, n=2, axis=0).ravel() for a in arrays[50:] if len(a) >= 3])
        if any(len(a) >= 3 for a in arrays[50:])
        else np.array([])
    )
    first_rms = np.sqrt(np.mean(first**2)) if first.size else 0.0
    second_rms = np.sqrt(np.mean(second**2)) if second.size else 0.0
    between_mean = dist[len(pairs) + len(within) :].mean()
    if not between_mean:
        raise ValueError("Undefined repeat ratio for indistinguishable digits")
    return dict(
        ten_way=float(credit.mean()),
        seen=float(np.delete(credit, held, axis=0).mean()),
        unseen=float(credit[list(held)].mean()),
        unseen_pair=float(pair_credit.mean()),
        repeat_ratio=float(dist[len(pairs) : len(pairs) + len(within)].mean() / between_mean),
        jitter=float(second_rms / first_rms) if first_rms else 0.0,
    )
