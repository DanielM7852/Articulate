"""Shared helpers for the phonetic-bucket study.

Run every script from research/live-feedback with the project venv, for example
    .venv/bin/python studies/phonetic_buckets/scripts/01_inventory.py

Rules this code follows (set before the study):
  * writes only inside studies/phonetic_buckets/
  * never runs the generalist (it reads data/cache/generalist_*.parquet) and never uses the GPU
  * trains no models; the only fitted quantities are a 1-D threshold or class means, always fitted on speakers other
    than the one being scored (leave-one-speaker-out)
  * uses the pipeline's causal framing: a 25 ms trailing window every 10 ms
"""
from __future__ import annotations

import sys
from pathlib import Path

import numpy as np
import pandas as pd
import soundfile as sf
from scipy.linalg import solve_toeplitz
from scipy.signal import resample_poly

ROOT = Path(__file__).resolve().parents[3]          # research/live-feedback
sys.path.insert(0, str(ROOT))
OUT = Path(__file__).resolve().parents[1]           # studies/phonetic_buckets
RES = OUT / "results"
FIG = OUT / "figures"
RES.mkdir(exist_ok=True)
FIG.mkdir(exist_ok=True)

from fricatives.arctic import read_lab  # noqa: E402

SR = 16000
WIN = 400   # 25 ms
HOP = 160   # 10 ms
NFFT = 512
FREQ = np.fft.rfftfreq(NFFT, 1 / SR)
SPEAKERS = ["awb", "bdl", "clb", "jmk", "ksp", "rms", "slt"]
FEMALE = {"clb", "slt"}
TOL = 0.04  # same matching tolerance as fricatives/evaluate.py (ROUTE_TOL_S)

# ---------------------------------------------------------------- phone sets ------------------------------------
# CMU ARCTIC (radio phoneset) -> IPA, as a broad transcription.
CMU2IPA = {
    "aa": "ɑ", "ae": "æ", "ah": "ʌ", "ao": "ɔ", "aw": "aʊ", "ax": "ə", "axr": "ɚ", "ay": "aɪ", "eh": "ɛ", "er": "ɝ",
    "ey": "eɪ", "ih": "ɪ", "iy": "i", "ow": "oʊ", "oy": "ɔɪ", "uh": "ʊ", "uw": "u",
    "p": "p", "b": "b", "t": "t", "d": "d", "k": "k", "g": "ɡ", "ch": "tʃ", "jh": "dʒ",
    "f": "f", "v": "v", "th": "θ", "dh": "ð", "s": "s", "z": "z", "sh": "ʃ", "zh": "ʒ", "hh": "h",
    "m": "m", "n": "n", "ng": "ŋ", "l": "l", "r": "ɹ", "w": "w", "y": "j",
}
# Generalist symbols accepted as the *same phone* as each CMU label. Strict = the canonical symbol plus pure notation
# variants (aspiration marks, syllabic marks, r vs ɹ). Lenient adds variants a listener or clinician would normally
# accept in American English connected speech (flapped / glottalled t and d, reduced vowels, cot-caught merger).
STRICT = {
    "aa": {"ɑ", "a"}, "ae": {"æ"}, "ah": {"ʌ"}, "ao": {"ɔ"}, "aw": {"aʊ"}, "ax": {"ə"}, "axr": {"ɚ"},
    "ay": {"aɪ"}, "eh": {"ɛ"}, "er": {"ɝ", "ɚ"}, "ey": {"eɪ"}, "ih": {"ɪ"}, "iy": {"i"}, "ow": {"oʊ"},
    "oy": {"ɔɪ"}, "uh": {"ʊ"}, "uw": {"u", "ʉ"},
    "p": {"p", "pʰ"}, "b": {"b"}, "t": {"t"}, "d": {"d"}, "k": {"k", "kʰ"}, "g": {"ɡ"}, "ch": {"tʃ"},
    "jh": {"dʒ"}, "f": {"f"}, "v": {"v"}, "th": {"θ", "θʰ"}, "dh": {"ð"}, "s": {"s", "sʰ"}, "z": {"z"},
    "sh": {"ʃ"}, "zh": {"ʒ"}, "hh": {"h", "ɦ"}, "m": {"m", "m̩"}, "n": {"n", "n̩"}, "ng": {"ŋ"},
    "l": {"l", "l̩"}, "r": {"ɹ", "r"}, "w": {"w"}, "y": {"j"},
}
LENIENT_EXTRA = {
    "t": {"ɾ", "ʔ"}, "d": {"ɾ"}, "n": {"ɾ̃"}, "ah": {"ə"}, "ax": {"ʌ", "ɪ", "ɨ", "ʊ"}, "ih": {"ɨ", "ə"},
    "aa": {"ɔ"}, "ao": {"ɑ", "a"}, "uh": {"u", "ʉ"}, "axr": {"ɝ"},
}
LENIENT = {k: v | LENIENT_EXTRA.get(k, set()) for k, v in STRICT.items()}

# The project's six tentative buckets. Sounds the project had not placed get their phonetic home (marked "unplaced" in
# UNPLACED) so they can be discussed in the report.
BUCKET_OF_CMU = {
    **{v: "vowel" for v in ("aa", "ae", "ah", "ao", "aw", "ax", "axr", "ay", "eh", "er", "ey", "ih", "iy", "ow", "oy",
                            "uh", "uw")},
    **{c: "fricative" for c in ("s", "sh", "f", "z", "v", "th", "dh", "zh", "hh")},
    **{c: "stop" for c in ("p", "b", "t", "d", "k", "g")},
    **{c: "affricate" for c in ("ch", "jh")},
    **{c: "nasal" for c in ("m", "n", "ng")},
    **{c: "approximant" for c in ("w", "y", "r", "l")},
}
USER_EXAMPLES = {"iy", "ae", "ay", "s", "sh", "f", "z", "t", "p", "k", "b", "d", "g", "ch", "jh", "m", "n", "ng",
                 "w", "y", "r", "l"}
UNPLACED = {"hh": "/h/", "th": "/θ/", "dh": "/ð/", "v": "/v/", "zh": "/ʒ/"}
DIPHTHONGS = {"aw", "ay", "ey", "ow", "oy"}
MONOPHTHONGS = {"aa", "ae", "ah", "ao", "eh", "ih", "iy", "uh", "uw"}   # er/ax excluded: r-coloured / reduced
VOICED = {"b", "d", "g", "v", "dh", "z", "zh", "jh"}
VOICELESS = {"p", "t", "k", "f", "th", "s", "sh", "ch"}

BUCKET_OF_IPA = {}
for cmu, syms in LENIENT.items():
    for s in syms:
        BUCKET_OF_IPA.setdefault(s, BUCKET_OF_CMU[cmu])
BUCKET_OF_IPA.update({"ɾ": "stop", "ʔ": "stop", "ɾ̃": "nasal", "ə̃": "vowel", "ɨ": "vowel", "ʉ": "vowel",
                      "l̩": "approximant", "m̩": "nasal", "n̩": "nasal", "ɚ": "vowel", "ɝ": "vowel"})
BUCKETS = ["vowel", "fricative", "stop", "affricate", "nasal", "approximant"]


def wav_path(spk: str, utt: str) -> Path:
    return ROOT / "data" / "raw" / "arctic" / f"cmu_us_{spk}_arctic" / "wav" / f"{utt}.wav"


def lab_path(spk: str, utt: str) -> Path:
    return ROOT / "data" / "raw" / "arctic" / f"cmu_us_{spk}_arctic" / "lab" / f"{utt}.lab"


def split_clip(clip_id: str) -> tuple[str, str]:
    spk, utt = clip_id.split("_", 1)
    return spk, utt


def load_segments() -> pd.DataFrame:
    """Every labeled phone in the 2,997 clips the generalist decoded, with its neighbours and bucket.
    Enrolment clips (the S/SH calibration sentences) are kept: nothing here is calibrated on them."""
    clips = sorted(pd.read_parquet(ROOT / "data" / "cache" / "generalist_phones.parquet",
                                   columns=["clip_id"]).clip_id.unique())
    rows = []
    for cid in clips:
        spk, utt = split_clip(cid)
        lab = read_lab(lab_path(spk, utt))
        phs = [p for _, _, p in lab]
        for i, (a, b, ph) in enumerate(lab):
            rows.append({"clip_id": cid, "speaker": spk, "i": i, "start_s": a, "end_s": b, "cmu": ph,
                         "prev": phs[i - 1] if i > 0 else "pau", "next": phs[i + 1] if i + 1 < len(phs) else "pau"})
    df = pd.DataFrame(rows)
    df["bucket"] = df.cmu.map(BUCKET_OF_CMU).fillna("silence")
    df["dur_s"] = df.end_s - df.start_s
    return df


def read_wav(clip_id: str) -> np.ndarray:
    spk, utt = split_clip(clip_id)
    x, sr = sf.read(wav_path(spk, utt), dtype="float64")
    if sr != SR:
        raise ValueError(f"{clip_id}: expected 16 kHz, got {sr}")
    return x


# ---------------------------------------------------------------- framing (causal, as fricatives/acoustic.py) ----
def frames(x: np.ndarray) -> tuple[np.ndarray, np.ndarray]:
    """Trailing 25 ms windows every 10 ms. Returns (frames [n, 400], window-centre times in s)."""
    if len(x) < WIN:
        return np.zeros((0, WIN)), np.zeros(0)
    ends = np.arange(WIN, len(x) + 1, HOP)
    idx = ends[:, None] - WIN + np.arange(WIN)[None, :]
    return x[idx], (ends - WIN / 2) / SR


def frame_features(fr: np.ndarray) -> dict[str, np.ndarray]:
    """Cheap per-frame cues. Every one is a closed-form statistic of one 25 ms frame (no model).
      level_db     loudness, dBFS
      lf_frac      share of energy below 500 Hz (voicing / nasal murmur sits here)
      hiss_frac    share of energy in 1-8 kHz (frication noise sits here); fricatives/acoustic.py's fric_frac
      centroid     1-8 kHz spectral centroid, Hz (the S/SH cue)
      periodicity  peak normalized autocorrelation at lags 2.5-12.5 ms (80-400 Hz pitch); ~1 = strongly periodic
    """
    w = np.hanning(WIN)
    spec = np.abs(np.fft.rfft(fr * w, n=NFFT, axis=1)) ** 2
    whole = FREQ >= 50
    tot = spec[:, whole].sum(1) + 1e-12
    band = (FREQ >= 1000) & (FREQ <= 8000)
    pb = spec[:, band]
    eb = pb.sum(1) + 1e-12
    xc = fr - fr.mean(1, keepdims=True)
    F = np.fft.rfft(xc, n=1024, axis=1)
    ac = np.fft.irfft(np.abs(F) ** 2, axis=1)[:, :WIN]
    ac = ac / (ac[:, :1] + 1e-12)
    lo, hi = int(0.0025 * SR), int(0.0125 * SR)
    # unbiased correction so a long lag is not penalized for overlapping fewer samples
    lags = np.arange(lo, hi)
    per = (ac[:, lo:hi] * (WIN / (WIN - lags))[None, :]).max(1)
    return {
        "level_db": 10 * np.log10(np.mean(fr ** 2, 1) + 1e-12),
        "lf_frac": spec[:, (FREQ >= 50) & (FREQ < 500)].sum(1) / tot,
        "hiss_frac": eb / tot,
        "centroid": (pb * FREQ[band]).sum(1) / eb,
        "periodicity": np.clip(per, 0, 1.5),
    }


# ---------------------------------------------------------------- LPC formants -----------------------------------
def lpc_formants(seg: np.ndarray, female: bool, order: int = 12, nmax: int = 4) -> list[float]:
    """Formant frequencies (Hz) from LPC roots, autocorrelation method, Praat-style ceiling by sex
    (5,000 Hz for men, 5,500 Hz for women; sex is target-free information). Keeps roots with bandwidth < 500 Hz.
    A crude estimator: it can skip a weak F1 or merge F1/F2 in back vowels. Medians over many tokens are fine;
    single tokens are noisy. Not reliable for nasals (antiresonances violate the all-pole model)."""
    if female:
        y, sr = resample_poly(seg, 11, 16), 11000
    else:
        y, sr = resample_poly(seg, 5, 8), 10000
    y = np.append(y[0], y[1:] - 0.97 * y[:-1]) * np.hamming(len(y))
    r = np.correlate(y, y, "full")[len(y) - 1: len(y) + order + 1]
    if r[0] <= 0:
        return []
    try:
        a = solve_toeplitz(r[:-1], -r[1:])
    except np.linalg.LinAlgError:
        return []
    roots = np.roots(np.concatenate([[1.0], a]))
    roots = roots[np.imag(roots) > 0]
    f = np.angle(roots) * sr / (2 * np.pi)
    bw = -np.log(np.abs(roots)) * sr / np.pi
    keep = (f > 150) & (f < sr / 2 - 300) & (bw < 500)
    return sorted(f[keep])[:nmax]


# ---------------------------------------------------------------- separability statistics -------------------------
def auc(pos: np.ndarray, neg: np.ndarray) -> float:
    """P(random pos > random neg) + 0.5 P(tie). Mann-Whitney U / (n_pos n_neg). Threshold-free."""
    pos, neg = np.asarray(pos, float), np.asarray(neg, float)
    pos, neg = pos[np.isfinite(pos)], neg[np.isfinite(neg)]
    if len(pos) == 0 or len(neg) == 0:
        return np.nan
    allv = np.concatenate([pos, neg])
    ranks = pd.Series(allv).rank().values
    return float((ranks[: len(pos)].sum() - len(pos) * (len(pos) + 1) / 2) / (len(pos) * len(neg)))


def bal_acc_at(th: float, pos: np.ndarray, neg: np.ndarray) -> float:
    return 0.5 * (np.mean(pos > th) + np.mean(neg <= th))


def best_threshold(pos: np.ndarray, neg: np.ndarray) -> float:
    cand = np.unique(np.quantile(np.concatenate([pos, neg]), np.linspace(0.01, 0.99, 197)))
    scores = [bal_acc_at(t, pos, neg) for t in cand]
    return float(cand[int(np.argmax(scores))])


def contrast_stats(df: pd.DataFrame, col: str, pos_lab: str, neg_lab: str, lab_col: str = "cmu",
                   min_n: int = 8) -> dict:
    """Within- vs across-speaker separability of one 1-D cue for one contrast.
    Orientation: pos_lab is expected to have the larger value; AUC < 0.5 means the cue runs the other way.
      within_auc_*   AUC computed inside each speaker (is the information there for this person?)
      pooled_auc     AUC with all speakers' tokens pooled, no normalization (does one scale fit everyone?)
      loso_bal_acc   balanced accuracy at a threshold chosen on the 6 other speakers (does the line transfer?)
      own_bal_acc    balanced accuracy at the speaker's own best threshold (a ceiling; uses evaluation labels)
      midpoint_spread / contrast: SD across speakers of the per-speaker midpoint, divided by the median per-speaker
                     contrast (difference of medians). > ~0.5 means a single population line misplaces some people.
    """
    d = df[df[lab_col].isin([pos_lab, neg_lab]) & np.isfinite(df[col])]
    out = {"cue": col, "pos": pos_lab, "neg": neg_lab, "n_pos": int((d[lab_col] == pos_lab).sum()),
           "n_neg": int((d[lab_col] == neg_lab).sum())}
    per = {}
    for s in SPEAKERS:
        ds = d[d.speaker == s]
        p, n = ds[ds[lab_col] == pos_lab][col].values, ds[ds[lab_col] == neg_lab][col].values
        if len(p) >= min_n and len(n) >= min_n:
            per[s] = (p, n)
    if len(per) < 3:
        out["speakers_used"] = len(per)
        return out
    wa = {s: auc(p, n) for s, (p, n) in per.items()}
    loso, own = {}, {}
    for s in per:
        tp = np.concatenate([per[o][0] for o in per if o != s])
        tn = np.concatenate([per[o][1] for o in per if o != s])
        th = best_threshold(tp, tn)
        loso[s] = bal_acc_at(th, *per[s])
        own[s] = bal_acc_at(best_threshold(*per[s]), *per[s])
    mids = np.array([(np.median(p) + np.median(n)) / 2 for p, n in per.values()])
    gaps = np.array([np.median(p) - np.median(n) for p, n in per.values()])
    allp = np.concatenate([p for p, _ in per.values()])
    alln = np.concatenate([n for _, n in per.values()])
    out.update({
        "speakers_used": len(per),
        "within_auc_median": float(np.median(list(wa.values()))), "within_auc_min": float(min(wa.values())),
        "pooled_auc": auc(allp, alln),
        "loso_bal_acc_median": float(np.median(list(loso.values()))), "loso_bal_acc_min": float(min(loso.values())),
        "own_bal_acc_median": float(np.median(list(own.values()))),
        "midpoint_spread_over_contrast": float(np.std(mids, ddof=1) / max(abs(np.median(gaps)), 1e-9)),
        "per_speaker_within_auc": {k: round(v, 3) for k, v in wa.items()},
        "per_speaker_loso_bal_acc": {k: round(v, 3) for k, v in loso.items()},
    })
    return out
