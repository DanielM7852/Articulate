"""Direct acoustic measurements of the hiss, computed causally (trailing window only).

Why these measurements: /s/ and /ʃ/ are both made by air hitting the teeth, but for /s/ the tongue makes a short
channel close to the teeth and the cavity in front of it is small; for /ʃ/ the tongue is further back, often with
lip rounding, so the cavity is longer. A longer cavity resonates lower. The hiss energy of /ʃ/ is therefore centred
lower (about 2.5-4.5 kHz) than that of /s/ (about 4.5-8+ kHz). Most of the useful S-vs-SH information is in *where in
frequency the hiss energy sits*, which the spectral centroid summarises in one number.

Per frame (a 25 ms trailing window, every 10 ms):
  level_db   overall loudness, dB relative to full scale (dBFS). Gates out silence.
  fric_frac  share of energy in the hiss band (1-8 kHz) vs the whole spectrum. Vowels and nasals put most energy
             below 1 kHz, so a low value means "not a hiss" -> unknown.
  centroid   centre of mass of the power spectrum inside 1-8 kHz, in Hz: sum(f * P(f)) / sum(P(f)).
  spread     standard deviation of frequency around the centroid inside 1-8 kHz, in Hz (how peaked vs flat).
  hf_frac    share of hiss-band energy above 4 kHz: P(4-8 kHz) / P(1-8 kHz).
  band_*     log share of hiss-band energy in each 1 kHz band (used only by the richer specialist ablation).

The band tops out at 8 kHz because everything runs at 16 kHz (the generalist's rate, and ARCTIC's). /s/ often
has energy above 8 kHz, especially for women and children; recordings at 44.1/48 kHz contain it, but we discard it
here so every system sees the same audio. That is a known handicap of this setup, flagged in the findings.

Causality: the frame stamped t uses only audio in (t - 25 ms, t]. Nothing looks ahead, and no feature uses the
duration of a completed sound. The streaming class and the batch function produce identical numbers (tested).
"""
from __future__ import annotations

from dataclasses import dataclass, field

import numpy as np

from .config import SAMPLE_RATE

WIN_MS, HOP_MS, NFFT = 25.0, 10.0, 512
BAND = (1000.0, 8000.0)
HF_EDGE = 4000.0
SUB_BANDS = [(1000.0 * k, 1000.0 * (k + 1)) for k in range(1, 8)]
FEATURES = ("level_db", "fric_frac", "centroid", "spread", "hf_frac")
BAND_FEATURES = tuple(f"band_{int(lo // 1000)}k" for lo, _ in SUB_BANDS)
EPS = 1e-12


@dataclass(frozen=True)
class Gate:
    """A frame is 'known' (worth classifying as S or SH) only if it is loud enough and hiss-dominated.
    Defaults are refit on the training speakers by the inspect step; see results/inspect.json."""
    level_min_db: float = -55.0
    fric_frac_min: float = 0.5

    def known(self, level_db: np.ndarray, fric_frac: np.ndarray) -> np.ndarray:
        return (level_db >= self.level_min_db) & (fric_frac >= self.fric_frac_min)


@dataclass(frozen=True)
class Anchors:
    """Typical centroids of S and SH. Maps a centroid onto a 0 (S-like) .. 1 (SH-like) position.
    This is a calibration, not a model of pronunciation quality: 0.5 means 'centroid halfway between this
    population's typical S and SH', not 'a sound halfway between S and SH'."""
    c_s: float = 6000.0
    c_sh: float = 3800.0

    def position(self, centroid: np.ndarray) -> np.ndarray:
        return np.clip((self.c_s - centroid) / (self.c_s - self.c_sh), 0.0, 1.0)


def _spectral(frames: np.ndarray, sr: int) -> dict[str, np.ndarray]:
    """frames: [n, win] -> per-frame features. Vectorised; used by both the batch and streaming paths."""
    win = frames.shape[1]
    w = np.hanning(win).astype(np.float64)
    spec = np.abs(np.fft.rfft(frames.astype(np.float64) * w, n=NFFT, axis=1)) ** 2
    f = np.fft.rfftfreq(NFFT, 1.0 / sr)
    whole = f >= 50.0
    band = (f >= BAND[0]) & (f <= BAND[1])
    hf = (f >= HF_EDGE) & (f <= BAND[1])
    p_band = spec[:, band]
    e_band = p_band.sum(axis=1) + EPS
    fb = f[band]
    centroid = (p_band * fb).sum(axis=1) / e_band
    spread = np.sqrt((p_band * (fb[None, :] - centroid[:, None]) ** 2).sum(axis=1) / e_band)
    out = {
        "level_db": 10.0 * np.log10(np.mean(frames.astype(np.float64) ** 2, axis=1) + EPS),
        "fric_frac": e_band / (spec[:, whole].sum(axis=1) + EPS),
        "centroid": centroid,
        "spread": spread,
        "hf_frac": spec[:, hf].sum(axis=1) / e_band,
    }
    for name, (lo, hi) in zip(BAND_FEATURES, SUB_BANDS):
        m = (f >= lo) & (f < hi) if hi < BAND[1] else (f >= lo) & (f <= hi)
        out[name] = np.log10(spec[:, m].sum(axis=1) / e_band + 1e-6)
    return out


def frame_ends(n_samples: int, sr: int = SAMPLE_RATE) -> np.ndarray:
    """Sample index (exclusive end) of each frame's window: win, win+hop, win+2hop, ... <= n_samples."""
    win, hop = round(sr * WIN_MS / 1000), round(sr * HOP_MS / 1000)
    if n_samples < win:
        return np.zeros(0, dtype=int)
    return np.arange(win, n_samples + 1, hop)


def extract(x: np.ndarray, sr: int = SAMPLE_RATE) -> dict[str, np.ndarray]:
    """Batch extraction over a whole clip. Returns arrays keyed by feature name plus 't' (window end, seconds)."""
    win = round(sr * WIN_MS / 1000)
    ends = frame_ends(len(x), sr)
    if len(ends) == 0:
        return {"t": np.zeros(0), **{k: np.zeros(0) for k in FEATURES + BAND_FEATURES}}
    idx = ends[:, None] - win + np.arange(win)[None, :]
    out = _spectral(x[idx], sr)
    out["t"] = ends / sr
    return out


@dataclass
class AcousticStream:
    """Feed audio chunks of any size; get back the frames whose trailing window has just completed."""
    sr: int = SAMPLE_RATE
    _buf: np.ndarray = field(default_factory=lambda: np.zeros(0, np.float32))
    _total: int = 0  # samples received so far = stream clock

    def __post_init__(self):
        self.win = round(self.sr * WIN_MS / 1000)
        self.hop = round(self.sr * HOP_MS / 1000)
        self._next_end = self.win

    def push(self, chunk: np.ndarray) -> dict[str, np.ndarray]:
        self._buf = np.concatenate([self._buf, chunk.astype(np.float32)])
        self._total += len(chunk)
        ends = []
        while self._next_end <= self._total:
            ends.append(self._next_end)
            self._next_end += self.hop
        if not ends:
            return {"t": np.zeros(0), **{k: np.zeros(0) for k in FEATURES + BAND_FEATURES}}
        buf_start = self._total - len(self._buf)  # stream index of self._buf[0]
        idx = np.array(ends)[:, None] - self.win - buf_start + np.arange(self.win)[None, :]
        out = _spectral(self._buf[idx], self.sr)
        out["t"] = np.array(ends) / self.sr
        # keep only what the next window can still need
        keep_from = self._next_end - self.win - buf_start
        self._buf = self._buf[max(0, keep_from):]
        return out


def ema(values: np.ndarray, valid: np.ndarray, alpha: float) -> np.ndarray:
    """Causal exponential smoothing that restarts after every invalid (unknown) frame.
    y[t] = alpha * x[t] + (1 - alpha) * y[t-1]. alpha = 1 means no smoothing. Its average delay for a step change is
    about (1 - alpha) / alpha frames, which the latency budget adds on top of the window delay."""
    out = np.full(len(values), np.nan)
    prev = np.nan
    for i, (v, ok) in enumerate(zip(values, valid)):
        if not ok or not np.isfinite(v):
            prev = np.nan
            continue
        prev = v if not np.isfinite(prev) else alpha * v + (1 - alpha) * prev
        out[i] = prev
    return out
