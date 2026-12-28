"""How much audio after the release does k / p / t need, and does a trained model beat the simple cues?

Every k, p, t with an ESTIMATED release is described using audio up to release + L, for L = 5 ... 80 ms. One 3-class
model is trained per setting; the k-p and k-t results compare just those two probabilities.
Rerun: .venv/bin/python studies/kp_stops/scripts/02_place_at_release.py     (a few minutes on 8 cores)

Models  centroid      one number: 1-8 kHz-style burst centroid, nearest class mean on it
        class means   nearest class mean on 12 standardized burst-shape numbers (kplib.SHAPE_NAMES)
        LR shape      logistic regression on the same 12 numbers
        LR mel        logistic regression on the mel patch from 60 ms before the release to release + L
        MLP mel       one hidden layer of 32 on the same patch
Splits  strict        test speaker AND test sentences unseen (headline)
        speaker       test speaker unseen, sentences seen (read by other people): the usual LOSO
        pooled        clips split at random, test speaker's other clips in training (optimistic)
        within        trained and tested on one speaker, different clips
Tuning (regularization, early stopping) uses the tuning speaker only. within / pooled use fixed settings.

Outputs: results/place_curve.csv, results/place_by_speaker.csv, results/place_predictions.parquet (strict only)
"""
from multiprocessing import Pool

import numpy as np
import pandas as pd
from sklearn.linear_model import LogisticRegression

import kplib as K
import nets

LOOK = [0.005, 0.01, 0.02, 0.03, 0.04, 0.06, 0.08]
MODELS = ["centroid", "class means", "LR shape", "LR mel", "MLP mel"]
Y = {"k": 0, "p": 1, "t": 2}
CS_SHAPE, CS_MEL = (0.01, 0.1, 1.0), (0.0003, 0.003, 0.03)


def extract(args):
    cid, rel = args
    x = K.read_wav(cid)
    return [([K.shape_features(x, r, L) for L in LOOK], [K.anchored_patch(x, r, L) for L in LOOK]) for r in rel]


def fit_ncm(X, y):
    mu, sd = X.mean(0), X.std(0) + 1e-9
    cen = np.stack([((X - mu) / sd)[y == c].mean(0) for c in range(3)])
    return lambda Z: -0.5 * ((((Z - mu) / sd)[:, None] - cen) ** 2).sum(2)


def fit_lr(X, y, C):
    mu, sd = X.mean(0), X.std(0) + 1e-6
    m = LogisticRegression(C=C, class_weight="balanced", max_iter=400).fit((X - mu) / sd, y)
    return lambda Z: m.decision_function((Z - mu) / sd)


def fit(model, S, M, y, tr, tu, seed=0):
    """Returns score function [n, 3]; tu = tuning rows, or None for fixed settings."""
    if model == "centroid":
        f = fit_ncm(S[tr][:, :1], y[tr])
        return lambda i: f(S[i][:, :1])
    if model == "class means":
        f = fit_ncm(S[tr], y[tr])
        return lambda i: f(S[i])
    if model in ("LR shape", "LR mel"):
        X, Cs = (S, CS_SHAPE) if model == "LR shape" else (M, CS_MEL)
        if tu is None:
            f = fit_lr(X[tr], y[tr], Cs[1])
        else:
            f = max((fit_lr(X[tr], y[tr], C) for C in Cs), key=lambda g: K.bal_acc(y[tu], g(X[tu]).argmax(1), range(3)))
        return lambda i: f(X[i])
    if tu is None:                                   # early stopping needs held-out rows: take every 5th training row
        tu, tr = tr[::5], np.delete(tr, np.s_[::5])
    net, _ = nets.train(M[tr], y[tr], M[tu], y[tu], 3, hidden=32, seed=seed, epochs=60, batch=128, dropout=0.3,
                        wd=1e-2, patience=8)
    return lambda i: net.logits(M[i])


def job(a):
    model, li, split = a
    S, M, y = G["S"][li], G["M"][li], G["y"]
    spk, txt, half = G["spk"], G["txt"], G["clipfold"]
    out = np.full((len(y), 3), np.nan)
    if split in ("strict", "speaker"):
        for f in K.speaker_folds():
            for q in range(K.N_TEXT):
                te = np.where((spk == f.test) & (txt == q))[0]
                if split == "strict":
                    tr = np.where(np.isin(spk, f.train) & (txt != q))[0]
                    tu = np.where((spk == f.tune) & (txt == q))[0]
                else:
                    if q:
                        break
                    te = np.where(spk == f.test)[0]
                    tr, tu = np.where(np.isin(spk, f.train))[0], np.where(spk == f.tune)[0]
                out[te] = fit(model, S, M, y, tr, tu)(te)
    elif split == "pooled":
        for h in range(5):
            te = np.where(half == h)[0]
            out[te] = fit(model, S, M, y, np.where(half != h)[0], None)(te)
    else:
        for s in K.SPEAKERS:
            for h in range(5):
                te = np.where((spk == s) & (half == h))[0]
                out[te] = fit(model, S, M, y, np.where((spk == s) & (half != h))[0], None)(te)
    return a, out


G = {}


def init(g):
    G.update(g)


def scores(z, y, spk):
    """Per-speaker balanced accuracy for each task, plus the transfer index of the pair scores."""
    rows = []
    for task, cs in (("k vs p", (0, 1)), ("k vs t", (0, 2)), ("p vs t", (1, 2)), ("k / p / t", (0, 1, 2))):
        m = np.isin(y, cs)
        hat = np.array(cs)[z[m][:, cs].argmax(1)]
        for s in K.SPEAKERS:
            i = spk[m] == s
            r = {"task": task, "speaker": s, "n": int(i.sum()), "bal_acc": K.bal_acc(y[m][i], hat[i], cs)}
            if len(cs) == 2:
                d = (z[m][:, cs[0]] - z[m][:, cs[1]])[i]
                a, b = d[y[m][i] == cs[0]], d[y[m][i] == cs[1]]
                r |= {"auc": K.auc(a, b), "mid": (np.median(a) + np.median(b)) / 2, "gap": np.median(a) - np.median(b)}
            rows.append(r)
    return pd.DataFrame(rows)


if __name__ == "__main__":
    st = pd.read_parquet(K.RES / "stops.parquet")
    st = st[st.cmu.isin(list("kpt")) & st.release_s.notna()].reset_index(drop=True)
    by = [(c, g.release_s.tolist()) for c, g in st.groupby("clip_id", sort=False)]
    with Pool(8) as pool:
        X = [r for rr in pool.map(extract, by, chunksize=16) for r in rr]
    g = {"S": [np.stack([r[0][i] for r in X]) for i in range(len(LOOK))],
         "M": [np.stack([r[1][i] for r in X]) for i in range(len(LOOK))],
         "y": st.cmu.map(Y).values, "spk": st.speaker.values, "txt": st.text_fold.values,
         "clipfold": (st.clip_id.map({c: i for i, c in enumerate(sorted(st.clip_id.unique()))}) * 7919 % 5).values}
    jobs = [(m, i, "strict") for m in MODELS for i in range(len(LOOK))]
    jobs += [(m, i, s) for m in MODELS for i in (3,) for s in ("speaker", "pooled", "within")]
    with Pool(8, initializer=init, initargs=(g,)) as pool:
        res = pool.map(job, jobs, chunksize=1)
    by_spk, preds = [], []
    for (m, i, s), z in res:
        t = scores(z, g["y"], g["spk"])
        by_spk.append(t.assign(model=m, look_ms=round(1000 * LOOK[i]), split=s))
        if s == "strict":
            preds.append(st[["clip_id", "i"]].assign(model=m, look_ms=round(1000 * LOOK[i]), z_k=z[:, 0], z_p=z[:, 1], z_t=z[:, 2]))
    B = pd.concat(by_spk, ignore_index=True)
    B.round(4).to_csv(K.RES / "place_by_speaker.csv", index=False)
    C = B.groupby(["split", "task", "model", "look_ms"], sort=False).agg(
        n=("n", "sum"), median=("bal_acc", "median"), worst=("bal_acc", "min"),
        worst_speaker=("bal_acc", lambda v: B.speaker[v.idxmin()]), auc_median=("auc", "median"), auc_worst=("auc", "min"),
        mid_sd=("mid", "std"), gap_med=("gap", "median")).reset_index()
    C["transfer_index"] = C.mid_sd / C.gap_med
    C.drop(columns=["mid_sd", "gap_med"]).round(3).to_csv(K.RES / "place_curve.csv", index=False)
    pd.concat(preds, ignore_index=True).to_parquet(K.RES / "place_predictions.parquet")
    pd.set_option("display.width", 200)
    q = C[C.split == "strict"]
    for t in ("k vs p", "k vs t", "k / p / t"):
        print(t); print(q[q.task == t].pivot(index="model", columns="look_ms", values="median").round(3))
        print(q[q.task == t].pivot(index="model", columns="look_ms", values="worst").round(3))
    print(C[C.look_ms == 30].pivot_table(index=["task", "model"], columns="split", values=["median", "worst"]).round(3).to_string())
