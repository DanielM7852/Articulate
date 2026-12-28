"""Synthetic signals for software tests only. None of these are used as evaluation data."""
from __future__ import annotations

import numpy as np
from scipy.signal import butter, sosfilt

SR = 16000


def band_noise(lo: float, hi: float, dur_s: float, level: float = 0.05, seed: int = 0) -> np.ndarray:
    rng = np.random.default_rng(seed)
    x = rng.standard_normal(int(SR * dur_s))
    sos = butter(6, [lo, min(hi, SR / 2 - 1)], btype="band", fs=SR, output="sos")
    y = sosfilt(sos, x)
    return (level * y / (np.sqrt(np.mean(y**2)) + 1e-12)).astype(np.float32)


def vowel_like(dur_s: float, f0: float = 120.0, level: float = 0.1) -> np.ndarray:
    """Harmonics of f0 with energy concentrated below 1 kHz (like a vowel's first formant region)."""
    t = np.arange(int(SR * dur_s)) / SR
    x = sum(np.sin(2 * np.pi * k * f0 * t) / k**1.5 for k in range(1, 30) if k * f0 < 1200)
    return (level * x / np.sqrt(np.mean(x**2))).astype(np.float32)


def silence(dur_s: float) -> np.ndarray:
    return np.zeros(int(SR * dur_s), np.float32)
