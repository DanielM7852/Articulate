"""Evaluation metrics. All pure functions on numpy arrays, so each one is unit-tested on hand-made inputs."""
from __future__ import annotations

import numpy as np
from scipy.stats import spearmanr

CLASSES = ("s", "sh")


def confusion(true: list[str], pred: list[str], classes=CLASSES, extra=("none",)) -> dict:
    """Counts[true][pred]. Rows are the true classes; columns add 'none' (system gave no answer)."""
    cols = list(classes) + list(extra)
    m = {t: {p: 0 for p in cols} for t in classes}
    for t, p in zip(true, pred):
        if t in m:
            m[t][p if p in cols else "none"] += 1
    return m


def macro_f1(true: list[str], pred: list[str], classes=CLASSES) -> float:
    """Mean over classes of F1 = 2PR/(P+R). A 'none' answer counts as a miss for recall and never as a false alarm,
    so a system that abstains often is penalised through recall, not hidden."""
    f1s = []
    for c in classes:
        tp = sum(1 for t, p in zip(true, pred) if t == c and p == c)
        fp = sum(1 for t, p in zip(true, pred) if t != c and p == c)
        fn = sum(1 for t, p in zip(true, pred) if t == c and p != c)
        prec = tp / (tp + fp) if tp + fp else 0.0
        rec = tp / (tp + fn) if tp + fn else 0.0
        f1s.append(2 * prec * rec / (prec + rec) if prec + rec else 0.0)
    return float(np.mean(f1s))


def jitter(trace: np.ndarray) -> float:
    """Frame-to-frame wobble of a continuous trace during a sound that should be steady: the standard deviation of
    consecutive differences, using only pairs where both frames are valid (not NaN). Lower is steadier."""
    d = np.diff(trace)
    d = d[np.isfinite(d)]
    return float(np.std(d)) if len(d) >= 2 else float("nan")


def flip_rate(classes: np.ndarray) -> float:
    """Share of consecutive valid frame pairs whose S/SH decision changes. Empty strings mean 'no decision'."""
    pairs = [(a, b) for a, b in zip(classes[:-1], classes[1:]) if a and b]
    return float(np.mean([a != b for a, b in pairs])) if pairs else float("nan")


def glide_direction(t: np.ndarray, pos: np.ndarray) -> dict:
    """How well a trace follows a glide. pos: 0 = S-like .. 1 = SH-like.
    rho:   Spearman rank correlation of position with time (+1 = always rising toward SH, -1 = always toward S).
    delta: median of the last fifth of the glide minus median of the first fifth (net movement, signed)."""
    ok = np.isfinite(pos)
    t, pos = t[ok], pos[ok]
    if len(pos) < 5:
        return {"rho": float("nan"), "delta": float("nan"), "n": int(len(pos))}
    k = max(1, len(pos) // 5)
    rho = spearmanr(t, pos).statistic if np.ptp(pos) > 0 else 0.0
    return {"rho": float(rho), "delta": float(np.median(pos[-k:]) - np.median(pos[:k])), "n": int(len(pos))}


def onset_delay(t_avail: np.ndarray, decisions: np.ndarray, target: str, start_s: float, hold: int = 2) -> float:
    """Seconds from the true start of a sound until the system first shows the correct class and holds it for
    `hold` consecutive frames. t_avail is when each frame's answer becomes visible (frame time + processing delay).
    NaN if it never does."""
    run = 0
    for ta, d in zip(t_avail, decisions):
        run = run + 1 if d == target else 0
        if run >= hold:
            return float(ta - start_s)
    return float("nan")


def runs(mask: np.ndarray, min_len: int) -> list[tuple[int, int]]:
    """[start, end) index ranges where mask is True for at least min_len consecutive frames (debouncing)."""
    out, i, n = [], 0, len(mask)
    while i < n:
        if mask[i]:
            j = i
            while j < n and mask[j]:
                j += 1
            if j - i >= min_len:
                out.append((i, j))
            i = j
        else:
            i += 1
    return out


def overlaps(a0: float, a1: float, b0: float, b1: float, tol: float = 0.0) -> bool:
    return a0 < b1 + tol and b0 < a1 + tol
