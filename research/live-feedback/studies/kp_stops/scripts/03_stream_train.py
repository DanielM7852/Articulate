"""Train the live k / p / t / other models and save their probabilities for every decision of every clip.

Each decision (every 10 ms) sees only the last 120 ms. Target: k, p or t from 20 ms after the labeled start to 30 ms
after the labeled end; 'other' elsewhere; decisions within 30 ms outside those limits are ignored in training because
the automatic labels are a frame or two off. The model is not told where the release is. Its probability rises when
it has heard enough, and stays low when it hasn't.

Splits: strict (kplib.split_clips). Test speaker and test sentences are unseen; early stopping uses the tuning speaker.
Rerun, one command per model; they are independent and can run at the same time:
    .venv/bin/python studies/kp_stops/scripts/03_stream_train.py lr      (logistic regression)
    .venv/bin/python studies/kp_stops/scripts/03_stream_train.py mlp     (one hidden layer of 64)
    .venv/bin/python studies/kp_stops/scripts/03_stream_train.py mlp_eq  (mlp + running per-band average removed)
Options: --workers N (default 8), --folds N (first N of the 28 only; prints timing, saves nothing)

Outputs: cache/post_<model>.npz with 'test' and 'tune' probabilities; results/stream_train_<model>.csv
"""
import argparse
import time
from multiprocessing import Pool

import numpy as np
import pandas as pd
from scipy.signal import lfilter

import kplib as K
import nets

HARD = set("bdg") | {"ch", "jh", "f", "th", "dh", "hh", "s", "sh", "v", "z"}   # sounds most like a stop release: keep more
KEEP_HARD, KEEP_EASY = 0.30, 0.10
TAU_S, PRIOR_FRAMES = 5.0, 200.0
DECAY = float(np.exp(-0.005 / TAU_S))


def labels(clips: pd.DataFrame) -> tuple[np.ndarray, np.ndarray]:
    seg = pd.read_parquet(K.BUCKETS / "results" / "segments.parquet")
    n = int(clips.nd.sum())
    y, hard = np.full(n, 3, np.int8), np.zeros(n, bool)
    d0 = clips.set_index("clip_id")
    a = d0.d0.loc[seg.clip_id].values
    nd = d0.nd.loc[seg.clip_id].values
    ix = lambda t: a + np.clip(np.ceil(t * 100 - 1e-6).astype(int), 0, nd)
    s, e = seg.start_s.values, seg.end_s.values
    for lo, hi in zip(*(ix(v)[seg.cmu.isin(HARD).values] for v in (s, e + 0.03))):
        hard[lo:hi] = True
    m = seg.cmu.isin(list("kpt")).values
    for lo, hi in zip(ix(s - 0.01)[m], ix(e + 0.06)[m]):
        y[lo:hi] = -1
    for lo, hi, c in zip(ix(s + 0.02)[m], ix(e + 0.03)[m], seg.cmu.values[m]):
        y[lo:hi] = K.CLASSES.index(c)
    return y, hard


def running_mean_parts(rel, level_ok):
    """Causal exponential average of each band over frames loud enough to be speech."""
    w = level_ok.astype(float)
    return lfilter([1.0], [1, -DECAY], rel * w[:, None], axis=0), lfilter([1.0], [1, -DECAY], w)


class Data:
    def __init__(self, eq: bool):
        self.clips = pd.read_parquet(K.CACHE / "clips.parquet")
        self.rel = np.load(K.CACHE / "rel.npy", mmap_mode="r")
        self.per = np.load(K.CACHE / "per_decision.npy", mmap_mode="r")
        self.y, self.hard = labels(self.clips)
        self.row = {c: i for i, c in enumerate(self.clips.clip_id)}
        self.eq = eq

    def rel_of(self, c, prior):
        r = self.clips.iloc[self.row[c]]
        R = self.rel[r.m0:r.m0 + r.nm]
        if not self.eq:
            return R
        p = self.per[r.d0:r.d0 + r.nd]
        ok = (p[:, 0] > p[:, 1] - 30)[np.minimum(np.arange(r.nm) // 2, r.nd - 1)]
        N, D = running_mean_parts(R, ok)
        g = PRIOR_FRAMES * DECAY ** np.arange(1, r.nm + 1)
        return (R - (N + g[:, None] * prior) / (D + g)[:, None]).astype(np.float32)

    def prior(self, clips):
        """Average speech spectrum of the TRAINING speakers: what the running average starts from."""
        if not self.eq:
            return None
        s, n = np.zeros(K.NMEL), 0
        for c in clips[::5]:
            r = self.clips.iloc[self.row[c]]
            p = self.per[r.d0:r.d0 + r.nd]
            ok = (p[:, 0] > p[:, 1] - 30)[np.minimum(np.arange(r.nm) // 2, r.nd - 1)]
            s, n = s + self.rel[r.m0:r.m0 + r.nm][ok].sum(0), n + ok.sum()
        return s / n

    def sample(self, clips, prior, rng):
        X, Y = [], []
        for c in clips:
            r = self.clips.iloc[self.row[c]]
            y, h = self.y[r.d0:r.d0 + r.nd], self.hard[r.d0:r.d0 + r.nd]
            u = rng.random(len(y))
            d = np.where(((y >= 0) & (y < 3)) | ((y == 3) & (u < np.where(h, KEEP_HARD, KEEP_EASY))))[0]
            X.append(K.patches(self.rel_of(c, prior), d))
            Y.append(y[d])
        return np.concatenate(X), np.concatenate(Y)


def job(a):
    name, fi, q = a
    t0 = time.time()
    D = _D.setdefault(name, None) or _D.__setitem__(name, Data(name == "mlp_eq")) or _D[name]
    f = K.speaker_folds()[fi]
    tr, tu, te = K.split_clips(list(D.clips.clip_id), f, q)
    pr = D.prior(tr)
    rng = np.random.default_rng(100 * fi + q)
    X, y = D.sample(tr, pr, rng)
    Xv, yv = D.sample(tu, pr, rng)
    net, ep = nets.train(X, y, Xv, yv, 4, hidden=0 if name == "lr" else 64, seed=100 * fi + q, epochs=12, batch=1024,
                         lr=2e-3, patience=2, balance=False)
    post = {c: net.proba(K.patches(D.rel_of(c, pr), np.arange(D.clips.nd.iloc[D.row[c]]))).astype(np.float32)
            for c in tu + te}
    info = {"model": name, "test": f.test, "tune": f.tune, "text_fold": q, "n_train": len(y), "best_epoch": ep,
            "n_params": net.n_params, "macs_per_decision": net.macs}
    return info, tu, te, post, net, time.time() - t0


_D: dict = {}

if __name__ == "__main__":
    ap = argparse.ArgumentParser()
    ap.add_argument("model", choices=["lr", "mlp", "mlp_eq"])
    ap.add_argument("--workers", type=int, default=8)
    ap.add_argument("--folds", type=int, default=28)
    o = ap.parse_args()
    clips = pd.read_parquet(K.CACHE / "clips.parquet").set_index("clip_id")
    P = {k: np.zeros((int(clips.nd.sum()), 4), np.float32) for k in ("test", "tune")}
    jobs = [(o.model, fi, q) for fi in range(7) for q in range(K.N_TEXT)][:o.folds]
    infos = []
    with Pool(o.workers) as pool:
        for info, tu, te, post, net, sec in pool.imap(job, jobs):
            for role, cs in (("tune", tu), ("test", te)):
                for c in cs:
                    P[role][clips.d0[c]:clips.d0[c] + clips.nd[c]] = post[c]
            infos.append(info)
            if o.folds < 28:
                print(info, f"{sec:.1f} s")
            elif len(infos) == 1:                    # one example network, for the timing script
                np.savez(K.CACHE / f"net_{o.model}.npz", mu=net.mu, sd=net.sd,
                         **{f"{k}{i}": v for i, wb in enumerate(net.layers) for k, v in zip("wb", wb)})
    if o.folds == 28:
        np.savez(K.CACHE / f"post_{o.model}.npz", **P)
        T = pd.DataFrame(infos)
        T.to_csv(K.RES / f"stream_train_{o.model}.csv", index=False)
        print(T.groupby("model").agg({"n_train": "median", "best_epoch": ["min", "median", "max"], "n_params": "first"}))
