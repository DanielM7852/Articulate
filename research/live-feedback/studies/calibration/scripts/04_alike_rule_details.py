"""Details of the rank rule, ADDED AFTER SEEING 03. EXPLORATORY; reads 03's results and the spectra cache.

K1 cuts in countable form, and how much they vary with the speaker left out     K2 outcomes of "5 pairs, then 5 more if unsure"
K3 is the rank statistic right? compare with scipy's Mann-Whitney U              K4 how much tighter are tries with the same next sound?
K5 enough tokens for every scenario?

Run after 03: nice .venv/bin/python studies/calibration/scripts/04_alike_rule_details.py CACHE_DIR
"""
import sys
from pathlib import Path
import numpy as np, pandas as pd
from scipy.stats import mannwhitneyu
OUT = Path(__file__).resolve().parents[1] / "results"; pd.set_option("display.width", 200)
C = pd.read_csv(OUT / "J_cuts.csv"); C = C[C["rule"] == "rank"]
print("K1 cuts by held-out speaker"); print(C.groupby("n")[["alike_below", "different_above"]].agg(["min", "max"]).round(3))
for n, g in C.groupby("n"):
    t = n * n; w = np.arange(t + 1); d = np.abs(2 * w - t) / t
    for r in g.itertuples():
        a, b = w[d < r.alike_below - 1e-9], w[(d > r.different_above + 1e-9) & (w > t / 2)]
        print(f"  n={n} {r.spk}: alike if S is higher in {a.min() if len(a) else '-'}..{a.max() if len(a) else '-'} of {t}; different if >= {b.min() if len(b) else 'never'}")
V = pd.read_csv(OUT / "J_alike_rule.csv"); V = V[V["rule"] == "rank"]
rows = []
for p in ("5", "10", "5 then 10"):
    for s, g in V[V.pairs == p].groupby("scenario", sort=False):
        rows.append((p, s, *[f(g[c]) for c in ("apart", "swapped", "alike", "unsure") for f in (np.mean, np.min, np.max)]))
K = pd.DataFrame(rows, columns=["pairs", "scenario"] + [f"{c}_{f}" for c in ("apart", "swapped", "alike", "unsure") for f in ("mean", "min", "max")])
K.round(3).to_csv(OUT / "K_rank_rule_summary.csv", index=False)
print("K2"); print(K[K.pairs != "10"].drop(columns=[c for c in K if c.endswith("_min") and not c.startswith("apart")]).round(2).to_string(index=False))
x = V[V.scenario.isin(["typical", "same S", "same SH", "same mix", "contrast 50%"]) & V.pairs.isin(["5", "5 then 10"])]
print(x.set_index(["pairs", "scenario", "spk"])[["apart", "swapped", "alike", "unsure"]].round(3).to_string())
r = np.random.default_rng(0); bad = 0
for _ in range(300):
    n = r.choice([3, 5, 10, 20]); a, b = r.normal(.5, 1, n), r.normal(0, 1, n)
    bad += abs(np.sign(a[:, None] - b[None]).mean() - (2 * mannwhitneyu(a, b).statistic / n ** 2 - 1)) > 1e-9
print("K3 mismatches with scipy:", bad, "of 300")
if len(sys.argv) > 1:
    ROOT = Path(__file__).resolve().parents[3]
    z = np.load(Path(sys.argv[1]) / "spectra.npz", allow_pickle=True); M = pd.DataFrame(z["m"], columns=["spk", "clip", "kind", "uid"])
    F = np.fft.rfftfreq(512, 1 / 16000); FB = F[(F >= 1000) & (F <= 8000)]; S = z["S"].astype(float)
    M["v"] = np.log2((S * FB).sum(1) / S.sum(1)); T = M[M.kind != "fth"].groupby(["spk", "clip", "kind", "uid"]).v.median().reset_index()
    man = pd.read_csv(ROOT / "data/arctic_manifest.csv"); clips = set(M["clip"]); ok = pd.read_parquet(ROOT / "data/cache/acoustic.parquet", columns=["clip_id"]).clip_id.unique()
    nxt, uid = {}, 0
    for _, iv in man[man.clip_id.isin(ok)].sort_values("start_s").groupby("clip_id", sort=True):
        for p, lab, f, d in zip(iv.prompt, iv.label, iv.prompt.shift(-1), iv.label):
            if p in ("f", "th") or lab in ("s", "sh"):
                uid += 1; nxt[uid] = (f, lab)
    T["next"] = T.uid.astype(int).map(lambda u: nxt[u][0]); T["lab"] = T.uid.astype(int).map(lambda u: nxt[u][1])
    print("label check, share matching:", (T.lab == T.kind).mean())
    g = T.groupby(["spk", "kind"]); full = g.v.std()
    big = T.groupby(["spk", "kind", "next"]).v.agg(["std", "size"]).query("size >= 10")
    inside = big.groupby(["spk", "kind"]).apply(lambda q: np.sqrt(np.average(q["std"] ** 2, weights=q["size"])))
    print("K4 scatter with same next sound / overall"); print((inside / full).unstack().round(2))
    s = T[T.kind == "s"]; fr, ro = s[s.next.isin({"iy", "ih", "ey", "y"})], s[s.next.isin({"uw", "uh", "ow", "ao", "w", "oy"})]
    print("K5"); print(pd.DataFrame({"front": fr.groupby("spk").size(), "round": ro.groupby("spk").size(),
        "median difference, octaves": fr.groupby("spk").v.median() - ro.groupby("spk").v.median()}).round(3))
