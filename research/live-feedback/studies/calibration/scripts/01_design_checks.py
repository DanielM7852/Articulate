"""Design checks for the calibration ideas. EXPLORATORY: 7 typical adult speakers whose results were already known.

All rules below were written down before the first run. Nothing is tuned; no model is trained.

Unit: a token = one labeled /s/ or /sh/; its value = median 1-8 kHz centroid over its hiss frames, in log2(Hz) (octaves).
"gap" = a speaker's own median(s) - median(sh). Population values always come from the OTHER six speakers.

A. New microphone. Apply fixed curves to the power spectra. How far do (1) the absolute s position and (2) the s-sh
   contrast move, with no correction and after equalizing from /f th/ recorded on both microphones?
   Curves (from NEXT_EXPERIMENT.md Part A): -6 / -12 dB shelf above 4 kHz, +6 dB/octave tilt, 6 kHz band limit.
   A noise floor 50 dB below the speaker's mean /s/ density is added after the curve, and correction gain is capped at 12 dB.
   /f th/ references for old and new microphone come from DIFFERENT clips, n = 5, 10, 20 tokens each.
B. Progress noise. Nobody was learning. How big a change in s position or contrast appears between early and late clips
   by chance and drift, with n = 5, 10, 20 tokens of each sound? 95th percentile of |change|, in gaps.
C. Voice size. S/SH line from the other speakers: none / same voice group (man, woman) / vowel formant scale.
D. Verdict zones with no calibration. "Clearly s" = above every other speaker's 90th percentile of sh; "clearly sh" =
   below every other speaker's 10th percentile of s; otherwise no verdict.
E. Wrong vowels. How far does the formant-based line move if the vowels are squeezed 50% or F2 is 15% low?
F. Hide or invent. SYNTHETIC learners made from typical tokens. Flag rules:
     band     = median s or median sh outside mean +/- 2 SD of the other speakers' medians
     contrast = gap below the smallest gap of the other speakers
     self-cal = learner's own two medians become the 0 and 1 marks; can only flag a missing gap (|gap| < 0.05 octave)
   Learners: typical; same sound for both (sh for s); swapped; half contrast (s moved halfway to sh);
             both sounds one half-gap low; both one gap low; s-only spectral mic change (typical speech, -12 dB shelf).

Run: OMP_NUM_THREADS=1 PYTHONDONTWRITEBYTECODE=1 nice .venv/bin/python studies/calibration/scripts/01_design_checks.py CACHE_DIR
"""
import json, sys
from pathlib import Path
import numpy as np, pandas as pd

ROOT = Path(__file__).resolve().parents[3]
sys.path.insert(0, str(ROOT))
from fricatives.audio import load_wav  # noqa: E402

OUT = Path(__file__).resolve().parents[1] / "results"
CACHE = Path(sys.argv[1]) / "spectra.npz"
SPK = ["awb", "bdl", "clb", "jmk", "ksp", "rms", "slt"]
WOMEN = {"clb", "slt"}
SR, WIN, HOP, NFFT = 16000, 400, 160, 512
FREQ = np.fft.rfftfreq(NFFT, 1 / SR)
BAND = (FREQ >= 1000) & (FREQ <= 8000)
FB = FREQ[BAND]
rng = np.random.default_rng(0)
pd.set_option("display.width", 200, "display.max_columns", 30)


def build():
    man = pd.read_csv(ROOT / "data" / "arctic_manifest.csv")
    clips = set(pd.read_parquet(ROOT / "data/cache/acoustic.parquet", columns=["clip_id"]).clip_id.unique())
    man = man[man.clip_id.isin(clips)]
    specs, meta, uid = [], [], 0
    for cid, iv in man.sort_values("start_s").groupby("clip_id", sort=True):
        iv = iv[iv.prompt.isin(["f", "th"]) | iv.label.isin(["s", "sh"])]
        if iv.empty:
            continue
        x, _ = load_wav(iv.wav_path.iloc[0])
        ends = np.arange(WIN, len(x) + 1, HOP)
        tc = (ends - WIN / 2) / SR
        for r in iv.itertuples():
            uid += 1
            e = ends[(tc >= r.start_s) & (tc <= r.end_s)]
            if not len(e):
                continue
            fr = x[e[:, None] - WIN + np.arange(WIN)].astype(float)
            P = np.abs(np.fft.rfft(fr * np.hanning(WIN), n=NFFT, axis=1)) ** 2
            kind = r.label if r.label in ("s", "sh") else "fth"
            if kind != "fth":
                lev = 10 * np.log10(np.mean(fr ** 2, 1) + 1e-12)
                ff = P[:, BAND].sum(1) / (P[:, FREQ >= 50].sum(1) + 1e-12)
                P = P[(lev >= -40) & (ff >= 0.375)]
            if len(P):
                specs.append(P[:, BAND].astype(np.float32))
                meta += [(r.speaker_id, cid, kind, uid)] * len(P)
    np.savez(CACHE, S=np.concatenate(specs), m=np.array(meta, dtype=object))


if not CACHE.exists():
    build()
z = np.load(CACHE, allow_pickle=True)
S = z["S"].astype(np.float64)
M = pd.DataFrame(z["m"], columns=["spk", "clip", "kind", "uid"])
M["uid"] = M.uid.astype(int)
print("frames", S.shape, "tokens", M.uid.nunique())


def tokens(P, m):
    """median log2 centroid per token"""
    c = np.log2((P * FB).sum(1) / P.sum(1))
    t = m[["spk", "clip", "kind", "uid"]].assign(v=c)
    return t.groupby(["spk", "clip", "kind", "uid"], sort=False).v.median().reset_index()


T = tokens(S[M.kind != "fth"], M[M.kind != "fth"])
med = T.groupby(["spk", "kind"]).v.median().unstack()
gap = med.s - med.sh
base = pd.DataFrame({"s_hz": 2 ** med.s, "sh_hz": 2 ** med.sh, "gap_octaves": gap})
print(base.round(3)); res = {"baseline": base.round(4).to_dict("index")}

# ---------------------------------------------------------------- A
shelf = lambda d: -d / (1 + np.exp(-(FB - 4000) / 200))
CURVES = {"shelf -6 dB": shelf(6), "shelf -12 dB": shelf(12), "tilt +6 dB/oct": 6 * np.log2(FB / 1000),
          "6 kHz band limit": -60 / (1 + np.exp(-(FB - 6000) / 60))}
sm = lambda v: np.convolve(np.pad(v, 8, mode="edge"), np.ones(17) / 17, "valid")
rows = []
for k in SPK:
    i = np.where((M.spk == k) & (M.kind != "fth"))[0]
    j = np.where((M.spk == k) & (M.kind == "fth"))[0]
    floor = S[i][M.kind.values[i] == "s"].mean() * 1e-5
    fu = M.uid.values[j]; uniq = np.unique(fu)
    for name, H in CURVES.items():
        h = 10 ** (H / 10)
        Pn = S[i] * h + floor
        def summ(P):
            t = tokens(P, M.iloc[i]); g = t.groupby("kind").v.median()
            return g["s"], g["s"] - g["sh"]
        a, d = summ(Pn)
        rows.append((k, name, "none", 0, (a - med.s[k]) / gap[k], d / gap[k]))
        for n in (5, 10, 20):
            for rep in range(20):
                pick = rng.choice(uniq, 2 * n, replace=False)
                o = 10 * np.log10(S[j][np.isin(fu, pick[:n])].mean(0) + floor)
                w = 10 * np.log10((S[j][np.isin(fu, pick[n:])] * h + floor).mean(0))
                G = np.clip(sm(w - o), -12, 12); G -= G.mean()
                a, d = summ(Pn * 10 ** (-G / 10))
                rows.append((k, name, "f/th equalizer", n, (a - med.s[k]) / gap[k], d / gap[k]))
A = pd.DataFrame(rows, columns=["spk", "curve", "correction", "n_fth", "s_shift_gaps", "contrast_ratio"])
A.to_csv(OUT / "A_new_microphone.csv", index=False)
ga = A.groupby(["curve", "correction", "n_fth"])
Asum = pd.DataFrame({"s_shift_median": ga.s_shift_gaps.median(), "abs_s_shift_p90": ga.s_shift_gaps.apply(lambda v: v.abs().quantile(.9)),
                     "contrast_ratio_median": ga.contrast_ratio.median(), "contrast_ratio_min": ga.contrast_ratio.min(), "contrast_ratio_max": ga.contrast_ratio.max()})
print(Asum.round(2)); Asum.round(3).to_csv(OUT / "A_summary.csv")

# ---------------------------------------------------------------- B
rows = []
for k in SPK:
    t = T[T.spk == k].copy()
    order = {c: q for q, c in enumerate(sorted(t["clip"].unique()))}
    t["o"] = t["clip"].map(order); half = len(order) / 2
    P = {(kd, e): t[(t.kind == kd) & ((t.o < half) == e)].v.values for kd in ("s", "sh") for e in (True, False)}
    for n in (5, 10, 20):
        ds, dc = [], []
        for _ in range(1000):
            m = {q: np.median(rng.choice(v, n, replace=False)) for q, v in P.items()}
            ds.append(m["s", False] - m["s", True])
            dc.append((m["s", False] - m["sh", False]) - (m["s", True] - m["sh", True]))
        rows.append((k, n, np.quantile(np.abs(ds), .95) / gap[k], np.quantile(np.abs(dc), .95) / gap[k]))
B = pd.DataFrame(rows, columns=["spk", "n", "s_position_p95_gaps", "contrast_p95_gaps"])
B.to_csv(OUT / "B_progress_noise.csv", index=False)
print(B.pivot(index="spk", columns="n").round(2)); print(B.groupby("n")[["s_position_p95_gaps", "contrast_p95_gaps"]].median().round(2))

# ---------------------------------------------------------------- C, D, E
fr = pd.read_csv(ROOT / "studies/speaker_normalization/results/formants_raw.csv").dropna(subset=["F1", "F2", "F3"])
W = np.array([.5, 1.5, 2.5]); W = W / (W ** 2).sum()
def dF(f):  # median formant spacing
    return float(np.median(f[["F1", "F2", "F3"]].values @ W))
def f1mac(y, p):
    r = []
    for c in ("s", "sh"):
        tp = ((y == c) & (p == c)).sum(); r.append(2 * tp / max((y == c).sum() + (p == c).sum(), 1))
    return float(np.mean(r))
size = {k: np.log2(dF(fr[fr.speaker == k])) for k in SPK}
rowsC, rowsD, rowsE = [], [], []
mid = (med.s + med.sh) / 2
for k in SPK:
    oth = [q for q in SPK if q != k]; same = [q for q in oth if (q in WOMEN) == (k in WOMEN)]
    t = T[T.spk == k]; ms = np.mean([size[q] for q in oth])
    thr = {"none": mid[oth].mean(), "voice group": mid[same].mean(),
           "vowel formants": np.mean([mid[q] - size[q] for q in oth]) + size[k]}
    for name, th in thr.items():
        rowsC.append((k, name, f1mac(t.kind.values, np.where(t.v.values < th, "sh", "s")), (th - mid[k]) / gap[k]))
    for name, off in {"none": {q: 0 for q in SPK}, "voice group": None, "vowel formants": size}.items():
        pool = same if off is None else oth; off = off or {q: 0 for q in SPK}
        q_ = lambda q, kd, p: T[(T.spk == q) & (T.kind == kd)].v.quantile(p) - off[q]
        hi = max(q_(q, "sh", .9) for q in pool); lo = min(q_(q, "s", .1) for q in pool)
        v = t.v.values - off[k]; hi, lo = max(hi, lo), min(hi, lo)
        ver = np.where(v > hi, "s", np.where(v < lo, "sh", "?")); said = ver != "?"
        rowsD.append((k, name, said.mean(), (ver[said] != t.kind.values[said]).mean() if said.any() else np.nan))
    f = fr[fr.speaker == k]; c = np.exp(np.log(f[["F1", "F2", "F3"]]).mean())
    sq = f.copy(); sq[["F1", "F2", "F3"]] = np.sqrt(f[["F1", "F2", "F3"]] * c); lo2 = f.copy(); lo2["F2"] *= .85
    for name, g_ in (("squeezed 50%", sq), ("F2 15% low", lo2)):
        rowsE.append((k, name, (np.log2(dF(g_)) - size[k]) / gap[k]))
C = pd.DataFrame(rowsC, columns=["spk", "size_from", "f1", "line_error_gaps"]); C.to_csv(OUT / "C_voice_size.csv", index=False)
D = pd.DataFrame(rowsD, columns=["spk", "size_from", "share_with_verdict", "share_of_verdicts_wrong"]); D.to_csv(OUT / "D_verdict_zones.csv", index=False)
E = pd.DataFrame(rowsE, columns=["spk", "vowel_error", "line_shift_gaps"]); E.to_csv(OUT / "E_wrong_vowels.csv", index=False)
print(C.pivot(index="spk", columns="size_from").round(2)); print(C.groupby("size_from").f1.mean().round(3))
print(D.pivot(index="spk", columns="size_from").round(2)); print(E.pivot(index="spk", columns="vowel_error").round(2))

# ---------------------------------------------------------------- F
mic = A[(A.curve == "shelf -12 dB") & (A.correction == "none")].set_index("spk")
rowsF = []
for k in SPK:
    oth = [q for q in SPK if q != k]; same = [q for q in oth if (q in WOMEN) == (k in WOMEN)]
    s, h, g_ = med.s[k], med.sh[k], gap[k]
    sm_ = s + mic.s_shift_gaps[k] * g_
    L = {"typical": (s, h), "same sound": (h, h), "swapped": (h, s), "half contrast": (s - g_ / 2, h),
         "both half-gap low": (s - g_ / 2, h - g_ / 2), "both one gap low": (s - g_, h - g_),
         "typical, dull mic": (sm_, sm_ - mic.contrast_ratio[k] * g_)}
    for name, (a, b) in L.items():
        def band(off):
            r = False
            for val, col in ((a, "s"), (b, "sh")):
                x = np.array([med[col][q] - off[q] for q in oth]); r |= abs(val - off[k] - x.mean()) > 2 * x.std(ddof=1)
            return bool(r)
        b0, b1 = band({q: 0 for q in SPK}), band(size); ct = (a - b) < gap[oth].min()
        rowsF.append((k, name, b0, b1, ct, ct or b1, abs(a - b) < .05))
F = pd.DataFrame(rowsF, columns=["spk", "learner", "band, no sizing", "band, vowel-sized", "contrast", "contrast + sized band", "self-cal"])
F.to_csv(OUT / "F_hide_or_invent.csv", index=False)
Fs = F.groupby("learner", sort=False).sum(numeric_only=True); print("flags out of 7"); print(Fs)
res |= {"A": Asum.round(3).reset_index().to_dict("records"), "B_median": B.groupby("n").median(numeric_only=True).round(3).to_dict("index"),
        "C_mean_f1": C.groupby("size_from").f1.mean().round(3).to_dict(), "D_mean": D.groupby("size_from").mean(numeric_only=True).round(3).to_dict("index"),
        "E_max_abs": E.groupby("vowel_error").line_shift_gaps.apply(lambda v: v.abs().max()).round(3).to_dict(), "F_flags_of_7": Fs.to_dict("index")}
(OUT / "summary.json").write_text(json.dumps(res, indent=1, default=float))
