"""Prompted case: the exercise says which word is coming, so a stop is known to be due and the system only has to say
WHICH of k / p / t it heard. How accurate and how fast is that, and what does it cost to abstain when unsure?

Releases (ARCTIC labels none, so both are ESTIMATES)
  detector   kplib.find_release: the LARGEST qualifying rise inside the labeled stop. OPTIMISTIC: it is told where the
             stop ends and looks at all of it before choosing, which a live system cannot do.
  causal     the FIRST rise >= 6 dB in 20 ms on a noise-dominated frame after the labeled start, decided using only
             audio up to the end of that frame; features are re-extracted there. Still optimistic in two ways: the
             search starts at the labeled start (a prompt does not give that), and it gives up 30 ms after the labeled
             end.
  A stop with no release counts as an abstention.
Models     centroid, LR mel, MLP mel with 02's fit functions, strict split. 09 retrains them: the tuning speaker's
           scores in place_predictions.parquet come from the fold where that speaker was the TEST speaker, whose model
           was trained partly on the current test speaker, so a cut-off chosen on them would leak. Here the tuning
           speaker is scored by the same fold model as the test speaker (trained on neither). That model used the
           tuning speaker for regularization / early stopping, so tuning scores are slightly optimistic.
Abstain    margin = top minus second softmax probability among the task's letters. Per test speaker, model, look-ahead
           and task: the cut-off giving the most answers on the TUNING speaker's released stops with >= 95% correct.
Latency    kplib.arrival(max(release + look, moment the release was detected), chunk) + compute - labeled start.
           For 'detector' the moment of detection is ignored (part of its optimism). Capture and paint excluded.
Router     the same stops, as matched in 05: published (first decode, best case) and estimated commit.
Confusion  true letter against shown letter, forced and with abstention.
All look-aheads are reported; none was chosen by looking at test results.

Rerun: .venv/bin/python studies/kp_stops/scripts/09_prompted.py --workers 3       (about 10 minutes)
Outputs: results/prompted_{forced,abstain,abstain_by_speaker,by_context,cutoffs,latency,confusion,release,check,
compute}.csv. prompted_compute.csv is a timing: it is measured only if missing (delete it to measure again).
"""
from __future__ import annotations

import argparse
import importlib
import json
import time
from multiprocessing import Pool

import kplib as K  # sets one thread before numpy loads
import numpy as np
import pandas as pd


# imported by name (not by path) so that worker processes can unpickle their functions
P2 = importlib.import_module("02_place_at_release")
E = importlib.import_module("05_stream_eval")
MODELS = ("centroid", "LR mel", "MLP mel")
RELEASES = ("detector", "causal")
LOOK = P2.LOOK
LETTERS = np.array(["k", "p", "t"])
TARGET = 0.95


# ---------------------------------------------------------------- pieces (tested) ----------------------------------
def causal_release(x: np.ndarray, start_s: float, end_s: float, rise_db: float = 6.0, share: float = 0.3):
    """(estimated release, moment it was detected) or (None, None). Frames are kplib.find_release's frames, visited in
    order; the first that qualifies wins, and the 1 ms sharpening reads nothing after that frame's last sample."""
    a = max(0, int(start_s * K.SR) - 1200)
    fr, t = K.common.frames(x[a: int((end_s + 0.03) * K.SR) + K.LWIN])
    if len(t) < 3:
        return None, None
    t = t + a / K.SR
    spec = np.abs(np.fft.rfft(fr * np.hanning(K.LWIN), n=K.common.NFFT, axis=1)) ** 2
    eb = spec[:, K._BAND].sum(1)
    hd = 10 * np.log10(eb + 1e-12)
    hiss = eb / (spec[:, K.common.FREQ >= 50].sum(1) + 1e-12)
    rise = np.full(len(t), -np.inf)
    rise[2:] = hd[2:] - hd[:-2]
    ok = (t >= start_s) & (t < end_s + 0.03) & (hiss >= share) & (rise >= rise_db)
    w, f = np.hanning(80), np.fft.rfftfreq(128, 1 / K.SR)
    power = lambda s: np.abs(np.fft.rfft(x[s[:, None] + np.arange(80)] * w, n=128, axis=1)) ** 2
    e = lambda s: 10 * np.log10(power(s)[:, f >= 1000].sum(1) + 1e-9)
    for j in np.flatnonzero(ok):
        seen = a + K.LWIN + j * K.HOP                        # one past the frame's last sample
        c = np.arange(int((t[j] - 0.03) * K.SR), seen - 80 + 1, 16)
        c = c[(c >= 80) & (c + 80 <= len(x))]
        if len(c):
            return float(c[np.argmax(e(c) - e(c - 80))] / K.SR), float(seen / K.SR)
    return None, None


def answer_and_margin(z: np.ndarray, task: str) -> tuple[np.ndarray, np.ndarray]:
    cols = [list(LETTERS).index(c) for c in E.TASKS[task]]
    v = z[:, cols] - z[:, cols].max(1, keepdims=True)
    p = np.exp(v) / np.exp(v).sum(1, keepdims=True)
    top = np.sort(p, axis=1)
    return LETTERS[cols][p.argmax(1)], top[:, -1] - top[:, -2]


def cutoff(margin: np.ndarray, correct: np.ndarray, target: float = TARGET) -> float:
    order = np.argsort(-margin, kind="stable")
    m, acc = margin[order], np.cumsum(correct[order]) / np.arange(1, len(order) + 1)
    end_of_tie = np.r_[m[:-1] != m[1:], True]
    good = np.flatnonzero(end_of_tie & (acc >= target - 1e-12))
    return float(m[good[-1]]) if len(good) else np.inf


def fold_rows(spk: np.ndarray, txt: np.ndarray, f: K.Fold, q: int):
    return (np.flatnonzero(np.isin(spk, f.train) & (txt != q)), np.flatnonzero((spk == f.tune) & (txt == q)),
            np.flatnonzero((spk == f.test) & (txt == q)))


# ---------------------------------------------------------------- features and models ------------------------------
def extract_causal(args):
    cid, spans = args
    x = K.read_wav(cid)
    rel = [causal_release(x, s, e) for s, e in spans]
    X = P2.extract((cid, [r for r, _ in rel if r is not None]))
    return rel, X


G = {}


def init(g):
    G.update(g)


def job(a):
    """Fit one (release kind, model, look-ahead) on all strict folds: scores of test stops and of tuning stops."""
    kind, model, li = a
    d = G[kind]
    y = d["y"]
    zte, ztu = np.full((len(y), 3), np.nan), np.full((len(y), 3), np.nan)
    for f in K.speaker_folds():
        for q in range(K.N_TEXT):
            tr, tu, te = fold_rows(d["spk"], d["txt"], f, q)
            s = P2.fit(model, d["S"][li], d["M"][li], y, tr, tu)
            zte[te], ztu[tu] = s(te), s(tu)
    return a, zte, ztu


def measure_compute(g) -> pd.DataFrame:
    """One thread: features from the audio plus the score, for one stop."""
    d = g["detector"]
    f = K.speaker_folds()[0]
    tr, tu, te = fold_rows(d["spk"], d["txt"], f, 0)
    pick = te[:60]
    rows = []
    for li, L in enumerate(LOOK):
        for model in MODELS:
            s = P2.fit(model, d["S"][li], d["M"][li], d["y"], tr, tu)
            ms = []
            for i in pick:
                x = K.read_wav(d["clip"][i])
                t0 = time.perf_counter()
                if model == "centroid":
                    K.shape_features(x, d["rel"][i], L)
                else:
                    K.anchored_patch(x, d["rel"][i], L)
                s(np.array([i]))
                ms.append((time.perf_counter() - t0) * 1000)
            rows.append({"model": model, "look_ms": round(1000 * L), "median_ms": round(float(np.median(ms)), 3),
                         "p95_ms": round(float(np.percentile(ms, 95)), 3)})
    return pd.DataFrame(rows)


def save(df, name):
    pd.DataFrame(df).to_csv(K.RES / f"prompted_{name}.csv", index=False, float_format="%.4f", lineterminator="\n")


# ---------------------------------------------------------------- tables -------------------------------------------
def over_speakers(vals, worst=min):
    v = [x for x in vals if np.isfinite(x)]
    return (np.median(v), worst(v)) if v else (np.nan, np.nan)


def main(workers: int):
    D = E.Data()
    st = D.stops.sort_values(["clip_id", "i"]).reset_index(drop=True)
    by = [(c, list(zip(g.start_s, g.end_s))) for c, g in st.groupby("clip_id", sort=False)]
    by_rel = [(c, g.release_s.dropna().tolist()) for c, g in st.groupby("clip_id", sort=False)]
    with Pool(workers) as pool:
        det = [r for rr in pool.map(P2.extract, by_rel, chunksize=16) for r in rr]
        cau = pool.map(extract_causal, by, chunksize=16)
    crel = np.array([r[0] if r[0] is not None else np.nan for o in cau for r in o[0]])
    seen = np.array([r[1] if r[1] is not None else np.nan for o in cau for r in o[0]])
    releases = {"detector": (st.release_s.values.astype(float), st.release_s.values.astype(float), det),
                "causal": (crel, seen, [r for o in cau for r in o[1]])}
    g = {}
    for kind, (rel, _, X) in releases.items():
        has = np.flatnonzero(np.isfinite(rel))
        s = st.iloc[has]
        g[kind] = {"S": [np.stack([r[0][i] for r in X]) for i in range(len(LOOK))],
                   "M": [np.stack([r[1][i] for r in X]) for i in range(len(LOOK))],
                   "y": s.cmu.map(P2.Y).values, "spk": s.speaker.values.astype(str), "txt": s.text_fold.values,
                   "clip": s.clip_id.values.astype(str), "rel": rel[has], "has": has}

    jobs = [(k, m, li) for k in RELEASES for m in MODELS for li in range(len(LOOK))]
    with Pool(workers, initializer=init, initargs=(g,)) as pool:
        res = pool.map(job, jobs, chunksize=1)
    Z = {}
    for (kind, model, li), zte, ztu in res:
        def full(z, has=g[kind]["has"]):
            out = np.full((len(st), 3), np.nan)
            out[has] = z
            return out

        Z[kind, model, round(1000 * LOOK[li])] = (full(zte), full(ztu))

    path = K.RES / "prompted_compute.csv"
    if not path.exists():
        measure_compute(g).to_csv(path, index=False)
    comp = pd.read_csv(path).set_index(["model", "look_ms"]).median_ms / 1000

    # the retrained detector-release models must reproduce 02's strict-split predictions
    old = pd.read_parquet(K.RES / "place_predictions.parquet")
    check = []
    for model in MODELS:
        for L in LOOK:
            ms = round(1000 * L)
            o = old[(old.model == model) & (old.look_ms == ms)].set_index(["clip_id", "i"])
            z = Z["detector", model, ms][0]
            has = g["detector"]["has"]
            want = o.loc[list(zip(st.clip_id.values[has], st.i.values[has])), ["z_k", "z_p", "z_t"]].values
            same = z[has].argmax(1) == want.argmax(1)
            check.append({"model": model, "look_ms": ms, "n": len(has), "same_answer_share": same.mean(),
                          "max_abs_score_difference": np.abs(z[has] - want).max()})
    save(check, "check")

    meta = json.loads((K.ROOT / "data" / "cache" / "generalist_meta.json").read_text())
    R, _ = E.router(D, False, float(np.median(meta["hop_infer_ms"])) / 1000)
    R = R.set_index(["clip_id", "i"]).loc[list(zip(st.clip_id, st.i))].reset_index()

    lab, spk = st.cmu.values.astype(str), st.speaker.values.astype(str)
    ctx, start = st.context.values.astype(str), st.start_s.values
    forced, abst, abst_spk, byctx, cuts, conf, lat = [], [], [], [], [], [], []

    # releases: how often found, and how far the causal one is from the detector's
    rows = []
    d_rel = releases["detector"][0]
    for c in ("kpt", "k", "p", "t"):
        m = np.isin(lab, list(c))
        both = m & np.isfinite(d_rel) & np.isfinite(crel)
        diff = 1000 * (crel - d_rel)[both]
        rows.append({"label": c, "n": int(m.sum()), "detector_found": np.isfinite(d_rel[m]).mean(),
                     "causal_found": np.isfinite(crel[m]).mean(), "both": int(both.sum()),
                     "within_5ms": (np.abs(diff) <= 5).mean(), "causal_more_than_10ms_early": (diff < -10).mean(),
                     "causal_more_than_10ms_late": (diff > 10).mean(), "median_difference_ms": np.median(diff),
                     "detected_after_release_median_ms": np.median(1000 * (seen - crel)[m & np.isfinite(crel)]),
                     "release_after_start_median_ms_detector": np.nanmedian(1000 * (d_rel - start)[m]),
                     "release_after_start_median_ms_causal": np.nanmedian(1000 * (crel - start)[m])})
    save(rows, "release")

    for (kind, model, look), (zte, ztu) in Z.items():
        rel, det_at, _ = releases[kind]
        has = np.isfinite(rel)
        key = {"release": kind, "model": model, "look_ms": look}
        ready = rel + look / 1000 if kind == "detector" else np.maximum(det_at, rel + look / 1000)
        delay = {ms: 1000 * (K.arrival(ready, ms / 1000) + comp[model, look] - start) for ms in (10, 50)}
        for task, letters in E.TASKS.items():
            inT = np.isin(lab, letters)
            ans_te, mar_te = answer_and_margin(np.nan_to_num(zte), task)
            ans_tu, mar_tu = answer_and_margin(np.nan_to_num(ztu), task)
            forced_ans = np.where(has, ans_te, "")
            cut = np.full(len(st), np.inf)
            for f in K.speaker_folds():
                t = inT & has & (spk == f.tune)
                c = cutoff(mar_tu[t], ans_tu[t] == lab[t])
                cut[spk == f.test] = c
                cuts.append({**key, "task": task, "test": f.test, "tune": f.tune, "cutoff": c,
                             "tune_coverage_released": (mar_tu[t] >= c).mean()})
            abst_ans = np.where(has & (mar_te >= cut), ans_te, "")

            # forced choice on released stops
            per = [E.score(lab[has & (spk == s)], forced_ans[has & (spk == s)], task) for s in K.SPEAKERS]
            r = E.score(lab[has], forced_ans[has], task)
            forced.append({**key, "task": task, "n_released": r["n"], "accuracy": r["accuracy"],
                           "bal_accuracy": r["bal_accuracy"],
                           **dict(zip(("accuracy_spk_median", "accuracy_spk_worst"),
                                      over_speakers([p["accuracy"] for p in per]))),
                           **dict(zip(("bal_accuracy_spk_median", "bal_accuracy_spk_worst"),
                                      over_speakers([p["bal_accuracy"] for p in per])))})

            def row(m):
                a, q = E.score(lab[m], abst_ans[m], task), E.score(lab[m & has], abst_ans[m & has], task)
                answered = int(round(a["coverage"] * a["n"])) if a["n"] else 0
                return {"n_all": a["n"], "n_released": q["n"], "n_answered": answered,
                        "coverage_all": a["coverage"], "coverage_released": q["coverage"], "accuracy": a["accuracy"],
                        "bal_accuracy": a["bal_accuracy"], "correct_per_100_all": a["correct_per_100"],
                        "wrong_per_100_all": a["wrong_per_100"], "wrong_per_100_released": q["wrong_per_100"]}

            def with_speakers(m):
                per = {s: row(m & (spk == s)) for s in K.SPEAKERS}
                out = row(m)
                for c, worst in (("coverage_all", min), ("coverage_released", min), ("accuracy", min),
                                 ("wrong_per_100_all", max)):
                    out[f"{c}_spk_median"], out[f"{c}_spk_worst"] = over_speakers([v[c] for v in per.values()], worst)
                out["speakers_with_answers"] = sum(v["n_answered"] > 0 for v in per.values())
                return out, per

            out, per = with_speakers(np.ones(len(st), bool))
            answered = inT & (abst_ans == lab)
            for ms in (10, 50):
                v = E.dist(delay[ms][answered])
                out.update({f"latency_median_ms_chunk{ms}": v["median_ms"], f"latency_p90_ms_chunk{ms}": v["p90_ms"]})
            abst.append({**key, "task": task, **out})
            abst_spk += [{**key, "task": task, "speaker": s, **v} for s, v in per.items()]
            for c in sorted(set(ctx)):
                byctx.append({**key, "task": task, "context": c, **with_speakers(ctx == c)[0]})

            # latency next to the router on the same stops: released and marked correctly by the router
            same = inT & has & (R.answer.values == lab) & np.isfinite(R.delay_published_s.values)
            for ms in (10, 50):
                c_, p_, m_ = (E.dist(delay[ms][same]), E.dist(1000 * R.delay_published_s.values[same]),
                              E.dist(1000 * R.delay_commit_s.values[same]))
                lat.append({**key, "task": task, "chunk_ms": ms, "n": c_["n"], "classifier_median_ms": c_["median_ms"],
                            "classifier_p90_ms": c_["p90_ms"], "router_published_median_ms": p_["median_ms"],
                            "router_published_p90_ms": p_["p90_ms"], "router_commit_median_ms": m_["median_ms"],
                            "router_commit_p90_ms": m_["p90_ms"],
                            "compute_ms": 1000 * comp[model, look]})

            if task == "k_p_t":
                for mode, ans in (("forced", forced_ans), ("abstain", abst_ans)):
                    for s in ("all", *K.SPEAKERS):
                        for true in LETTERS:
                            m = has & (lab == true) & (True if s == "all" else spk == s)
                            for shown in (*LETTERS, ""):
                                k = int((ans[m] == shown).sum())
                                conf.append({**key, "mode": mode, "speaker": s, "true": true,
                                             "shown": shown or "none", "count": k, "of_released": int(m.sum()),
                                             "share": k / m.sum() if m.sum() else np.nan})
    save(forced, "forced")
    save(abst, "abstain")
    save(abst_spk, "abstain_by_speaker")
    save(byctx, "by_context")
    save(cuts, "cutoffs")
    save(lat, "latency")
    save(conf, "confusion")


if __name__ == "__main__":
    ap = argparse.ArgumentParser()
    ap.add_argument("--workers", type=int, default=3)
    main(ap.parse_args().workers)
