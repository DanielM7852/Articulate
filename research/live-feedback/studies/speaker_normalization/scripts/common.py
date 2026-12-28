"""Shared helpers for the speaker-normalization research scripts.

Run every script from research/live-feedback with the project venv, e.g.
    .venv/bin/python studies/speaker_normalization/scripts/01_verify_and_describe.py

Nothing here writes outside studies/speaker_normalization/. Nothing here trains a classifier.
"""
from __future__ import annotations

import json
import sys
from pathlib import Path

import numpy as np
import pandas as pd
from scipy.linalg import solve_toeplitz
from scipy.signal import resample_poly

ROOT = Path(__file__).resolve().parents[3]          # research/live-feedback
sys.path.insert(0, str(ROOT))
OUT = Path(__file__).resolve().parents[1]           # studies/speaker_normalization
FIG = OUT / "figures"
RES = OUT / "results"
FIG.mkdir(exist_ok=True)
RES.mkdir(exist_ok=True)

from fricatives import manifest as M  # noqa: E402
from fricatives.metrics import macro_f1, confusion  # noqa: E402

SPEAKERS = ["awb", "bdl", "clb", "jmk", "ksp", "rms", "slt"]   # sorted, as in fricatives.run
DEV = ("bdl", "clb")
WIN_S = 0.025

# Palette: the validated default categorical slots (light mode). Orange/aqua are low-contrast on white:
# every series carries a direct text label.
BLUE, ORANGE, AQUA = "#257de0", "#f47230", "#00b894"
INK, INK2, GRID = "#191919", "#666666", "#e6e6e6"

SYSTEMS = {"rule": "position", "rule_cal": "position_cal", "lr": "p_lr", "lr_bands": "p_lr_bands",
           "lr_cal": "p_lr_cal"}


def style(ax):
    ax.spines[["top", "right"]].set_visible(False)
    ax.spines[["left", "bottom"]].set_color(INK2)
    ax.tick_params(colors=INK2, labelsize=8)
    ax.grid(axis="y", color=GRID, linewidth=0.8)
    ax.set_axisbelow(True)


def load_manifest() -> pd.DataFrame:
    return pd.read_csv(ROOT / "data" / "arctic_manifest.csv")


def load_specialist(cols=None) -> pd.DataFrame:
    return pd.read_parquet(ROOT / "data" / "cache" / "specialist.parquet", columns=cols)


def load_acoustic(cols=None) -> pd.DataFrame:
    return pd.read_parquet(ROOT / "data" / "cache" / "acoustic.parquet", columns=cols)


def enrol_clip_set(ac: pd.DataFrame, man: pd.DataFrame, n: int = 20) -> set[str]:
    """Identical rule to fricatives.run.enrol_clips (re-implemented on DataFrames)."""
    has_sh = set(man.loc[man.label == "sh", "clip_id"])
    out = set()
    for spk, d in ac.groupby("speaker_id"):
        out |= set(sorted(c for c in d.clip_id.unique() if c in has_sh)[:n])
    return out


def folds() -> list[dict]:
    return json.loads((ROOT / "studies" / "s_vs_sh" / "results" / "folds.json").read_text())


def target_segments(man: pd.DataFrame, clips: set[str]) -> pd.DataFrame:
    s = man[man.label.isin(["s", "sh"]) & man.clip_id.isin(clips)].copy()
    s = s.reset_index(drop=True)
    s["seg_uid"] = np.arange(len(s))
    return s


def frames_in_segments(frames: pd.DataFrame, segs: pd.DataFrame) -> pd.DataFrame:
    """Attach seg_uid to frames whose window CENTRE (t - 12.5 ms) lies in [start_s, end_s] of a target segment.
    Mirrors fricatives.evaluate.segment_decisions (inclusive both ends). A frame can in principle match two
    abutting segments (centre exactly on a shared boundary); like the pipeline, it then counts for both."""
    out = []
    fr = frames.assign(tc=frames.t - WIN_S / 2)
    g = dict(tuple(fr.groupby("clip_id")))
    for clip, ss in segs.groupby("clip_id"):
        f = g.get(clip)
        if f is None:
            continue
        tc = f.tc.values
        for r in ss.itertuples():
            m = (tc >= r.start_s) & (tc <= r.end_s)
            if m.any():
                out.append(f[m].assign(seg_uid=r.seg_uid, label=r.label))
    return pd.concat(out, ignore_index=True)


def seg_decide(fs: pd.DataFrame, segs: pd.DataFrame, col: str, thr: float = 0.5, sh_high: bool = True) -> pd.Series:
    """Per segment: median of the finite values of `col`; 'sh' if median > thr (or < thr when sh_high=False)."""
    med = fs.dropna(subset=[col]).groupby("seg_uid")[col].median()
    med = med.reindex(segs.seg_uid)
    dec = np.where(med.isna(), "none", np.where((med > thr) if sh_high else (med < thr), "sh", "s"))
    return pd.Series(dec, index=segs.seg_uid)


def f1(true, pred) -> float:
    return macro_f1(list(true), list(pred))


def auc(pos: np.ndarray, neg: np.ndarray) -> float:
    """ROC-AUC = P(score_pos > score_neg) + 0.5 P(tie) (Mann-Whitney). pos/neg are 1-D score arrays."""
    pos, neg = np.asarray(pos, float), np.asarray(neg, float)
    pos, neg = pos[np.isfinite(pos)], neg[np.isfinite(neg)]
    if len(pos) == 0 or len(neg) == 0:
        return float("nan")
    from scipy.stats import rankdata
    r = rankdata(np.concatenate([pos, neg]))
    return float((r[: len(pos)].sum() - len(pos) * (len(pos) + 1) / 2) / (len(pos) * len(neg)))


def overlap_coef(a: np.ndarray, b: np.ndarray, lo: float, hi: float, bins: int = 120) -> float:
    """Overlapping coefficient OVL = integral of min(p_a(x), p_b(x)) dx, from normalised histograms on a shared grid.
    0 = no overlap, 1 = identical distributions."""
    edges = np.linspace(lo, hi, bins + 1)
    pa, _ = np.histogram(a, edges, density=True)
    pb, _ = np.histogram(b, edges, density=True)
    return float(np.minimum(pa, pb).sum() * (edges[1] - edges[0]))


def cohens_d(a, b) -> float:
    a, b = np.asarray(a, float), np.asarray(b, float)
    pooled = np.sqrt(((len(a) - 1) * a.var(ddof=1) + (len(b) - 1) * b.var(ddof=1)) / (len(a) + len(b) - 2))
    return float((a.mean() - b.mean()) / pooled)


def youden_threshold(s_vals, sh_vals) -> tuple[float, float]:
    """Diagnostic only (chosen ON the evaluation labels): threshold on centroid maximising balanced accuracy with
    rule 'SH if value < thr'. Returns (thr, balanced accuracy)."""
    s_vals, sh_vals = np.sort(np.asarray(s_vals, float)), np.sort(np.asarray(sh_vals, float))
    cand = np.unique(np.concatenate([s_vals, sh_vals]))
    cand = (cand[:-1] + cand[1:]) / 2 if len(cand) > 1 else cand
    tpr_sh = np.searchsorted(sh_vals, cand, side="left") / len(sh_vals)     # SH below thr
    tnr_s = 1 - np.searchsorted(s_vals, cand, side="left") / len(s_vals)    # S at/above thr
    ba = 0.5 * (tpr_sh + tnr_s)
    k = int(np.argmax(ba))
    return float(cand[k]), float(ba[k])


def write_json(obj, name: str):
    (RES / name).write_text(json.dumps(obj, indent=1, default=float))


def lpc_formants(seg, sr=11025, order=12):
    """Formant frequencies from LPC roots (autocorrelation method). Returns sorted freqs with bandwidth < 400 Hz."""
    y = resample_poly(seg, 441, 640)                      # 16000 -> 11025 Hz: formants up to ~5.5 kHz
    y = np.append(y[0], y[1:] - 0.97 * y[:-1]) * np.hamming(len(y))
    r = np.correlate(y, y, "full")[len(y) - 1: len(y) + order]
    if r[0] <= 0:
        return []
    a = solve_toeplitz(r[:-1], -r[1:])
    roots = np.roots(np.concatenate([[1.0], a]))
    roots = roots[np.imag(roots) > 0]
    f = np.angle(roots) * sr / (2 * np.pi)
    bw = -np.log(np.abs(roots)) * sr / np.pi
    keep = (f > 200) & (f < 5300) & (bw < 400)
    return sorted(f[keep])




# ---------------------------------------------------------------- speaker/clip-aware bootstrap of macro F1 -------
def _clip_counts(true: np.ndarray, pred: np.ndarray, cidx: np.ndarray, n: int) -> np.ndarray:
    cols = []
    for c in ("s", "sh"):
        cols += [(true == c) & (pred == c), (true != c) & (pred == c), (true == c) & (pred != c)]
    X = np.stack(cols, 1).astype(float)
    return np.stack([np.bincount(cidx, X[:, j], minlength=n) for j in range(6)], 1)


def f1_from_counts(C: np.ndarray) -> np.ndarray:
    out = []
    for k in (0, 3):
        tp, fp, fn = C[..., k], C[..., k + 1], C[..., k + 2]
        with np.errstate(invalid="ignore", divide="ignore"):
            pr = np.where(tp + fp > 0, tp / (tp + fp), 0.0)
            rc = np.where(tp + fn > 0, tp / (tp + fn), 0.0)
            out.append(np.where(pr + rc > 0, 2 * pr * rc / (pr + rc), 0.0))
    return (out[0] + out[1]) / 2


def two_stage_boot(segs: pd.DataFrame, pred_cols: list[str], B: int = 2000, seed: int = 0) -> dict:
    """Resample speakers with replacement, then clips within each chosen speaker. Returns {col: array[B]} of pooled
    macro F1. Use the arrays for CIs and paired differences (same resamples for every column)."""
    rng = np.random.default_rng(seed)
    uclips, cidx = np.unique(segs.clip_id.values, return_inverse=True)
    spk_of = pd.Series(segs.speaker_id.values, index=segs.clip_id.values).groupby(level=0).first().reindex(uclips).values
    spks = sorted(set(spk_of))
    ids = {s: np.where(spk_of == s)[0] for s in spks}
    CC = {c: _clip_counts(segs.label.values, segs[c].values, cidx, len(uclips)) for c in pred_cols}
    W = np.zeros((B, len(uclips)))
    for b in range(B):
        for s in rng.choice(spks, len(spks), replace=True):
            np.add.at(W[b], rng.choice(ids[s], len(ids[s]), replace=True), 1)
    return {c: f1_from_counts(W @ CC[c]) for c in pred_cols}


def ci95(v) -> list[float]:
    return [round(float(np.percentile(v, 2.5)), 4), round(float(np.percentile(v, 97.5)), 4)]
