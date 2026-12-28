"""Cross-speaker matching for one held-out take per prompt and speed."""

from itertools import combinations
import re

import numpy as np

from fast_dtw import _paths


def evaluate(paths, prompts, *, query_speakers=(0, 1)):
    """Score paths ordered by speaker, speed, then prompt.

    The prompt's two-character suffix defines the controlled comparisons.
    A nearest-reference tie shares its credit among the tied references.
    """
    if not isinstance(prompts, (list, tuple)) or not prompts:
        raise ValueError("Expected distinct three-letter CVC labels")
    if any(not isinstance(p, str) or not re.fullmatch(r"[a-z][aiu][a-z]", p) for p in prompts):
        raise ValueError("Expected distinct three-letter CVC labels")
    if len(set(prompts)) != len(prompts):
        raise ValueError("Expected distinct three-letter CVC labels")
    n = len(prompts)
    pairs = [(i, j) for i, j in combinations(range(n), 2) if prompts[i][1:] == prompts[j][1:]]
    if not pairs:
        raise ValueError("At least one pair with a shared suffix is required")
    if not isinstance(paths, (list, tuple)) or len(paths) != 4 * n:
        raise ValueError("Expected one path per speaker, speed and prompt")
    arrays = []
    for path in paths:
        try:
            array = np.asarray(path)
            if np.iscomplexobj(array):
                raise ValueError("Complex paths are not supported")
            array = np.asarray(array, dtype=np.float64)
        except (TypeError, ValueError) as exc:
            raise ValueError("Expected finite numeric paths") from exc
        if array.ndim != 2 or min(array.shape) == 0 or not np.isfinite(array).all():
            raise ValueError("Expected finite nonempty frame matrices")
        arrays.append(array)
    if len({array.shape[1] for array in arrays}) != 1:
        raise ValueError("Path widths must match")

    if query_speakers not in ((0,), (1,), (0, 1)):
        raise ValueError("Invalid query speakers")
    values = np.concatenate(arrays)
    offsets = np.cumsum([0] + [len(a) for a in arrays], dtype=np.int64)
    # Direction matters for the reference tie-breaking rules in the DTW path.
    indices = np.array([
        (speaker * 2 * n + speed * n + query, (1 - speaker) * 2 * n + speed * n + ref)
        for speaker in query_speakers
        for speed in range(2)
        for query in range(n)
        for ref in range(n)
    ], dtype=np.int64)
    distances = np.empty(len(indices), dtype=np.float64)
    # Keep the intermediate selected-frame arrays bounded for full-width inputs.
    batch_size = max(1, min(16, 131072 // values.shape[1]))
    for start in range(0, len(indices), batch_size):
        aa, bb, _, counts = _paths(values, offsets, indices[start:start + batch_size])
        selected = np.linalg.norm(values[aa] - values[bb], axis=1)
        distances[start:start + batch_size] = np.add.reduceat(selected, np.cumsum(counts) - counts) / counts
    if not np.isfinite(distances).all():
        raise FloatingPointError("Nonfinite distance")
    distances = distances.reshape(len(query_speakers), 2, n, n)
    minimum = distances.min(axis=-1, keepdims=True)
    ties = distances == minimum
    correct = np.diagonal(ties, axis1=2, axis2=3) / ties.sum(axis=-1)
    errors = {}
    for i, j in pairs:
        delta_ij = distances[:, :, i, i] - distances[:, :, i, j]
        delta_ji = distances[:, :, j, j] - distances[:, :, j, i]
        both = np.stack((delta_ij, delta_ji))
        key = "/".join(sorted((prompts[i], prompts[j])))
        errors[key] = float(((both > 0) + 0.5 * (both == 0)).mean())
    return dict(
        accuracy=float(correct.mean()),
        pair_error=float(np.mean(list(errors.values()))),
        pairs=dict(sorted(errors.items())),
        fast=float(correct[:, 0].mean()),
        slow=float(correct[:, 1].mean()),
    )
