"""Cross-speaker ABX using train-only normalization and PCA."""

from collections import defaultdict
from functools import lru_cache

import numpy as np
from scipy.spatial.distance import cdist
from sklearn.decomposition import PCA


def dtw(a, b):
    a, b = np.asarray(a, dtype=float), np.asarray(b, dtype=float)
    if (
        a.ndim != 2
        or b.ndim != 2
        or min(a.shape) == 0
        or min(b.shape) == 0
        or a.shape[1] != b.shape[1]
        or not np.isfinite(a).all()
        or not np.isfinite(b).all()
    ):
        raise ValueError("Expected finite, nonempty frame matrices with equal widths")
    costs = cdist(a, b, metric="euclidean")
    total = np.full((len(a) + 1, len(b) + 1), np.inf)
    lengths = np.zeros(total.shape, dtype=int)
    total[0, 0] = 0
    for i in range(1, len(a) + 1):
        for j in range(1, len(b) + 1):
            prev = min(
                (
                    (total[i - 1, j - 1], 0, i - 1, j - 1),
                    (total[i - 1, j], 1, i - 1, j),
                    (total[i, j - 1], 2, i, j - 1),
                )
            )
            total[i, j] = costs[i - 1, j - 1] + prev[0]
            lengths[i, j] = lengths[prev[2], prev[3]] + 1
    return float(total[-1, -1] / lengths[-1, -1])


def evaluate(rows, features, dims=(4,)):
    rows = list(rows)
    fields = ("id", "speaker", "consonant", "vowel")
    if not rows or any(
        not isinstance(r, dict) or any(not isinstance(r.get(k), str) or not r[k] for k in fields)
        for r in rows
    ):
        raise ValueError("Rows require nonempty string identifiers and labels")
    ids = [r["id"] for r in rows]
    speakers = sorted({r["speaker"] for r in rows})
    consonants = sorted({r["consonant"] for r in rows})
    if (
        len(ids) != len(set(ids))
        or len(speakers) < 2
        or len(consonants) != 2
        or len({r["vowel"] for r in rows}) != 1
    ):
        raise ValueError("Require unique IDs, two or more speakers, two consonants, and one vowel")
    dims = tuple(dims)
    if len(set(dims)) != len(dims) or any(
        not isinstance(d, int) or isinstance(d, bool) or d <= 0 for d in dims
    ):
        raise ValueError("PCA dimensions must be distinct positive integers")
    arrays = {}
    for key in ids:
        if key not in features:
            raise ValueError(f"Missing features for {key}")
        a = np.asarray(features[key], dtype=float)
        if a.ndim != 2 or min(a.shape) == 0 or not np.isfinite(a).all():
            raise ValueError(f"Invalid features for {key}")
        arrays[key] = a
    if len({a.shape[1] for a in arrays.values()}) != 1:
        raise ValueError("Inconsistent feature widths")
    groups = defaultdict(list)
    for r in rows:
        groups[r["speaker"], r["consonant"]].append(r["id"])
    if len(groups) != len(speakers) * 2:
        raise ValueError("Each speaker must have both consonants")
    output = []
    for held in speakers:
        train = np.concatenate([arrays[r["id"]] for r in rows if r["speaker"] != held])
        mean, scale = train.mean(axis=0), train.std(axis=0)
        scale[scale == 0] = 1
        normalized = {key: (a - mean) / scale for key, a in arrays.items()}
        train = (train - mean) / scale
        if dims and max(dims) > min(train.shape):
            raise ValueError("PCA dimension exceeds training frames or feature width")
        projections = [("full", normalized)]
        for d in dims:
            model = PCA(n_components=d, svd_solver="randomized", random_state=0).fit(train)
            projections.append((f"pca{d}", {k: model.transform(a) for k, a in normalized.items()}))
        for name, mapped in projections:

            @lru_cache(maxsize=None)
            def distance(a, b):
                return dtw(mapped[a], mapped[b])

            errors = 0.0
            trials = 0
            for ref in speakers:
                if ref == held:
                    continue
                for label, other in (consonants, consonants[::-1]):
                    for x in groups[held, label]:
                        for a in groups[ref, label]:
                            for b in groups[ref, other]:
                                da, db = distance(x, a), distance(x, b)
                                errors += 0.5 if da == db else float(da > db)
                                trials += 1
            if not trials:
                raise ValueError(f"No valid trials for held-out speaker {held}")
            output.append(
                dict(
                    held_out=held,
                    representation=name,
                    trials=trials,
                    errors=errors,
                    error_rate=errors / trials,
                )
            )
    return output
