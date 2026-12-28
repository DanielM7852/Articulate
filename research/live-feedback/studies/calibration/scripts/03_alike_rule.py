"""When may the tool say "these came out alike", "swapped" or "clear difference"? EXPLORATORY.

7 typical adults whose data have been looked at many times. Everything in this docstring was fixed before the first run.

A "try" = one labeled token's median hiss centroid in log2(Hz), as in 01. n pairs = n S-prompt tries + n SH-prompt tries.

RULES (each returns apart / swapped / alike / unsure; the sign of the difference gives apart vs swapped)
  rank     Cliff's delta: share of S-prompt/SH-prompt pairings where S is higher, minus the share where it is lower
  own      difference of means / the learner's own pooled within-sound SD
  blended  the same, but the SD is mixed with the other speakers' typical SD, which counts as 8 extra degrees of freedom.
           With few tries the own SD is itself a guess; blending steadies it, and stops tiny differences between very
           tight tries from counting as large
  perm     permutation test on the difference of means, 200 shuffles, textbook settings: p <= .05 different,
           p > .30 alike, otherwise unsure. Not tuned

SETTINGS for rank, own, blended: chosen per n, from the OTHER six speakers only.
  cut_different = largest 95th percentile of |statistic| over those speakers and three same-sound learners (S, SH, mix)
  cut_alike     = smallest over those speakers of (5th percentile for typical speech, 10th percentile for a half contrast)
  above cut_different: apart/swapped; below cut_alike: alike; between: unsure.
  If the cuts cross, both errors are already within target, so their midpoint is the single cut and nothing is unsure.

GOOD ENOUGH at 5 pairs, WORST held-out speaker:
  G1 typical called alike <= 5%         G2 same sound (S, SH or mix) called different <= 10%
  G3 typical called swapped <= 1%       G4 typical called apart >= 80%
  G5 same sound called alike >= 50%     G6 half contrast called alike <= 20%

SCENARIOS, 2000 draws each without replacement; 3/5/10 pairs are the first tries of the same 20.
  Used for settings: typical, same S, same SH, same mix (tries drawn from half S, half SH tokens), half contrast.
  Only tested: swapped; contrast at 75% and 25%; typical and same S with scatter x1.5 and x2; "tight" (scatter x0.5, a
  guess at repeated words) typical, same S, and 25% and 10% contrasts; typical, same S and same SH under each microphone curve of 01.
  False confidence, all same-sound learners using S (so any "different" is false):
    vowel    S-prompt tries before front vowels, SH-prompt tries before rounded ones (an unmatched word pair)
    drift    S-prompt tries from the first half of the clips, SH-prompt tries from the second half (not interleaved)
    cluster  tries taken clip by clip, all S tokens of a clip together (non-independent tries)
  LOOKS: look at 5 pairs; if unsure, go to 10; if still unsure, to 20. Errors are counted over all looks.

Run: OMP_NUM_THREADS=1 PYTHONDONTWRITEBYTECODE=1 nice .venv/bin/python studies/calibration/scripts/03_alike_rule.py CACHE_DIR
     (needs CACHE_DIR/spectra.npz from 01)
"""
import json, sys
from pathlib import Path
import numpy as np, pandas as pd

ROOT = Path(__file__).resolve().parents[3]
OUT = Path(__file__).resolve().parents[1] / "results"
z = np.load(Path(sys.argv[1]) / "spectra.npz", allow_pickle=True)
S = z["S"].astype(float); M = pd.DataFrame(z["m"], columns=["spk", "clip", "kind", "uid"]); M["uid"] = M.uid.astype(int)
fr = (M.kind != "fth").values; S, M = S[fr], M[fr].reset_index(drop=True)
F = np.fft.rfftfreq(512, 1 / 16000); FB = F[(F >= 1000) & (F <= 8000)]
SPK = sorted(M.spk.unique()); NS = (3, 5, 10, 20); R = 2000; NMAX = 20
rng = np.random.default_rng(int(sys.argv[2]) if len(sys.argv) > 2 else 3)  # optional: other seed, other output folder
OUT = Path(sys.argv[3]) if len(sys.argv) > 3 else OUT
pd.set_option("display.width", 220, "display.max_columns", 40, "display.max_rows", 500)

def tok(P):
    c = np.log2((P * FB).sum(1) / P.sum(1))
    return M.assign(v=c).groupby(["spk", "clip", "kind", "uid"], sort=False).v.median().reset_index()

T = tok(S)
# following phone, recomputed exactly as uid was assigned in 01
man = pd.read_csv(ROOT / "data/arctic_manifest.csv")
man = man[man.clip_id.isin(pd.read_parquet(ROOT / "data/cache/acoustic.parquet", columns=["clip_id"]).clip_id.unique())]
nxt, uid = {}, 0
for cid, iv in man.sort_values("start_s").groupby("clip_id", sort=True):
    following = iv.prompt.shift(-1)
    for p, lab, f in zip(iv.prompt, iv.label, following):
        if p in ("f", "th") or lab in ("s", "sh"):
            uid += 1; nxt[uid] = f
T["next"] = T.uid.map(nxt)
FRONT, ROUND = {"iy", "ih", "ey", "y"}, {"uw", "uh", "ow", "ao", "w", "oy"}
CURVES = {"dull6": -6 / (1 + np.exp(-(FB - 4000) / 200)), "dull12": -12 / (1 + np.exp(-(FB - 4000) / 200)),
          "bright": 6 * np.log2(FB / 1000), "cut6k": -60 / (1 + np.exp(-(FB - 6000) / 60))}
floor = {k: S[((M.spk == k) & (M.kind == "s")).values].mean() * 1e-5 for k in SPK}
fl = M.spk.map(floor).values[:, None]
TM = {c: tok(S * 10 ** (H / 10) + fl) for c, H in CURVES.items()}

def draw(x, m):
    return x[np.argsort(rng.random((R, len(x))), 1)[:, :m]]
def two(x):
    d = draw(x, 2 * NMAX); return d[:, :NMAX], d[:, NMAX:]
def widen(x, f):
    return np.median(x) + f * (x - np.median(x))

def scenarios(k):
    t = T[T.spk == k]; s, h = t[t.kind == "s"].v.values, t[t.kind == "sh"].v.values; g = np.median(s) - np.median(h)
    q = {"typical": (draw(s, NMAX), draw(h, NMAX)), "same S": two(s), "same SH": two(h), "swapped": (draw(h, NMAX), draw(s, NMAX))}
    m = [np.where(rng.random((R, NMAX)) < .5, draw(s, NMAX), draw(h, NMAX)) for _ in range(2)]; q["same mix"] = (m[0], m[1])
    for f in (75, 50, 25):
        q[f"contrast {f}%"] = (draw(s, NMAX) - (1 - f / 100) * g, draw(h, NMAX))
    for f in (1.5, 2):
        q[f"typical, scatter x{f}"] = (draw(widen(s, f), NMAX), draw(widen(h, f), NMAX)); q[f"same S, scatter x{f}"] = two(widen(s, f))
    ts, th = widen(s, .5), widen(h, .5)
    q["tight typical"] = (draw(ts, NMAX), draw(th, NMAX)); q["tight same S"] = two(ts)
    for f in (25, 10):
        q[f"tight contrast {f}%"] = (draw(ts, NMAX) - (1 - f / 100) * g, draw(th, NMAX))
    for c, X in TM.items():
        x = X[X.spk == k]; a, b = x[x.kind == "s"].v.values, x[x.kind == "sh"].v.values
        q[f"typical, mic {c}"] = (draw(a, NMAX), draw(b, NMAX)); q[f"same S, mic {c}"] = two(a); q[f"same SH, mic {c}"] = two(b)
    st = t[t.kind == "s"]
    q["same S, vowel"] = (draw(st[st.next.isin(FRONT)].v.values, NMAX), draw(st[st.next.isin(ROUND)].v.values, NMAX))
    clips = np.array(sorted(st["clip"].unique())); early = set(clips[:len(clips) // 2])
    e = st["clip"].isin(early).values; q["same S, drift"] = (draw(st.v.values[e], NMAX), draw(st.v.values[~e], NMAX))
    by = [v.v.values for _, v in st.groupby("clip")]; A, B = [], []
    for _ in range(R):
        o = rng.permutation(len(by)); half = len(o) // 2
        A.append(np.concatenate([by[i] for i in o[:NMAX]])[:NMAX]); B.append(np.concatenate([by[i] for i in o[half:half + NMAX]])[:NMAX])
    q["same S, cluster"] = (np.array(A), np.array(B))
    return q

Q = {k: scenarios(k) for k in SPK}
sd_typ = {k: float(np.sqrt(np.mean([T[(T.spk == k) & (T.kind == d)].v.var() for d in ("s", "sh")]))) for k in SPK}
gap = {k: float(np.diff(T[T.spk == k].groupby("kind").v.median().loc[["sh", "s"]])[0]) for k in SPK}
print("within-sound SD (octaves)", {k: round(v, 3) for k, v in sd_typ.items()}); print("gap / SD", {k: round(gap[k] / sd_typ[k], 2) for k in SPK})
c = T[T.kind == "s"].groupby(["spk", "clip"]).v
icc = {k: round(float(1 - (T[(T.spk == k) & (T.kind == "s")].v - c.transform("mean")[T.spk == k]).pow(2).sum()
       / max((T[(T.spk == k) & (T.kind == "s")].shape[0] - T[(T.spk == k) & (T.kind == "s")]["clip"].nunique()), 1)
       / T[(T.spk == k) & (T.kind == "s")].v.var()), 2) for k in SPK}
print("share of /s/ variance shared within a clip", icc)

# one set of 200 random relabelings per n, shared by all draws (a speed change only, made before any result was seen)
SHUF = {n: np.where(np.argsort(np.argsort(rng.random((200, 2 * n)), 1), 1) < n, 1.0, -1.0).T for n in NS}
base = {}   # (spk, scenario, n) -> diff, own sd, rank, perm p
for k in SPK:
    for name, (a, b) in Q[k].items():
        for n in NS:
            x, y = a[:, :n], b[:, :n]; d = x.mean(1) - y.mean(1); sd = np.sqrt((x.var(1, ddof=1) + y.var(1, ddof=1)) / 2)
            r = np.sign(x[:, :, None] - y[:, None, :]).mean((1, 2))
            al = np.concatenate([x, y], 1)
            cnt = (np.abs(al @ SHUF[n]) / n >= np.abs(d)[:, None] - 1e-12).sum(1)
            base[k, name, n] = (d, sd, r, (cnt + 1) / 201)
RULES = ("rank", "own", "blended", "perm")
def stat(rule, key, s0):
    d, sd, r, p = base[key]; n = key[2]; df = 2 * n - 2
    return {"rank": r, "own": d / np.maximum(sd, 1e-6), "blended": d / np.sqrt((df * sd ** 2 + 8 * s0 ** 2) / (df + 8))}[rule]
SAME = ("same S", "same SH", "same mix")
cuts, verdict = [], {}
for k in SPK:
    oth = [q for q in SPK if q != k]; s0 = float(np.median([sd_typ[q] for q in oth]))
    for rule in RULES:
        for n in NS:
            if rule != "perm":
                hi = max(np.quantile(np.abs(stat(rule, (q, m, n), s0)), .95, method="higher") for q in oth for m in SAME)
                lo = min(min(np.quantile(np.abs(stat(rule, (q, "typical", n), s0)), .05, method="lower"),
                             np.quantile(np.abs(stat(rule, (q, "contrast 50%", n), s0)), .10, method="lower")) for q in oth)
                if lo > hi: lo = hi = (lo + hi) / 2
                cuts.append((k, rule, n, lo, hi))
            for name in Q[k]:
                if rule == "perm":
                    p, sg = base[k, name, n][3], base[k, name, n][0]; dif, ali = p <= .05, p > .30
                else:
                    sg = stat(rule, (k, name, n), s0); dif, ali = np.abs(sg) > hi, np.abs(sg) < lo
                verdict[k, rule, name, n] = np.where(dif & (sg > 0), "apart", np.where(dif, "swapped", np.where(ali, "alike", "unsure")))
C = pd.DataFrame(cuts, columns=["spk", "rule", "n", "alike_below", "different_above"]); C.round(4).to_csv(OUT / "J_cuts.csv", index=False)
print("\ncuts, mean over held-out speakers"); print(C.groupby(["rule", "n"])[["alike_below", "different_above"]].mean().round(2).unstack())
rows = []
OUTC = ("apart", "swapped", "alike", "unsure")
for k in SPK:
    for rule in RULES:
        for name in Q[k]:
            for n in NS:
                v = verdict[k, rule, name, n]; rows.append((k, rule, name, str(n), *[(v == o).mean() for o in OUTC]))
            v = verdict[k, rule, name, 5].copy()
            for n in (10, 20):
                v = np.where(v == "unsure", verdict[k, rule, name, n], v)
                rows.append((k, rule, name, f"5 then {'10' if n == 10 else '10, 20'}", *[(v == o).mean() for o in OUTC]))
V = pd.DataFrame(rows, columns=["spk", "rule", "scenario", "pairs", *OUTC]); V["different"] = V.apart + V.swapped
V.round(4).to_csv(OUT / "J_alike_rule.csv", index=False)

def goals(rule, pairs):
    v = V[(V.rule == rule) & (V.pairs == pairs)]; w = lambda s, c, f: getattr(v[v.scenario.isin([s] if isinstance(s, str) else s)].groupby("spk")[c].agg(f), f)()
    g = {"G1 typical alike": w("typical", "alike", "max"), "G2 same different": w(SAME, "different", "max"), "G3 typical swapped": w("typical", "swapped", "max"),
         "G4 typical apart": w("typical", "apart", "min"), "G5 same alike": w(SAME, "alike", "min"), "G6 half alike": w("contrast 50%", "alike", "max")}
    ok = [g["G1 typical alike"] <= .05, g["G2 same different"] <= .10, g["G3 typical swapped"] <= .01, g["G4 typical apart"] >= .80, g["G5 same alike"] >= .50, g["G6 half alike"] <= .20]
    return {"rule": rule, "pairs": pairs, **g, "passed": sum(ok), "failed": " ".join(f"G{i + 1}" for i, o in enumerate(ok) if not o)}
PL = [str(n) for n in NS] + ["5 then 10", "5 then 10, 20"]
G = pd.DataFrame([goals(r, p) for r in RULES for p in PL]); G.round(3).to_csv(OUT / "J_goals.csv", index=False)
print("\nworst held-out speaker against the goals"); print(G.round(3).to_string(index=False))
for p in ("5", "10"):
    x = V[V.pairs == p].groupby(["scenario", "rule"], sort=False)
    print(f"\n{p} pairs: mean over speakers | worst"); print(pd.concat({"different": x.different.mean().unstack(), "diff max": x.different.max().unstack(),
        "alike": x.alike.mean().unstack(), "alike max": x.alike.max().unstack()}, axis=1).round(2).to_string())
