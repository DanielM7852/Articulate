"""Does a lightweight TRAINED causal classifier give "closure now" and "voiced vs voiceless stop" better than the rules
of 06, and does its voicing answer describe the sound that was made or the letter the word calls for?
Rerun: .venv/bin/python studies/kp_stops/scripts/08_gap_voicing_model.py            (3 workers, a few minutes)
       add --reuse to skip training and rebuild the tables from the saved probabilities

Inputs: cache/rel.npy, per_decision.npy, clips.parquet, results/stops.parquet, voicing_thresholds.csv and the 06 result
tables, phonetic_buckets segments, the router's cached decodes. Audio is read only to estimate ch / jh releases.

Definitions
  input      the last 120 ms: kplib.patches (20 mel bands x 24) + the last 12 periodicity values.
  models     lr (logistic regression) and mlp (one hidden layer of 64), one per test speaker and text fold.
  closure    positive = decisions from 10 ms after the labeled start of p t k b d g ch jh to the ESTIMATED release (no
             release detected: the first half of the label). Negative = vowels, nasals, approximants, fricatives, not
             within 20 ms of a stop edge. Everything else, pauses included, is left out of training.
  voicing    every decision inside p t k b d g; positive = b d g BY DICTIONARY LABEL. The answer is "voiced" if the
             probability is >= 0.5 (classes are weighted equally in training).
  gap mark   probability >= theta; off again after 3 decisions below. Matching, false gaps and latency are 06's.
  theta      per test speaker, from the TUNING speaker only (all 4 text folds): the lowest threshold such that it and
             every higher one give <= the budget of false gaps per minute. Budgets fixed in advance: 3 and 10.
  measured closure voicing   periodic if more than half of the decisions from 25 ms after the start to the release (or
             end) are >= the rule's training-fitted threshold. It is a measurement of this signal, not a truth: English
             voicing is also carried by the delay from release to voicing.
  strict split: test speaker and test sentences are unseen. Early stopping uses the tuning speaker.

Outputs: cache/post_gap_<model>.npz, post_voice_<model>.npz; results/gapmodel_*.csv, voicemodel_*.csv
"""
from __future__ import annotations

import argparse
import importlib.util
from multiprocessing import Pool
from pathlib import Path

import numpy as np
import pandas as pd

import kplib as K
import nets

_s = importlib.util.spec_from_file_location("gap_voicing", Path(__file__).with_name("06_gap_voicing.py"))
G = importlib.util.module_from_spec(_s)
_s.loader.exec_module(G)

MODELS = ("lr", "mlp")
NPER = 12
TARGET = G.SOUNDS
KEEP_FRIC, KEEP_OTHER = 0.30, 0.10
BUDGETS = (3.0, 10.0)
THETAS = np.round(np.r_[np.arange(0.05, 0.99, 0.005), np.arange(0.99, 0.999, 0.001), 0.999, 0.9995, 0.9999, 0.99999], 6)


# ---------------------------------------------------------------- pieces (tested) ----------------------------------
def _dec(t: float, n: int, up: bool = False) -> int:
    v = np.ceil(t * 100 - 1e-6) if up else np.floor(t * 100 + 1e-6)
    return int(min(max(v, 0), n))


def closure_labels(S: pd.DataFrame, nd: int) -> np.ndarray:
    """1 closure, 0 vowel / nasal / approximant / fricative, -1 left out. S = one clip's segments with release_s."""
    y = np.full(nd, -1, np.int8)
    for r in S[S.bucket.isin(G.OTHER_BUCKETS)].itertuples():
        y[_dec(r.start_s, nd) + 1: _dec(r.end_s, nd) + 1] = 0
    T = S[S.cmu.isin(TARGET)]
    for r in T.itertuples():
        for edge in (r.start_s, r.end_s):
            y[_dec(edge - 0.02, nd, True): _dec(edge + 0.02, nd) + 1] = -1
    for r in T.itertuples():
        stop = r.release_s if np.isfinite(r.release_s) else (r.start_s + r.end_s) / 2
        y[_dec(r.start_s + 0.01, nd, True): _dec(stop, nd) + 1] = 1
    return y


def voice_labels(S: pd.DataFrame, nd: int) -> np.ndarray:
    y = np.full(nd, -1, np.int8)
    for r in S[S.cmu.isin(G.STOPS6)].itertuples():
        y[_dec(r.start_s, nd) + 1: _dec(r.end_s, nd) + 1] = int(r.cmu in G.VOICED)
    return y


def inputs(rel: np.ndarray, per: np.ndarray, d: np.ndarray) -> np.ndarray:
    i = np.asarray(d)[:, None] - NPER + 1 + np.arange(NPER)
    p = np.where(i < 0, 0.0, per[np.clip(i, 0, None)])
    return np.concatenate([K.patches(rel, d), p.astype(np.float32)], 1)


def closure_periodic(per: np.ndarray, start: float, closure_end: float, th: float) -> bool | None:
    v = per[int(np.ceil((start + 0.025) * 100 - 1e-6)): int(np.floor(closure_end * 100 + 1e-6)) + 1]
    return bool((v >= th).mean() > 0.5) if len(v) else None


# ---------------------------------------------------------------- training ------------------------------------------
_D: dict = {}


def data():
    if not _D:
        C = pd.read_parquet(K.CACHE / "clips.parquet")
        _D.update(C=C.set_index("clip_id"), clips=list(C.clip_id), rel=np.load(K.CACHE / "rel.npy", mmap_mode="r"),
                  per=np.load(K.CACHE / "per_decision.npy")[:, 2], seg=dict(list(segments().groupby("clip_id"))))
    return _D


def clip_arrays(D, c):
    r = D["C"].loc[c]
    m0, nm, d0, nd = (int(r[k]) for k in ("m0", "nm", "d0", "nd"))
    return D["rel"][m0:m0 + nm], D["per"][d0:d0 + nd], nd


def sample(D, clips, task, rng):
    X, Y = [], []
    for c in clips:
        rel, per, nd = clip_arrays(D, c)
        S = D["seg"][c]
        if task == "gap":
            y = closure_labels(S, nd)
            keep = np.full(nd, KEEP_OTHER)
            for r in S[S.bucket == "fricative"].itertuples():
                keep[_dec(r.start_s, nd) + 1: _dec(r.end_s, nd) + 1] = KEEP_FRIC
            d = np.flatnonzero((y == 1) | ((y == 0) & (rng.random(nd) < keep)))
        else:
            y = voice_labels(S, nd)
            d = np.flatnonzero(y >= 0)
        if len(d):
            X.append(inputs(rel, per, d))
            Y.append(y[d])
    return np.concatenate(X), np.concatenate(Y)


def job(a):
    task, name, fi, q = a
    D = data()
    f = K.speaker_folds()[fi]
    tr, tu, te = K.split_clips(D["clips"], f, q)
    rng = np.random.default_rng(100 * fi + q)
    X, y = sample(D, tr, task, rng)
    Xv, yv = sample(D, tu, task, rng)
    net, ep = nets.train(X, y, Xv, yv, 2, hidden=0 if name == "lr" else 64, seed=100 * fi + q, epochs=12,
                         batch=1024, lr=2e-3, patience=2, balance=True)
    post = {}
    for c in tu + te:
        rel, per, nd = clip_arrays(D, c)
        post[c] = net.proba(inputs(rel, per, np.arange(nd)))[:, 1].astype(np.float32)
    info = {"task": task, "model": name, "test": f.test, "tune": f.tune, "text_fold": q, "n_train": len(y),
            "positive_share": round(float(y.mean()), 3), "best_epoch": ep, "n_params": net.n_params,
            "macs_per_decision": net.macs}
    return info, tu, te, post


def train_all(workers: int) -> dict:
    C = pd.read_parquet(K.CACHE / "clips.parquet").set_index("clip_id")
    out, infos = {}, []
    with Pool(workers) as pool:
        for task in ("gap", "voice"):
            for name in MODELS:
                P = {k: np.zeros(int(C.nd.sum()), np.float32) for k in ("test", "tune")}
                jobs = [(task, name, fi, q) for fi in range(7) for q in range(K.N_TEXT)]
                for info, tu, te, post in pool.map(job, jobs, chunksize=1):
                    for role, cs in (("tune", tu), ("test", te)):
                        for c in cs:
                            P[role][C.d0[c]:C.d0[c] + C.nd[c]] = post[c]
                    infos.append(info)
                np.savez(K.CACHE / f"post_{task}_{name}.npz", **P)
                out[task, name] = P
                print("trained", task, name, flush=True)
    pd.DataFrame(infos).to_csv(K.RES / "gapmodel_training.csv", index=False)
    return out


# ---------------------------------------------------------------- releases ------------------------------------------
def _releases(a):
    cid, rows = a
    x = K.read_wav(cid)
    return [(cid, i, K.find_release(x, s, e)) for i, s, e in rows]


def segments() -> pd.DataFrame:
    """All labeled phones with release_s on p t k b d g ch jh (stops from stops.parquet, ch jh estimated here)."""
    seg = pd.read_parquet(K.BUCKETS / "results" / "segments.parquet")
    st = pd.read_parquet(K.RES / "stops.parquet", columns=["clip_id", "i", "release_s"])
    path = K.CACHE / "post_gap_affricate_releases.npz"
    a = seg[seg.cmu.isin(["ch", "jh"])]
    if not path.exists():
        jobs = [(c, list(zip(g.i, g.start_s, g.end_s))) for c, g in a.groupby("clip_id")]
        got = [r for j in jobs for r in _releases(j)]
        np.savez(path, clip_id=np.array([g[0] for g in got]), i=np.array([g[1] for g in got]),
                 release_s=np.array([np.nan if g[2] is None else g[2] for g in got]))
    z = np.load(path)
    aff = pd.DataFrame({"clip_id": z["clip_id"], "i": z["i"], "release_s": z["release_s"]})
    return seg.merge(pd.concat([st, aff]), on=["clip_id", "i"], how="left")


# ---------------------------------------------------------------- closure model -------------------------------------
def capture(tables: dict):
    def save(df, name):
        tables.setdefault(name, []).append(df)
        return df
    return save


def choose_theta(g, C, tune: np.ndarray) -> pd.DataFrame:
    g.drop = tune.astype(np.float64)
    nc = len(C)
    false = np.array([np.bincount(g.clip_of[g.run(t, 1)[3]], minlength=nc) for t in THETAS])
    rows = []
    for f in K.speaker_folds():
        m = (C.speaker == f.tune).to_numpy()
        rate = false[:, m].sum(1) / g.other_min[m].sum()
        for b in BUDGETS:
            ok = np.flatnonzero(np.cumprod((rate <= b)[::-1])[::-1])
            j = int(ok[0]) if len(ok) else len(THETAS) - 1
            for q in range(K.N_TEXT):
                rows.append({"op": f"{b:g} per min", "test": f.test, "tune": f.tune, "text_fold": q,
                             "D_db": THETAS[j], "n_hops": 1, "tune_false_per_min": rate[j]})
    return pd.DataFrame(rows)


def closure_eval(C, seg6, st, probs):
    pdx = np.load(K.CACHE / "per_decision.npy").astype(np.float64)
    tables: dict = {}
    targets = {}
    for name in MODELS:
        g = G.Gap(pdx, C, seg6)
        ci = {c: i for i, c in enumerate(C.clip_id)}
        g.seg_end = np.zeros(len(C))
        np.maximum.at(g.seg_end, seg6.clip_id.map(ci).to_numpy(), seg6.end_s.to_numpy())
        P = probs["gap", name]
        ch = choose_theta(g, C, P["tune"])
        g.drop = P["test"].astype(np.float64)
        T, F, R, Pz = G.gap_evaluate(g, ch, st)
        one: dict = {}
        G.save = capture(one)
        G.gap_tables(g, T, F, R, Pz)
        G.pause_tables(g, R, Pz)
        one["gap_thresholds.csv"] = [ch.rename(columns={"D_db": "theta"}).drop(columns="n_hops")]
        # did the level really fall where the model says "closure"?
        level = pdx[:, 1] - pdx[:, 0]
        deepest = np.array([level[t.d0 + _dec(t.start_s, t.nd) + 1: t.d0 + _dec(t.end_s, t.nd) + 1].max(initial=0)
                            for t in T.itertuples()])
        rows = []
        for op, idx in T.groupby("op").groups.items():
            x, dp = T.loc[idx], deepest[idx]
            for label, m in (("level fell < 15 dB in the label", dp < 15), ("level fell >= 15 dB", dp >= 15)):
                rows.append({"op": op, "stops": label, "n": int(m.sum()), "share_of_all": m.mean(),
                             "model_fires": x.fire_s[m].notna().mean()})
        one["gap_quiet_check.csv"] = [pd.DataFrame(rows)]
        for k, v in one.items():
            tables.setdefault(k, []).append(pd.concat(v).assign(model=name))
        targets[name] = T
    for k, v in tables.items():
        df = pd.concat(v, ignore_index=True)
        df.insert(0, "model", df.pop("model"))
        if (K.RES / k).exists() and k in ("gap_detection.csv", "gap_false.csv", "gap_by_speaker.csv",
                                          "gap_by_context.csv", "gap_pause.csv",
                                          "gap_pause_wait.csv"):      # rules beside the model
            rule = pd.read_csv(K.RES / k).assign(model="rule")
            df = pd.concat([rule, df], ignore_index=True)
        df.to_csv(K.RES / k.replace("gap_", "gapmodel_"), index=False, float_format="%.4f")
    return targets


# ---------------------------------------------------------------- voicing model -------------------------------------
def voicing_eval(C, seg6, st, probs, targets):
    per = np.load(K.CACHE / "per_decision.npy")[:, 2].astype(np.float64)
    st = G.stop_frame(None, C, seg6, st)
    n = len(st)
    start, end, rel = st.start_s.to_numpy(), st.end_s.to_numpy(), st.release_s.to_numpy()
    released = np.isfinite(rel)
    closure_end = np.where(released, rel, end)
    voiced = st.voiced.to_numpy()
    th = pd.read_csv(K.RES / "voicing_thresholds.csv").set_index(["test", "text_fold"]).closure_threshold
    th = np.array([th[(s, q)] for s, q in zip(st.speaker, st.text_fold)])
    measured = [closure_periodic(per[d0:d0 + nd], s, e, t)
                for d0, nd, s, e, t in zip(st.d0, st.nd, start, closure_end, th)]
    measured = np.array([np.nan if v is None else float(v) for v in measured])
    rule = np.stack([G.at(per, st, start, t / 1000) >= th for t in G.T_MS], 1)

    curve, by_spk, by_ctx, after, verdict, probe = [], [], [], [], [], []
    for name in MODELS:
        P = probs["voice", name]
        X = np.stack([G.at(P["test"], st, start, t / 1000) for t in G.T_MS], 1)
        V = np.stack([G.at(P["tune"], st, start, t / 1000) for t in G.T_MS], 1)
        preds = X >= 0.5
        cum = {t: X[:, 2: list(G.T_MS).index(t) + 1].mean(1) >= 0.5 for t in G.T_MS if t >= 40}
        pick = np.zeros(n, int)
        for f in K.speaker_folds():
            tu = (st.speaker == f.tune).to_numpy()
            score = [((V[tu, j] >= 0.5)[voiced[tu]].mean() + (V[tu, j] < 0.5)[~voiced[tu]].mean()) / 2
                     for j in range(len(G.T_MS))]
            pick[st.speaker == f.test] = G.T_MS[int(np.argmax(score))]
        Y = np.stack([G.at(P["test"], st, np.where(released, rel, 0), t / 1000) for t in G.POST_MS], 1) >= 0.5
        for j, t in enumerate(G.T_MS):
            going = start + t / 1000 <= end
            base = {"model": name, "t_ms": int(t), "share_stop_still_going": going.mean(),
                    "share_release_already_past": (released & (start + t / 1000 > rel)).mean()}
            for label, pr, idx in [("one threshold", preds[:, j], np.ones(n, bool)),
                                   ("one threshold, stop still going", preds[:, j], going),
                                   ("one threshold, before release/end", preds[:, j], start + t / 1000 <= closure_end)]:
                curve.append({"rule": label, **base, "n": int(idx.sum()), **G.summary(st[idx], pr[idx])})
            if t in cum:
                curve.append({"rule": "mean from 30 ms to t", **base, "n": n, **G.summary(st, cum[t])})
            for s, r in G.speaker_bal(st, preds[:, j]).iterrows():
                by_spk.append({"model": name, "t_ms": int(t), "speaker": s, **r.to_dict()})
            for col in ("context", "before"):
                for cx, idx in st.groupby(col).groups.items():
                    i = idx.to_numpy()
                    by_ctx.append({"model": name, "split": col, "context": cx, "t_ms": int(t), "n": len(i),
                                   **G.summary(st.iloc[i], preds[i, j])})
        sub = st[released]
        for j, t in enumerate(G.POST_MS):
            for cx, idx in [("all released", np.ones(len(sub), bool))] + \
                           [(c, (sub.context == c).to_numpy()) for c in sorted(sub.context.unique())]:
                after.append({"model": name, "context": cx, "after_release_ms": int(t), "n": int(idx.sum()),
                              "n_voiced": int(sub.voiced[idx].sum()), **G.summary(sub[idx], Y[released, j][idx])})
        # router and verdict table, with 06's own code
        one: dict = {}
        G.save = capture(one)
        G.GAP_TARGETS = targets[name]
        G.router(st, None, preds, None, pick)
        v = one["voicing_router.csv"][0]
        v["who"] = v.who.str.replace("rule", f"model {name}")
        v.columns = [c.replace("rule_delay", "delay") for c in v.columns]
        verdict.append(v.assign(model=name))
        one["gap_router.csv"][0].assign(model=name).to_csv(
            K.RES / f"gapmodel_router_{name}.csv", index=False, float_format="%.4f")
        # sound made or letter expected?
        at = {"40 ms after start, still in closure": (preds[:, 3], start + 0.04 <= closure_end),
              "80 ms after start": (preds[:, 7], np.ones(n, bool)),
              "mean 30-100 ms": (cum[100], np.ones(n, bool)),
              "40 ms after release": (Y[:, 4], released)}
        probe += probe_rows(name, st, measured, at)
    ra = {"40 ms after start, still in closure": (rule[:, 3], start + 0.04 <= closure_end),
          "80 ms after start": (rule[:, 7], np.ones(n, bool))}
    probe += probe_rows("rule", st, measured, ra)
    probe += probe_rows("router", st, measured, {"its one answer": router_answer(st)})
    for rows, fname in [(curve, "curve"), (by_spk, "by_speaker"), (by_ctx, "by_context"), (after, "after_release"),
                        (probe, "made_vs_expected")]:
        pd.DataFrame(rows).to_csv(K.RES / f"voicemodel_{fname}.csv", index=False, float_format="%.4f")
    old = pd.read_csv(K.RES / "voicing_router.csv").assign(model="rule")
    new = pd.concat(verdict, ignore_index=True).query("who != 'router'")        # router rows are already in old
    pd.concat([old, new], ignore_index=True).to_csv(K.RES / "voicemodel_router.csv", index=False,
                                                    float_format="%.4f")


def router_answer(st):
    """(says voiced, answered) from the router's first live stop emission on the label, as in 06."""
    norm = {"pʰ": "p", "kʰ": "k", "ɡ": "g"}
    ph = pd.read_parquet(K.ROOT / "data" / "cache" / "generalist_phones.parquet")
    ph = ph[ph["mode"] == "live"].assign(sym=lambda z: z.p.map(lambda s: norm.get(s, s)))
    ph = {c: g for c, g in ph[ph.sym.isin(G.STOPS6)].groupby("clip_id")}
    said, ans = np.zeros(len(st), bool), np.zeros(len(st), bool)
    for i, r in enumerate(st.itertuples()):
        E = ph.get(r.clip_id)
        if E is None:
            continue
        es, ee = E.start_s.to_numpy(), E.end_s.to_numpy()
        ov = np.flatnonzero((es <= r.end_s + G.EARLY) & (ee >= r.start_s - G.EARLY))
        if len(ov):
            mid = (es[ov] + ee[ov]) / 2
            inside = ov[(mid >= r.start_s) & (mid < r.end_s)]
            k = inside[0] if len(inside) else ov[np.argmin(np.abs(mid - (r.start_s + r.end_s) / 2))]
            said[i], ans[i] = E.sym.iloc[k] in G.VOICED, True
    return said, ans


def probe_rows(who, st, measured, answers) -> list[dict]:
    """Share answering "voiced", split by dictionary letter AND measured closure voicing. An answer that follows the
    mouth moves with the measurement inside each letter class; one that follows the word moves with the letter."""
    rows = []
    for when, (pred, use) in answers.items():
        for letter, lm in (("b d g", st.voiced.to_numpy()), ("p t k", ~st.voiced.to_numpy())):
            for meas, mm in (("periodic closure", measured == 1), ("not periodic", measured == 0)):
                m = use & lm & mm
                spk = pd.Series(pred[m]).groupby(st.speaker.to_numpy()[m]).mean()
                rows.append({"who": who, "when": when, "letter": letter, "closure_measured": meas, "n": int(m.sum()),
                             "says_voiced": pred[m].mean() if m.any() else np.nan,
                             "says_voiced_min_spk": spk.min(), "says_voiced_max_spk": spk.max(),
                             "agrees_with_letter": (pred[m] == (letter == "b d g")).mean() if m.any() else np.nan,
                             "agrees_with_measurement": (pred[m] == (meas == "periodic closure")).mean()
                             if m.any() else np.nan})
    return rows


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--workers", type=int, default=3)
    ap.add_argument("--reuse", action="store_true")
    o = ap.parse_args()
    C = pd.read_parquet(K.CACHE / "clips.parquet")
    C["speaker"] = [K.split_clip(c)[0] for c in C.clip_id]
    C["tfold"] = C.clip_id.map(K.text_fold)
    seg = segments()                                       # also writes the ch / jh releases before workers start
    a = seg[seg.cmu.isin(["ch", "jh"])]
    print("ch/jh releases detected:", a.release_s.notna().sum(), "of", len(a))
    if o.reuse:
        probs = {(t, m): dict(np.load(K.CACHE / f"post_{t}_{m}.npz")) for t in ("gap", "voice") for m in MODELS}
    else:
        probs = train_all(min(o.workers, 3))
    seg6 = seg.drop(columns="release_s").merge(C[["clip_id", "d0", "nd"]], on="clip_id")
    seg6 = seg6.sort_values(["d0", "start_s"]).reset_index(drop=True)
    st = pd.read_parquet(K.RES / "stops.parquet")
    targets = closure_eval(C, seg6, st, probs)
    voicing_eval(C, seg6, st, probs, targets)


if __name__ == "__main__":
    main()
