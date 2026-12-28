"""Was the negative verdict on the live k / p / t classifier due to weak training? Same question and same scoring as 05,
with more negatives, more data and a bigger network.

THIS TEST WAS ADDED AFTER THE FIRST TEST-SPEAKER RESULTS (05) HAD BEEN SEEN. The variants below were fixed before any
of their results were looked at, and the variant used for each test speaker is chosen on the tuning speaker only.

Variants (everything else as 03: Adam 2e-3, batch 1024, at most 12 epochs, patience 2, strict split)
  a   all "hard" negative decisions (b d g ch jh f th dh hh s sh v z) and 30% of the easy ones; hidden 64, 120 ms
  b   a + every other ARCTIC clip of the TRAINING speakers (the text-fold rule applies to them too)
  c   b with hidden 128 and 200 ms of context
  03's mlp ("mlp_05") used 30% hard, 10% easy and the 2,997 decoded clips.
Early stopping, theta and the choice of variant use the tuning speaker's decoded clips; testing uses the test
speaker's decoded clips. Labels of added clips are built from the .lab files by the same rule as 03.
chosen = per test speaker, the variant with the highest k/p/t coverage on the tuning speaker at <= 3.0 false fires
per minute there. The single variants' test results are reported too and are AFTER THE FACT.
stronger_curve.csv gives one theta for all test speakers, also after the fact: coverage at equal test false-fire rate.

Rerun, in order (3 workers):
    .venv/bin/python studies/kp_stops/scripts/07_stream_stronger.py prep
    .venv/bin/python studies/kp_stops/scripts/07_stream_stronger.py train a     (then b, then c)
    .venv/bin/python studies/kp_stops/scripts/07_stream_stronger.py timing
    .venv/bin/python studies/kp_stops/scripts/07_stream_stronger.py eval
Outputs: cache/big_{clips.parquet,rel.npy,y.npy,hard.npy,net_*.npz}, cache/post_big_{a,b,c}.npz,
results/stronger_{train_a,train_b,train_c,timing,thresholds,selection,summary,by_speaker,by_context,false_fires,
ff_by_speaker,latency,latency_common,agreement,paired,curve}.csv. Timing differs between reruns.
"""
from __future__ import annotations

import argparse
import importlib.util
import json
import time
from collections import deque
from multiprocessing import Pool
from pathlib import Path

import kplib as K  # sets one thread before numpy loads
import numpy as np
import pandas as pd
import torch

import nets

VARIANTS = {"a": {"hidden": 64, "nctx": 24, "extra": False},
            "b": {"hidden": 64, "nctx": 24, "extra": True},
            "c": {"hidden": 128, "nctx": 40, "extra": True}}
KEEP_HARD, KEEP_EASY = 1.0, 0.30
HARD = set("bdg") | {"ch", "jh", "f", "th", "dh", "hh", "s", "sh", "v", "z"}   # as in 03


def _load(name, file):
    spec = importlib.util.spec_from_file_location(name, Path(__file__).with_name(file))
    m = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(m)
    return m


# ---------------------------------------------------------------- pieces (tested) ----------------------------------
def patch_rows(m0: int, d: np.ndarray, nctx: int, pad_row: int) -> np.ndarray:
    """Row numbers of the mel frames that make up the input at decisions d of a clip starting at row m0."""
    local = 2 * np.asarray(d)[:, None] - nctx + 1 + np.arange(nctx)
    return np.where(local < 0, pad_row, m0 + local)


def clip_labels(segs: list, nd: int) -> tuple[np.ndarray, np.ndarray]:
    """segs = (start, end, phone). Same rule as 03.labels, for one clip."""
    y, hard = np.full(nd, 3, np.int8), np.zeros(nd, bool)
    ix = lambda t: int(np.clip(np.ceil(t * 100 - 1e-6), 0, nd))
    for s, e, ph in segs:
        if ph in HARD:
            hard[ix(s):ix(e + 0.03)] = True
    for s, e, ph in segs:
        if ph in ("k", "p", "t"):
            y[ix(s - 0.01):ix(e + 0.06)] = -1
    for s, e, ph in segs:
        if ph in ("k", "p", "t"):
            y[ix(s + 0.02):ix(e + 0.03)] = K.CLASSES.index(ph)
    return y, hard


def stream(nctx: int) -> K.Stream:
    """kplib.Stream with a longer mel history."""
    s = K.Stream()
    s.rows = deque([np.full(K.NMEL, K.PAD, dtype=np.float32)] * nctx, maxlen=nctx)
    return s


def train_lazy(R, rows, y, rowsv, yv, n_out, hidden, seed, epochs, lr, batch, patience, dropout=0.2, wd=1e-3):
    """nets.train(balance=False), but each batch's patches are built from mel rows when needed (saves ~8 GB)."""
    g = torch.Generator().manual_seed(seed)
    torch.manual_seed(seed)
    take = lambda rw: R[rw].reshape(len(rw), -1)
    s1 = s2 = 0.0
    for i in range(0, len(rows), 50000):
        a = take(rows[i:i + 50000]).astype(np.float64)
        s1, s2 = s1 + a.sum(0), s2 + (a * a).sum(0)
    mu = (s1 / len(rows)).astype(np.float32)
    sd = (np.sqrt(np.maximum(s2 / len(rows) - (s1 / len(rows)) ** 2, 0)) + 1e-3).astype(np.float32)
    T = lambda rw: torch.from_numpy(((take(rw) - mu) / sd).astype(np.float32))
    yt, yvt = torch.from_numpy(y.astype(np.int64)), torch.from_numpy(yv.astype(np.int64))
    net = torch.nn.Sequential(torch.nn.Dropout(dropout), torch.nn.Linear(len(mu), hidden), torch.nn.ReLU(),
                              torch.nn.Dropout(dropout), torch.nn.Linear(hidden, n_out))
    opt = torch.optim.AdamW(net.parameters(), lr=lr, weight_decay=wd)
    lossf = torch.nn.CrossEntropyLoss()
    Bv = T(rowsv)
    best, keep, bad, used = np.inf, None, 0, 0
    for ep in range(epochs):
        net.train()
        for ix in torch.randperm(len(rows), generator=g).split(batch):
            opt.zero_grad()
            lossf(net(T(rows[ix.numpy()])), yt[ix]).backward()
            opt.step()
        net.eval()
        with torch.no_grad():
            v = float(sum(lossf(net(Bv[i:i + 20000]), yvt[i:i + 20000]) * len(yvt[i:i + 20000])
                          for i in range(0, len(yvt), 20000)) / len(yvt))
        if v < best - 1e-4:
            best, bad, used = v, 0, ep + 1
            keep = [(m.weight.detach().numpy().T.copy(), m.bias.detach().numpy().copy())
                    for m in net if isinstance(m, torch.nn.Linear)]
        else:
            bad += 1
            if bad >= patience:
                break
    return nets.Net(mu, sd, keep), used


def choose(tune_coverage: dict) -> str:
    return max(sorted(tune_coverage), key=lambda v: (tune_coverage[v], -ord(v)))


# ---------------------------------------------------------------- prep ---------------------------------------------
def one_extra(cid):
    from fricatives.arctic import read_lab
    spk, utt = K.split_clip(cid)
    F = K.features(K.read_wav(cid))
    nd = len(F["level"])
    y, h = clip_labels(read_lab(K.common.lab_path(spk, utt)), nd)
    return F["rel"], y, h


def prep():
    old = pd.read_parquet(K.CACHE / "clips.parquet")
    have = set(old.clip_id)
    extra = []
    for s in K.SPEAKERS:
        d = K.ROOT / "data" / "raw" / "arctic" / f"cmu_us_{s}_arctic"
        extra += [f"{s}_{p.stem}" for p in sorted((d / "wav").glob("arctic_*.wav"))
                  if f"{s}_{p.stem}" not in have and (d / "lab" / f"{p.stem}.lab").exists()]
    with Pool(3) as pool:
        out = pool.map(one_extra, extra, chunksize=16)
    seg = pd.read_parquet(K.BUCKETS / "results" / "segments.parquet")
    groups = dict(list(seg.groupby("clip_id")))
    lab = [clip_labels(list(zip(groups[c].start_s, groups[c].end_s, groups[c].cmu)), n)
           for c, n in zip(old.clip_id, old.nd)]
    nm = np.r_[old.nm.values, [len(o[0]) for o in out]]
    nd = np.r_[old.nd.values, [len(o[1]) for o in out]]
    C = pd.DataFrame({"clip_id": list(old.clip_id) + extra, "m0": np.r_[0, nm.cumsum()[:-1]], "nm": nm,
                      "d0": np.r_[0, nd.cumsum()[:-1]], "nd": nd, "extra": [False] * len(old) + [True] * len(extra)})
    C.to_parquet(K.CACHE / "big_clips.parquet")
    pad = np.full((1, K.NMEL), K.PAD, np.float32)
    np.save(K.CACHE / "big_rel.npy", np.concatenate([np.load(K.CACHE / "rel.npy"), *[o[0] for o in out], pad]))
    np.save(K.CACHE / "big_y.npy", np.concatenate([v[0] for v in lab] + [o[1] for o in out]))
    np.save(K.CACHE / "big_hard.npy", np.concatenate([v[1] for v in lab] + [o[2] for o in out]))
    print(C.groupby("extra").agg(clips=("nd", "size"), decisions=("nd", "sum")))


# ---------------------------------------------------------------- training -----------------------------------------
def job(a):
    v, fi, q = a
    t0 = time.time()
    cfg = VARIANTS[v]
    C = pd.read_parquet(K.CACHE / "big_clips.parquet").set_index("clip_id")
    R = np.load(K.CACHE / "big_rel.npy", mmap_mode="r")
    Y, H = np.load(K.CACHE / "big_y.npy", mmap_mode="r"), np.load(K.CACHE / "big_hard.npy", mmap_mode="r")
    pad = len(R) - 1
    f = K.speaker_folds()[fi]
    tr, tu, te = K.split_clips(list(C.index[~C.extra]), f, q)
    if cfg["extra"]:
        tr = tr + K.split_clips(list(C.index[C.extra]), f, q)[0]
    rng = np.random.default_rng(100 * fi + q)

    def sample(clips):
        rows, ys = [], []
        for c in clips:
            m0, nd, d0 = C.m0[c], C.nd[c], C.d0[c]
            y, h = np.asarray(Y[d0:d0 + nd]), np.asarray(H[d0:d0 + nd])
            u = rng.random(nd)
            d = np.where(((y >= 0) & (y < 3)) | ((y == 3) & (u < np.where(h, KEEP_HARD, KEEP_EASY))))[0]
            rows.append(patch_rows(m0, d, cfg["nctx"], pad))
            ys.append(y[d])
        return np.concatenate(rows).astype(np.int32), np.concatenate(ys)

    rows, y = sample(tr)
    rowsv, yv = sample(tu)
    net, ep = train_lazy(R, rows, y, rowsv, yv, 4, hidden=cfg["hidden"], seed=100 * fi + q, epochs=12, batch=1024,
                         lr=2e-3, patience=2)
    post = {c: net.proba(R[patch_rows(C.m0[c], np.arange(C.nd[c]), cfg["nctx"], pad)].reshape(C.nd[c], -1)
                         ).astype(np.float32) for c in tu + te}
    info = {"variant": v, "test": f.test, "tune": f.tune, "text_fold": q, "train_clips": len(tr), "n_train": len(y),
            "share_stop": round(float(np.mean(y < 3)), 4), "best_epoch": ep, "n_params": net.n_params,
            "macs_per_decision": net.macs}
    return info, tu, te, post, net, time.time() - t0


def train(v: str, workers: int):
    C = pd.read_parquet(K.CACHE / "big_clips.parquet")
    C = C[~C.extra].set_index("clip_id")
    P = {k: np.zeros((int(C.nd.sum()), 4), np.float32) for k in ("test", "tune")}
    infos = []
    jobs = [(v, fi, q) for fi in range(7) for q in range(K.N_TEXT)]
    with Pool(workers, maxtasksperchild=1) as pool:
        for info, tu, te, post, net, sec in pool.imap(job, jobs):
            for role, cs in (("tune", tu), ("test", te)):
                for c in cs:
                    P[role][C.d0[c]:C.d0[c] + C.nd[c]] = post[c]
            infos.append(info)
            print(info["test"], info["text_fold"], info["n_train"], info["best_epoch"], f"{sec:.0f} s", flush=True)
            if len(infos) == 1:
                np.savez(K.CACHE / f"big_net_{v}.npz", mu=net.mu, sd=net.sd,
                         **{f"{k}{i}": x for i, wb in enumerate(net.layers) for k, x in zip("wb", wb)})
    np.savez(K.CACHE / f"post_big_{v}.npz", **P)
    pd.DataFrame(infos).to_csv(K.RES / f"stronger_train_{v}.csv", index=False)


# ---------------------------------------------------------------- timing -------------------------------------------
def timing():
    e04 = _load("timing04", "04_timing.py")
    clips = pd.read_parquet(K.CACHE / "clips.parquet").clip_id.values
    waves = [K.read_wav(c) for c in clips[np.sort(np.random.default_rng(0).choice(len(clips), 40, replace=False))]]
    out = []
    for v, cfg in VARIANTS.items():
        z = np.load(K.CACHE / f"big_net_{v}.npz")
        net = nets.Net(z["mu"], z["sd"], [(z["w0"], z["b0"]), (z["w1"], z["b1"])])
        for ms, chunk in ((10, 160), (50, 800)):
            t = []
            for x in waves:
                s = stream(cfg["nctx"])
                for i in range(0, len(x) - chunk + 1, chunk):
                    t0 = time.perf_counter()
                    rows = s.push(x[i:i + chunk])
                    net.proba(np.stack([r[1] for r in rows]))
                    t.append((time.perf_counter() - t0) * 1000)
            out.append({"variant": v, "chunk_ms": ms, "n_params": net.n_params, "macs_per_decision": net.macs,
                        **e04.stats(t), "load_1min": round(__import__("os").getloadavg()[0], 2)})
    pd.DataFrame(out).to_csv(K.RES / "stronger_timing.csv", index=False)
    print(pd.DataFrame(out).to_string())


# ---------------------------------------------------------------- evaluation ---------------------------------------
def save(df, name):
    pd.DataFrame(df).to_csv(K.RES / f"stronger_{name}.csv", index=False, float_format="%.4f", lineterminator="\n")


def evaluate():
    E = _load("eval05", "05_stream_eval.py")
    D = E.Data()
    meta = json.loads((K.ROOT / "data" / "cache" / "generalist_meta.json").read_text())
    R, RF = E.router(D, False, float(np.median(meta["hop_infer_ms"])) / 1000)
    TM = pd.read_csv(K.RES / "stronger_timing.csv").set_index(["variant", "chunk_ms"]).median_ms
    T05 = json.loads((K.RES / "timing.json").read_text())["models"]["mlp"]
    compute = {v: {ms: TM[v, ms] / 1000 for ms in (10, 50)} for v in VARIANTS}
    compute["mlp_05"] = {ms: T05[f"chunk_{ms}ms"]["median_ms"] / 1000 for ms in (10, 50)}
    post = {v: np.load(K.CACHE / f"post_big_{v}.npz") for v in VARIANTS}
    post["mlp_05"] = np.load(K.CACHE / "post_mlp.npz")
    test = {v: z["test"] for v, z in post.items()}
    th, cover = {}, {}
    thr_rows = []
    for v, z in post.items():
        T = z["tune"]
        t = E.tune_theta(D, T)
        th[v] = dict(zip(t.test, t.theta))
        for r in t.itertuples():
            S = D.stops[D.stops.speaker == r.tune]
            M = D.speaker_marks(T, r.tune, r.theta)
            cover[v, r.test] = float((E.match(M["t"], S.g_start.values, S.g_end.values) >= 0).mean())
            thr_rows.append({"model": v, "test": r.test, "tune": r.tune, "theta": r.theta,
                             "tune_false_per_min": r.tune_false_per_min, "tune_coverage": cover[v, r.test]})
    pick = {s: choose({v: cover[v, s] for v in VARIANTS}) for s in K.SPEAKERS}
    test["chosen"] = np.zeros_like(test["a"])
    for s in K.SPEAKERS:
        test["chosen"][D.rows[s]] = test[pick[s]][D.rows[s]]
    th["chosen"] = {s: th[pick[s]][s] for s in K.SPEAKERS}
    # the chosen variants can differ by speaker, so their compute times are averaged (all are far below 1 ms)
    compute["chosen"] = {ms: float(np.mean([compute[pick[s]][ms] for s in K.SPEAKERS])) for ms in (10, 50)}

    summ, spk, ctx, ff, ffs, lat, lats, common, agr, curve = [], [], [], [], [], [], [], [], [], []
    for v in ("mlp_05", *VARIANTS, "chosen"):
        S, F = E.evaluate(D, test[v], th[v])
        for out, rows in zip((summ, spk, ctx), E.score_tables(v, S)):
            out += rows
        for out, rows in zip((ff, ffs), E.ff_tables(D, v, F)):
            out += rows
        for out, rows in zip((lat, lats), E.latency_tables(v, S, compute[v])):
            out += rows
        common += E.latency_common(v, S, R, compute[v])
        agr += E.agreement(v, S, F, R, RF)
        for t in E.GRID[(E.GRID >= 0.6) & (E.GRID <= 0.999)]:
            S2, F2 = E.evaluate(D, test[v], {s: t for s in K.SPEAKERS})
            r = E.score(S2.cmu.values.astype(str), S2.answer.values.astype(str), "k_p_t")
            curve.append({"note": "after the fact on test speakers", "model": v, "theta": t,
                          "false_per_min": (~F2.matched).sum() / sum(D.minutes.values()),
                          "coverage": r["coverage"], "accuracy": r["accuracy"]})
    for name, rows in (("router", (R, RF)),):
        for out, r in zip((summ, spk, ctx), E.score_tables(name, rows[0])):
            out += r
        for out, r in zip((ff, ffs), E.ff_tables(D, name, rows[1])):
            out += r
    note = "test added after the 05 test-speaker results were seen; variant chosen on the tuning speaker"
    sel = [{"test": s, "chosen": pick[s], **{f"tune_coverage_{v}": cover[v, s] for v in VARIANTS}, "note": note}
           for s in K.SPEAKERS]
    status = {"mlp_05": "original 05", "a": "after the fact", "b": "after the fact", "c": "after the fact",
              "chosen": "headline (chosen on tuning speaker)", "router": "router"}
    save(thr_rows, "thresholds")
    save(sel, "selection")
    save(pd.DataFrame(summ).assign(status=lambda d: d.system.map(status)), "summary")
    save(spk, "by_speaker")
    save(ctx, "by_context")
    save(ff, "false_fires")
    save(ffs, "ff_by_speaker")
    save(lat, "latency")
    save(lats, "latency_by_speaker")
    save(common, "latency_common")
    save(agr, "agreement")
    W = pd.DataFrame(spk).query("task == 'k_p_t'").set_index(["system", "speaker"])
    save([{"comparison": "chosen minus mlp_05", "metric": m, **{s: W.loc["chosen", s][m] - W.loc["mlp_05", s][m]
          for s in K.SPEAKERS}} for m in ("coverage", "accuracy", "correct_per_100", "wrong_per_100")], "paired")
    save(curve, "curve")


if __name__ == "__main__":
    ap = argparse.ArgumentParser()
    ap.add_argument("step", choices=["prep", "train", "timing", "eval"])
    ap.add_argument("variant", nargs="?", choices=list(VARIANTS))
    ap.add_argument("--workers", type=int, default=3)
    o = ap.parse_args()
    {"prep": prep, "timing": timing, "eval": evaluate, "train": lambda: train(o.variant, o.workers)}[o.step]()
