"""Load audio as mono float32 at 16 kHz."""
from __future__ import annotations

from math import gcd
from pathlib import Path

import numpy as np
import soundfile as sf
from scipy.signal import resample_poly

from .config import SAMPLE_RATE


def load_wav(path: str | Path, sr: int = SAMPLE_RATE) -> tuple[np.ndarray, int]:
    """Returns (wave, native_rate). The wave is mono float32 in [-1, 1] resampled to `sr`.
    The native rate is reported so the findings can say when high-frequency content above 8 kHz was discarded."""
    x, native = sf.read(str(path), dtype="float32", always_2d=True)
    x = x.mean(axis=1)
    if native != sr:
        g = gcd(native, sr)
        x = resample_poly(x, sr // g, native // g).astype(np.float32)
    return x, native


def chunks(x: np.ndarray, chunk_samples: int):
    """Yields consecutive chunks, as a browser AudioWorklet would deliver them. The last one may be short."""
    for i in range(0, len(x), chunk_samples):
        yield x[i : i + chunk_samples]
