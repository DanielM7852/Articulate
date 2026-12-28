"""Follow-up checks, ADDED AFTER SEEING the results of 01. EXPLORATORY. Same tokens, units and spectra cache as 01.

G. Control for 01-A: the microphone did NOT change, but the f/th correction is applied anyway. Any movement is damage.
H. How many prompted pairs (n s-tokens + n sh-tokens) before the measured contrast can be trusted, for typical speakers?
   order_right  = share of draws with median(s) > median(sh)
   false_small  = share of draws where the contrast falls below the smallest gap of the other six speakers
   half_caught  = the same rule applied to a synthetic half contrast (every s token moved down by half the speaker's gap)
   Draws ignore word context, so lab-matched word pairs could do better and noisy rooms worse.

Run after 01 (it reuses CACHE_DIR/spectra.npz): nice .venv/bin/python studies/calibration/scripts/02_followup.py CACHE_DIR
"""
import sys
from pathlib import Path
import numpy as np, pandas as pd

OUT = Path(__file__).resolve().parents[1] / "results"
z = np.load(Path(sys.argv[1]) / "spectra.npz", allow_pickle=True)
S = z["S"].astype(float); M = pd.DataFrame(z["m"], columns=["spk", "clip", "kind", "uid"]); M["uid"] = M.uid.astype(int)
F = np.fft.rfftfreq(512, 1 / 16000); FB = F[(F >= 1000) & (F <= 8000)]
rng = np.random.default_rng(1); pd.set_option("display.width", 200)
sm = lambda v: np.convolve(np.pad(v, 8, mode="edge"), np.ones(17) / 17, "valid")

def tok(P, m):
    c = np.log2((P * FB).sum(1) / P.sum(1))
    return m.assign(v=c).groupby(["spk", "kind", "uid"], sort=False).v.median().reset_index()

fr = M.kind != "fth"; T = tok(S[fr], M[fr]); med = T.groupby(["spk", "kind"]).v.median().unstack(); gap = med.s - med.sh
rows = []
for k in med.index:
    i = np.where((M.spk == k) & fr)[0]; j = np.where((M.spk == k) & ~fr)[0]
    floor = S[i][M.kind.values[i] == "s"].mean() * 1e-5; u = M.uid.values[j]
    for n in (5, 10, 20):
        for _ in range(20):
            p = rng.choice(np.unique(u), 2 * n, replace=False)
            G = np.clip(sm(10 * np.log10(S[j][np.isin(u, p[n:])].mean(0) + floor) - 10 * np.log10(S[j][np.isin(u, p[:n])].mean(0) + floor)), -12, 12)
            g = tok((S[i] + floor) * 10 ** (-(G - G.mean()) / 10), M.iloc[i]).groupby("kind").v.median()
            rows.append((k, n, (g["s"] - med.s[k]) / gap[k], (g["s"] - g["sh"]) / gap[k]))
G = pd.DataFrame(rows, columns=["spk", "n_fth", "s_shift_gaps", "contrast_ratio"]); G.to_csv(OUT / "G_no_change_control.csv", index=False)
g = G.groupby("n_fth"); print(pd.DataFrame({"abs_s_shift_p90": g.s_shift_gaps.apply(lambda v: v.abs().quantile(.9)),
    "ratio_p10": g.contrast_ratio.quantile(.1), "ratio_p90": g.contrast_ratio.quantile(.9)}).round(2))
A = pd.read_csv(OUT / "A_new_microphone.csv"); a = A.groupby(["curve", "correction", "n_fth"]).contrast_ratio
print("01-A contrast ratio"); print(pd.DataFrame({"p10": a.quantile(.1), "p50": a.median(), "p90": a.quantile(.9), "share_sign_kept": a.apply(lambda v: (v > 0).mean())}).round(2))
print(A[A.correction == "none"].pivot(index="spk", columns="curve", values="contrast_ratio").round(2))
print(A[A.correction == "none"].pivot(index="spk", columns="curve", values="s_shift_gaps").round(2))
rows = []
for k in med.index:
    s, h = (T[(T.spk == k) & (T.kind == q)].v.values for q in ("s", "sh")); small = gap.drop(k).min()
    for n in (1, 3, 5, 10, 20):
        d = np.array([np.median(rng.choice(s, n, replace=False)) - np.median(rng.choice(h, n, replace=False)) for _ in range(2000)])
        rows.append((k, n, (d > 0).mean(), (d < small).mean(), (d - gap[k] / 2 < small).mean()))
H = pd.DataFrame(rows, columns=["spk", "n_pairs", "order_right", "false_small", "half_caught"]); H.to_csv(OUT / "H_pairs_needed.csv", index=False)
print(H.pivot(index="spk", columns="n_pairs").round(2).to_string()); print(H.groupby("n_pairs")[["order_right", "false_small", "half_caught"]].agg(["mean", "min", "max"]).round(3).to_string())

# I. Derived from saved results, no new modeling: whose TYPICAL contrast would the "smallest of the others" rule flag after
#    each uncorrected microphone curve, and how wide is the typical /s/ band (2 SD of the other six) in the speaker's own gaps?
r = A[A.correction == "none"].pivot(index="spk", columns="curve", values="contrast_ratio").mul(gap, axis=0)
I = pd.DataFrame({c: {k: r.loc[k, c] < gap.drop(k).min() for k in gap.index} for c in r})
I["s_band_half_width_gaps"] = [2 * med.s.drop(k).std(ddof=1) / gap[k] for k in gap.index]
I.round(3).to_csv(OUT / "I_mic_false_flags_and_band_width.csv"); print(I.round(2).to_string())
