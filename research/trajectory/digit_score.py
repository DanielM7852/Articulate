"""Ten-choice cross-speaker matching for the held-out speaker experiment."""

import numpy as np

from fast_dtw import _paths


def evaluate(paths):
    """Score reference and query paths in the experiment's fixed ordering.

    The first 50 paths are five speakers by ten digits. The other 300 paths
    are six speakers by ten digits by five query takes. Speaker six is held
    out, and each training speaker is excluded from its own reference set.
    Ties share the credit for a correct answer.
    """
    if not isinstance(paths, (list, tuple)) or len(paths) != 350:
        raise ValueError("Expected 50 reference paths and 300 query paths")
    arrays = []
    for path in paths:
        try:
            value = np.asarray(path)
            if np.iscomplexobj(value):
                raise ValueError("Complex paths are not supported")
            value = np.asarray(value, dtype=np.float64)
        except (TypeError, ValueError) as exc:
            raise ValueError("Expected finite numeric paths") from exc
        if value.ndim != 2 or min(value.shape) == 0 or not np.isfinite(value).all():
            raise ValueError("Expected finite nonempty frame matrices")
        arrays.append(value)
    if len({a.shape[1] for a in arrays}) != 1:
        raise ValueError("Path widths must match")

    values = np.concatenate(arrays)
    offsets = np.cumsum([0] + [len(a) for a in arrays], dtype=np.int64)
    # Keep query as the first sequence, matching the evaluator's tie order.
    pairs = np.array([
        (50 + speaker * 50 + digit * 5 + take, ref * 10 + candidate)
        for speaker in range(6)
        for digit in range(10)
        for take in range(5)
        for ref in range(5)
        if speaker != ref
        for candidate in range(10)
    ], dtype=np.int64)
    distances = np.empty(len(pairs), dtype=np.float64)
    batch_size = max(1, min(16, 131072 // values.shape[1]))
    for start in range(0, len(pairs), batch_size):
        aa, bb, _, counts = _paths(values, offsets, pairs[start : start + batch_size])
        selected = np.linalg.norm(values[aa] - values[bb], axis=1)
        distances[start : start + batch_size] = np.add.reduceat(selected, np.cumsum(counts) - counts) / counts
    if not np.isfinite(distances).all():
        raise FloatingPointError("Nonfinite distance")

    # There are four reference speakers for each familiar query and five for
    # each held-out query. The loops above order candidate last.
    familiar = distances[:10000].reshape(5, 10, 5, 4, 10)
    unseen = distances[10000:].reshape(10, 5, 5, 10)

    def credit(d, digit_axis):
        tied = d == d.min(axis=-1, keepdims=True)
        indices = np.arange(10)
        shape = [1] * (tied.ndim - 1)
        shape[digit_axis] = 10
        correct = np.take_along_axis(tied, np.broadcast_to(indices.reshape(shape), tied.shape[:-1])[..., None], axis=-1)[..., 0]
        return correct / tied.sum(axis=-1)

    familiar_credit = credit(familiar, 1)
    unseen_credit = credit(unseen, 0)
    return dict(
        unseen=float(unseen_credit.mean()),
        familiar=float(familiar_credit.mean()),
        digits=unseen_credit.mean(axis=(1, 2)).tolist(),
    )
