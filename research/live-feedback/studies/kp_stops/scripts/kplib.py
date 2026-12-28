"""Shared code for the k / p / t study. Everything a live system would run is causal: a decision stamped T uses only
audio samples before T.

Clocks used everywhere
  decision d      the moment d * 10 ms after the clip starts. Its evidence is audio in (T - 120 ms, T].
  mel frame m     a 10 ms window ending at m * 5 ms. Decision d sees frames 2d-23 .. 2d.
  arrival         when the audio chunk containing the last needed sample has been received (10 or 50 ms chunks).

Rules this code follows: writes only inside studies/kp_stops/; never runs the generalist (reads its cached decodes);
CPU only; no generalist output is ever a training label.
"""
from __future__ import annotations

import importlib.util
import math
import os
import zlib
from collections import deque
from dataclasses import dataclass
from pathlib import Path

os.environ.setdefault("OMP_NUM_THREADS", "1")
os.environ.setdefault("VECLIB_MAXIMUM_THREADS", "1")

import numpy as np  # noqa: E402

HERE = Path(__file__).resolve().parents[1]           # studies/kp_stops
ROOT = HERE.parents[1]                               # research/live-feedback
BUCKETS = ROOT / "studies" / "phonetic_buckets"
RES, FIG, CACHE = HERE / "results", HERE / "figures", HERE / "cache"

_spec = importlib.util.spec_from_file_location("buckets_common", BUCKETS / "scripts" / "common.py")
common = importlib.util.module_from_spec(_spec)
_spec.loader.exec_module(common)
read_wav, split_clip, SPEAKERS, auc = common.read_wav, common.split_clip, common.SPEAKERS, common.auc

SR = 16000
HOP = 160            # one decision every 10 ms
MHOP, MWIN, NFFT = 80, 160, 256        # mel frames: 10 ms window every 5 ms (short, so a burst is not smeared)
LWIN = 400           # 25 ms window for level and periodicity, as in the earlier studies
NMEL, NCTX = 20, 24  # 20 mel bands x 24 frames = the last 120 ms
FLOOR_DB = -100.0
REF_S, REF_FLOOR = 2.0, -45.0          # loudness reference: loudest 25 ms in the last 2 s, never below -45 dBFS
CLASSES = ("k", "p", "t", "other")
VOWELS = {c for c, b in common.BUCKET_OF_CMU.items() if b == "vowel"}
PAUSES = {"pau", "ssil", "h#", "H#"}


# ---------------------------------------------------------------- mel spectrum ------------------------------------
def _mel_edges() -> np.ndarray:
    m = lambda f: 2595 * np.log10(1 + f / 700)
    return 700 * (10 ** (np.linspace(m(100), m(8000), NMEL + 2) / 2595) - 1)


MEL_EDGES = _mel_edges()
_F = np.fft.rfftfreq(NFFT, 1 / SR)
_FB = np.stack([np.clip(np.minimum((_F - a) / (b - a), (c - _F) / (c - b)), 0, None)
                for a, b, c in zip(MEL_EDGES[:-2], MEL_EDGES[1:-1], MEL_EDGES[2:])])
for _i in range(NMEL):                                # a narrow low band can miss every FFT bin: use the nearest bin
    if _FB[_i].sum() == 0:
        _FB[_i, np.argmin(np.abs(_F - MEL_EDGES[_i + 1]))] = 1.0
_W = np.hanning(MWIN)


def _mel_of(frames: np.ndarray) -> np.ndarray:
    spec = np.abs(np.fft.rfft(frames * _W, n=NFFT, axis=1)) ** 2 / (_W ** 2).sum()
    return 10 * np.log10(spec @ _FB.T + 10 ** (FLOOR_DB / 10))


def mel_db(x: np.ndarray) -> np.ndarray:
    """Row m = mel levels (dB) of the 10 ms window ending at sample 80 m. Rows 0 and 1 have no full window: floor."""
    n = len(x) // MHOP + 1
    out = np.full((n, NMEL), FLOOR_DB)
    ends = np.arange(2, n) * MHOP
    if len(ends):
        out[2:] = _mel_of(x[ends[:, None] - MWIN + np.arange(MWIN)])
    return out


def _level_db(fr: np.ndarray) -> np.ndarray:
    return 10 * np.log10(np.mean(fr ** 2, axis=1) + 1e-12)


def _periodicity(fr: np.ndarray) -> np.ndarray:
    """Same formula as phonetic_buckets/common.py: peak normalized autocorrelation at 80-400 Hz pitch lags."""
    xc = fr - fr.mean(1, keepdims=True)
    ac = np.fft.irfft(np.abs(np.fft.rfft(xc, n=1024, axis=1)) ** 2, axis=1)[:, :LWIN]
    ac = ac / (ac[:, :1] + 1e-12)
    lags = np.arange(int(0.0025 * SR), int(0.0125 * SR))
    return np.clip((ac[:, lags] * (LWIN / (LWIN - lags))).max(1), 0, 1.5)


def features(x: np.ndarray) -> dict[str, np.ndarray]:
    """Batch features for a clip. level / ref / periodicity are indexed by decision d; rel by mel frame m.
    rel = mel level minus the running loudness reference. That cancels microphone gain (one number for the whole
    spectrum). It does NOT cancel spectral colour, so it can't hide a misplaced sound."""
    nd = len(x) // HOP + 1
    level, per = np.full(nd, -120.0), np.zeros(nd)
    d0 = math.ceil(LWIN / HOP)
    ends = np.arange(d0, nd) * HOP
    if len(ends):
        fr = x[ends[:, None] - LWIN + np.arange(LWIN)]
        level[d0:], per[d0:] = _level_db(fr), _periodicity(fr)
    w = int(REF_S * SR / HOP)
    pad = np.concatenate([np.full(w - 1, REF_FLOOR), level])
    ref = np.maximum(np.lib.stride_tricks.sliding_window_view(pad, w).max(1), REF_FLOOR)
    M = mel_db(x)
    rel = M - ref[np.minimum(np.arange(len(M)) // 2, nd - 1)][:, None]
    return {"level": level, "ref": ref, "periodicity": per, "rel": rel.astype(np.float32)}


PAD = np.float32(FLOOR_DB - REF_FLOOR)


def patches(rel: np.ndarray, d) -> np.ndarray:
    """The classifier's input at decision(s) d: the last 24 mel frames, flattened oldest first."""
    idx = 2 * np.asarray(d)[:, None] - NCTX + 1 + np.arange(NCTX)
    P = rel[np.clip(idx, 0, None)]
    P = np.where((idx < 0)[:, :, None], PAD, P)
    return P.reshape(len(idx), -1)


class Stream:
    """Live version: push audio chunks of any size, get (d, patch, periodicity, level) for each decision now due."""

    def __init__(self):
        self.buf = np.zeros(0)
        self.start = 0                                # stream index of buf[0]
        self.rows = deque([np.full(NMEL, PAD, dtype=np.float32)] * NCTX, maxlen=NCTX)
        self.levels = deque(maxlen=int(REF_S * SR / HOP))
        self.levels.append(-120.0)
        self.ref_prev = REF_FLOOR
        self.m, self.d = 2, 1
        self.rows.append(np.full(NMEL, FLOOR_DB - REF_FLOOR, dtype=np.float32))
        self.rows.append(np.full(NMEL, FLOOR_DB - REF_FLOOR, dtype=np.float32))

    def push(self, chunk: np.ndarray) -> list[tuple]:
        self.buf = np.concatenate([self.buf, chunk])
        total, out = self.start + len(self.buf), []
        while self.d * HOP <= total:
            end = self.d * HOP - self.start
            if self.d * HOP >= LWIN:
                fr = self.buf[None, end - LWIN:end]
                lev, per = float(_level_db(fr)[0]), float(_periodicity(fr)[0])
            else:
                lev, per = -120.0, 0.0
            self.levels.append(lev)
            ref = max(max(self.levels), REF_FLOOR)
            while self.m <= 2 * self.d:
                e = self.m * MHOP - self.start
                r = ref if self.m // 2 == self.d else self.ref_prev
                self.rows.append((_mel_of(self.buf[None, e - MWIN:e])[0] - r).astype(np.float32))
                self.m += 1
            self.ref_prev = ref
            out.append((self.d, np.concatenate(self.rows), per, lev))
            self.d += 1
        cut = max(0, self.d * HOP - LWIN - HOP - self.start)
        self.buf, self.start = self.buf[cut:], self.start + cut
        return out


# ---------------------------------------------------------------- release ------------------------------------------
_BAND = (common.FREQ >= 1000) & (common.FREQ <= 8000)


def find_release(x: np.ndarray, start_s: float, end_s: float, rise_db: float = 6.0, share: float = 0.3) -> float | None:
    """ESTIMATED release time inside a labeled stop. ARCTIC does not label releases.
    Detection is the earlier study's a-priori rule: the largest 20 ms rise in 1-8 kHz level on a noise-dominated frame,
    accepted if >= 6 dB. Then the time is sharpened to 1 ms: where the next 5 ms most exceed the previous 5 ms."""
    a = max(0, int(start_s * SR) - 1200)
    seg = x[a: int((end_s + 0.03) * SR) + LWIN]
    fr, t = common.frames(seg)
    if len(t) < 3:
        return None
    t = t + a / SR
    spec = np.abs(np.fft.rfft(fr * np.hanning(LWIN), n=common.NFFT, axis=1)) ** 2
    eb = spec[:, _BAND].sum(1)
    hd = 10 * np.log10(eb + 1e-12)
    hiss = eb / (spec[:, common.FREQ >= 50].sum(1) + 1e-12)
    rise = np.full(len(t), -np.inf)
    rise[2:] = hd[2:] - hd[:-2]
    ok = (t >= start_s) & (t < end_s + 0.03) & (hiss >= share)
    if not ok.any():
        return None
    j = np.where(ok)[0][np.argmax(rise[ok])]
    if rise[j] < rise_db:
        return None
    c = np.arange(int((t[j] - 0.03) * SR), int((t[j] + 0.0125) * SR), 16)
    c = c[(c >= 80) & (c + 80 <= len(x))]
    if not len(c):
        return None
    w, f = np.hanning(80), np.fft.rfftfreq(128, 1 / SR)
    e = lambda s: 10 * np.log10((np.abs(np.fft.rfft(x[s[:, None] + np.arange(80)] * w, n=128, axis=1)) ** 2)[:, f >= 1000].sum(1) + 1e-9)
    return float(c[np.argmax(e(c) - e(c - 80))] / SR)


PRE_S = 0.06


def _anchored_frames(x, rel_s, look_s, pre_s=PRE_S):
    n = int(round((look_s + pre_s) / 0.005))
    end = int((rel_s + look_s) * SR + 1e-6)
    ends = end - MHOP * np.arange(n)[::-1]
    y = np.pad(x[max(0, end - 32000 - LWIN): end], (max(0, 32000 + LWIN - end), 0))   # last 2 s only
    lev = [np.mean(y[len(y) - 160 * i - LWIN: len(y) - 160 * i] ** 2) for i in range(200)]
    ref = max(10 * np.log10(max(lev) + 1e-12), REF_FLOOR)
    k = ends - end + len(y)
    return y[k[:, None] - MWIN + np.arange(MWIN)], ref


def anchored_patch(x: np.ndarray, rel_s: float, look_s: float) -> np.ndarray:
    """Mel patch from 60 ms before the release to look_s after it; nothing later is read."""
    fr, ref = _anchored_frames(x, rel_s, look_s)
    return (_mel_of(fr) - ref).ravel().astype(np.float32)


SHAPE_NAMES = ("centroid", "spread", "skew", "kurt", "tilt_db_oct", "mid_peak_db", "peak_hz", "level_rel",
               "late_centroid", "late_spread", "late_level_rel", "centroid_move")


def shape_features(x: np.ndarray, rel_s: float, look_s: float) -> np.ndarray:
    """Textbook burst-shape numbers [L18]. 'burst' = first 10-20 ms after the release; 'late' = the last 10 ms that
    the look-ahead allows (aspiration, then vowel onset). mid_peak_db: how far 1-3.5 kHz pokes above the rest (velar)."""
    fr, ref = _anchored_frames(x, rel_s, look_s, 0.0)
    spec = np.abs(np.fft.rfft(fr * _W, n=NFFT, axis=1)) ** 2 / (_W ** 2).sum() + 1e-12
    fr_b = spec[1: 4] if len(spec) >= 4 else spec[-1:]           # windows lying inside the first 20 ms
    b = (_F >= 500) & (_F <= 7800)
    f = _F[b]

    def mom(p):
        q = p / p.sum()
        c = (q * f).sum()
        s = np.sqrt((q * (f - c) ** 2).sum()) + 1e-9
        return c, s, (q * ((f - c) / s) ** 3).sum(), (q * ((f - c) / s) ** 4).sum() - 3

    p = fr_b.mean(0)[b]
    sm = 10 * np.log10(np.convolve(p, np.ones(5) / 5, "same"))
    c, s, sk, ku = mom(p)
    mid = (f >= 1000) & (f <= 3500)
    pl = spec[-1][b]
    cl, sl, _, _ = mom(pl)
    lev = lambda q: 10 * np.log10(q.sum()) - ref
    return np.array([c, s, sk, ku, np.polyfit(np.log2(f), sm, 1)[0], sm[mid].max() - sm[~mid].mean(),
                     f[sm.argmax()], lev(p), cl, sl, lev(pl), cl - c])


# ---------------------------------------------------------------- splits -------------------------------------------
N_TEXT = 4


@dataclass(frozen=True)
class Fold:
    test: str
    tune: str
    train: tuple[str, ...]


def speaker_folds() -> list[Fold]:
    """Same folds as fricatives/specialist.py: each speaker is tested once, the next one tunes, the other 5 train."""
    n = len(SPEAKERS)
    return [Fold(s, SPEAKERS[(i + 1) % n], tuple(o for o in SPEAKERS if o not in (s, SPEAKERS[(i + 1) % n])))
            for i, s in enumerate(SPEAKERS)]


def text_fold(clip_id: str) -> int:
    """Which quarter of the sentences a clip belongs to. All ARCTIC speakers read the same sentences, so holding out
    a speaker alone still lets a model train on the test sentences read by someone else."""
    return zlib.crc32(split_clip(clip_id)[1].encode()) % N_TEXT


def split_clips(clips, f: Fold, q: int) -> tuple[list, list, list]:
    """(train, tune, test) clip lists that share neither a speaker nor a sentence with the test (or tune) side."""
    pick = lambda spk, inside: [c for c in clips if split_clip(c)[0] in spk and (text_fold(c) == q) == inside]
    return pick(set(f.train), False), pick({f.tune}, True), pick({f.test}, True)


# ---------------------------------------------------------------- live marks ---------------------------------------
def events(p: np.ndarray, theta: float, release_hops: int = 3) -> list[tuple]:
    """Turn a stream of probabilities [n, 4] into marks: (d_on, class, d_off, flip).
    A mark is committed at the first hop where some stop reaches theta, and keeps that first class. It ends after 3
    quiet hops. flip = a different stop that later reached theta inside the same mark, or -1."""
    s = p[:, :3]
    top, cls = s.max(1), s.argmax(1)
    out, cur, quiet = [], None, 0
    for d in range(len(p)):
        if top[d] >= theta:
            quiet = 0
            if cur is None:
                cur = [d, int(cls[d]), d, -1]
            elif cls[d] != cur[1] and cur[3] < 0:
                cur[3] = int(cls[d])
            cur[2] = d
        elif cur is not None:
            quiet += 1
            if quiet >= release_hops:
                out.append(tuple(cur))
                cur = None
    if cur is not None:
        out.append(tuple(cur))
    return out


def arrival(t, chunk_s: float):
    """When the chunk containing the audio up to time t has been received."""
    r = np.round(np.ceil(np.asarray(t) / chunk_s - 1e-6) * chunk_s, 6)
    return float(r) if np.ndim(t) == 0 else r


def bal_acc(y, yhat, labels) -> float:
    y, yhat = np.asarray(y), np.asarray(yhat)
    r = [np.mean(yhat[y == c] == c) for c in labels if (y == c).any()]
    return float(np.mean(r)) if len(r) == len(labels) else float("nan")
