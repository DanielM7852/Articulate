"""Can cheap causal rules show "stop closure now" and "voice on / off" sooner than the router, reliably enough to show?
Rerun: .venv/bin/python studies/kp_stops/scripts/06_gap_voicing.py      (one process, under a minute)

Inputs (read only): cache/per_decision.npy, cache/clips.parquet, results/stops.parquet,
  ../phonetic_buckets/results/segments.parquet, data/cache/generalist_phones.parquet, generalist_frames.parquet,
  generalist_meta.json. No trained models. No audio is read.

Definitions
  decision d    the moment T = d * 10 ms; level and periodicity use the 25 ms of audio before T.
  gap fire      the level has been >= D dB below the running reference for n decisions in a row. The marker then stays
                on until 3 decisions in a row are back above that line.
  detected      a new fire between 40 ms before the labeled start and the labeled end. A stop takes its first one.
                A fire in the 40 ms before the start can have gone off again before the stop begins, so read it
                with "shown", fired_before_start and fired_inside_label.
  shown         the marker is on at some decision inside the label, even if it came on earlier (s -> p, pause).
  false gap     a fire inside a labeled vowel, nasal, approximant or fricative that is not within that matching window
                of any p t k b d g ch jh. Rates are per minute of those four kinds of sound.
  voiced        periodicity >= a threshold. b d g count as voiced and p t k as voiceless BY DICTIONARY LABEL. English
                /b d g/ are often devoiced, so a mismatch is not a speaker error.
  release       ESTIMATED by kplib.find_release. ARCTIC has no release labels, and detection differs by stop.

Choosing settings (strict split: the test speaker and the test sentences are unseen; 5 training speakers per fold)
  gap "budget"    the (D, n) that detects most p t k b d g on training speakers with <= 3.0 false gaps per minute
                  (the budget fixed in advance for this study).
  gap "balanced"  the (D, n) with the largest (share of stops detected - share of other sounds with a false gap).
  voicing         one threshold fitted on the training speakers' closure decisions (25 ms after the start up to the
                  estimated release or the end). Also reported: a threshold fitted separately for each time t.
  The tuning speaker is not used.

Router comparison (cached decodes, mode live)
  provisional  screen time of the first decode containing the emission's first 20 ms (the published 192-194 ms
               definition; a best case).
  committed    ESTIMATE: first decode whose window end is >= phone end + 300 ms (decodes every 100 ms from 500 ms),
               plus the median cached inference time.

Outputs: results/gap_choices.csv, gap_detection.csv, gap_by_speaker.csv, gap_by_context.csv, gap_false.csv,
  gap_tradeoff.csv, gap_pause.csv, gap_pause_wait.csv, gap_router.csv, voicing_thresholds.csv, voicing_curve.csv,
  voicing_by_speaker.csv, voicing_by_context.csv, voicing_after_release.csv, voicing_leak.csv,
  voicing_window_leak.csv, voicing_router.csv
"""
import json

import numpy as np
import pandas as pd

import kplib as K

STOPS6 = list("ptkbdg")
SOUNDS = STOPS6 + ["ch", "jh"]
VOICED = {"b", "d", "g"}
OTHER_BUCKETS = ["vowel", "nasal", "approximant", "fricative"]
EARLY = 0.04
REARM = 3
D_GRID = np.arange(8, 57, 2)
N_GRID = np.arange(1, 11)
BUDGET = 3.0
CHUNKS = (0.010, 0.050)
T_MS = np.arange(10, 151, 10)
POST_MS = np.arange(0, 101, 10)
TH_GRID = np.round(np.arange(0.05, 1.0001, 0.01), 2)


# ---------------------------------------------------------------- pieces (tested) ----------------------------------
def _run_length(on: np.ndarray, starts: np.ndarray) -> np.ndarray:
    """Length of the current run of True ending at each position; runs never cross a clip start."""
    i = np.arange(len(on))
    brk = np.where(on, -1, i)
    cs = starts[on[starts]]
    brk[cs] = cs - 1
    return i - np.maximum.accumulate(brk)


def gap_fires(drop: np.ndarray, starts: np.ndarray, D: float, n: int) -> tuple[np.ndarray, np.ndarray]:
    """(positions where the gap marker comes on, marker state at every position). starts = first position of clips."""
    on = drop >= D
    arm = _run_length(on, starts) == n
    disarm = _run_length(~on, starts) == REARM
    ev = np.zeros(len(drop), np.int8)
    ev[disarm] = -1
    ev[starts] = -1
    ev[arm] = 1
    pos = np.flatnonzero(ev)
    kind = ev[pos]
    prev = np.r_[-1, kind[:-1]]
    prev[np.isin(pos, starts)] = -1                      # a clip start switches the marker off
    fire = pos[(kind == 1) & (prev != 1)]
    last = np.maximum.accumulate(np.where(ev != 0, np.arange(len(ev)), 0))
    return fire, ev[last] == 1


def first_fire(fire_t: np.ndarray, start: float, end: float) -> float:
    i = np.searchsorted(fire_t, start - EARLY - 1e-9)
    return float(fire_t[i]) if i < len(fire_t) and fire_t[i] <= end + 1e-9 else float("nan")


def decision_at(start_s: np.ndarray, after_s: float) -> np.ndarray:
    """The last decision whose audio ends at or before start + after."""
    return np.floor((np.asarray(start_s) + after_s) * K.SR / K.HOP + 1e-6).astype(int)


def fit_threshold(x: np.ndarray, voiced: np.ndarray) -> float:
    """Threshold on TH_GRID with the best balanced accuracy for 'voiced if x >= threshold' (middle of any tie)."""
    v, u = np.sort(x[voiced]), np.sort(x[~voiced])
    score = (1 - np.searchsorted(v, TH_GRID) / len(v)) + np.searchsorted(u, TH_GRID) / len(u)
    best = np.flatnonzero(score >= score.max() - 1e-12)
    return float(TH_GRID[best[len(best) // 2]])


def commit_window_end(phone_end_s: np.ndarray) -> np.ndarray:
    k = np.ceil((np.asarray(phone_end_s) + 0.3 - 0.5) / 0.1 - 1e-6)
    return np.round(0.5 + 0.1 * np.maximum(k, 0), 6)


# ---------------------------------------------------------------- helpers ------------------------------------------
def med_worst(s: pd.Series, worst=min) -> tuple:
    s = s.dropna()
    return (round(float(s.median()), 3), round(float(worst(s)), 3)) if len(s) else (np.nan, np.nan)


def save(df: pd.DataFrame, name: str) -> pd.DataFrame:
    df.to_csv(K.RES / name, index=False, float_format="%.4f")
    print(f"\n=== {name}\n{df.to_string(index=False, max_rows=80)}")
    return df


def ms(x, q=0.5):
    x = pd.Series(x).dropna()
    return round(1000 * float(x.quantile(q))) if len(x) else np.nan


# ---------------------------------------------------------------- data ----------------------------------------------
def load():
    pdx = np.load(K.CACHE / "per_decision.npy").astype(np.float64)
    C = pd.read_parquet(K.CACHE / "clips.parquet")
    seg = pd.read_parquet(K.BUCKETS / "results" / "segments.parquet")
    st = pd.read_parquet(K.RES / "stops.parquet")
    C["speaker"] = [K.split_clip(c)[0] for c in C.clip_id]
    C["tfold"] = C.clip_id.map(K.text_fold)
    seg = seg.merge(C[["clip_id", "d0", "nd"]], on="clip_id").sort_values(["d0", "start_s"]).reset_index(drop=True)
    return pdx, C, seg, st


def clip_masks(C: pd.DataFrame, f: K.Fold, q: int) -> tuple[np.ndarray, np.ndarray]:
    train = (C.speaker.isin(f.train) & (C.tfold != q)).to_numpy()
    test = ((C.speaker == f.test) & (C.tfold == q)).to_numpy()
    return train, test


# ---------------------------------------------------------------- gap -----------------------------------------------
class Gap:
    def __init__(self, pdx, C, seg):
        self.C, self.seg = C, seg
        self.drop = pdx[:, 1] - pdx[:, 0]
        self.starts = C.d0.to_numpy()
        self.N = len(self.drop)
        self.clip_of = np.repeat(np.arange(len(C)), C.nd)
        self.local_t = (np.arange(self.N) - self.starts[self.clip_of]) * K.HOP / K.SR
        # label under each decision (segment with start < T <= end), and the stop matching windows
        self.seg_of = np.full(self.N, -1)
        self.match_zone = np.zeros(self.N, bool)
        for i, r in enumerate(seg.itertuples()):
            a, b = r.d0 + int(np.floor(r.start_s * 100 + 1e-6)) + 1, r.d0 + int(np.floor(r.end_s * 100 + 1e-6))
            self.seg_of[a: min(b, r.d0 + r.nd - 1) + 1] = i
            if r.cmu in SOUNDS:
                lo = r.d0 + max(0, int(np.ceil((r.start_s - EARLY) * 100 - 1e-6)))
                self.match_zone[lo: min(b, r.d0 + r.nd - 1) + 1] = True
        bucket = seg.bucket.to_numpy().astype(object)
        self.other_dec = (self.seg_of >= 0) & np.isin(bucket, OTHER_BUCKETS)[self.seg_of]
        self.T = seg[seg.cmu.isin(SOUNDS)].reset_index()          # targets; column "index" = row in seg
        ci = {c: i for i, c in enumerate(C.clip_id)}
        self.T_clip = self.T.clip_id.map(ci).to_numpy()
        ob = seg[seg.bucket.isin(OTHER_BUCKETS)]
        self.other_seg = ob.index.to_numpy()
        self.other_clip = ob.clip_id.map(ci).to_numpy()
        self.other_min = np.bincount(self.other_clip, weights=ob.dur_s, minlength=len(C)) / 60

    def run(self, D, n):
        fire, state = gap_fires(self.drop, self.starts, D, n)
        fc = self.clip_of[fire]
        ft = self.local_t[fire]
        matched = np.full(len(self.T), np.nan)
        lo = np.searchsorted(fc, np.arange(len(self.C)))
        hi = np.searchsorted(fc, np.arange(len(self.C)), side="right")
        for i, (c, s, e) in enumerate(zip(self.T_clip, self.T.start_s.to_numpy(), self.T.end_s.to_numpy())):
            matched[i] = first_fire(ft[lo[c]:hi[c]], s, e)
        false = fire[self.other_dec[fire] & ~self.match_zone[fire]]
        return fire, state, matched, false

    def choose(self):
        nc = len(self.C)
        is6 = self.T.cmu.isin(STOPS6).to_numpy()
        keys, det, fal, fseg = [], [], [], []
        for D in D_GRID:
            for n in N_GRID:
                _, _, matched, false = self.run(D, n)
                keys.append((int(D), int(n)))
                det.append(np.bincount(self.T_clip[is6 & np.isfinite(matched)], minlength=nc))
                fal.append(np.bincount(self.clip_of[false], minlength=nc))
                hit = np.unique(self.seg_of[false])
                fseg.append(np.bincount(self.other_clip[np.isin(self.other_seg, hit)], minlength=nc))
        det, fal, fseg = np.array(det), np.array(fal), np.array(fseg)
        nstop = np.bincount(self.T_clip[is6], minlength=nc)
        nseg = np.bincount(self.other_clip, minlength=nc)
        rows, curve = [], []
        for f in K.speaker_folds():
            for q in range(K.N_TEXT):
                tr, _ = clip_masks(self.C, f, q)
                share = det[:, tr].sum(1) / nstop[tr].sum()
                rate = fal[:, tr].sum(1) / self.other_min[tr].sum()
                fshare = fseg[:, tr].sum(1) / nseg[tr].sum()
                curve.append(np.stack([share, rate, fshare], 1))
                pick = {"budget": np.where(rate <= BUDGET, share, -1), "balanced": share - fshare}
                for op, score in pick.items():
                    best = max(range(len(keys)), key=lambda j: (score[j], -keys[j][1], keys[j][0]))
                    assert score[best] > -1, "no setting meets the budget"
                    rows.append({"op": op, "test": f.test, "text_fold": q, "D_db": keys[best][0],
                                 "n_hops": keys[best][1], "train_detected": share[best],
                                 "train_false_per_min": rate[best], "train_false_segment_share": fshare[best]})
        mean = np.mean(curve, 0)                                   # training speakers only, averaged over folds
        save(pd.DataFrame({"D_db": [k[0] for k in keys], "n_hops": [k[1] for k in keys], "train_detected": mean[:, 0],
                           "train_false_per_min": mean[:, 1], "train_false_segment_share": mean[:, 2]}),
             "gap_tradeoff.csv")
        return pd.DataFrame(rows)


def gap_evaluate(g: Gap, choices: pd.DataFrame, st: pd.DataFrame):
    """Apply each fold's chosen setting to its test clips. Returns per-target, false-gap and marker-run tables."""
    cache = {}
    folds = {f.test: f for f in K.speaker_folds()}
    ctx = st.set_index(["clip_id", "i"]).context
    T_all, F_all, R_all, P_all = [], [], [], []
    seg = g.seg
    is_pause = (seg.bucket == "silence").to_numpy()
    for r in choices.itertuples():
        key = (r.D_db, r.n_hops)
        if key not in cache:
            fire, state, matched, false = g.run(*key)
            # end of each marker run: the first loud decision of the REARM run that switches it off (or clip end)
            off = np.flatnonzero(state[:-1] & ~state[1:]) + 1
            off = np.union1d(off, g.starts[1:])
            off = np.union1d(off, [g.N])
            nxt = off[np.searchsorted(off, fire, side="right")]
            clip_end = g.starts[g.clip_of[fire]] + g.C.nd.to_numpy()[g.clip_of[fire]]
            censored = nxt >= clip_end
            stop_dec = np.where(censored, clip_end - 1, nxt - (REARM - 1))
            onset_any = np.zeros(len(g.T), bool)
            lat_any = np.full(len(g.T), np.nan)
            for i, t in enumerate(g.T.itertuples()):
                a = t.d0 + int(np.floor(t.start_s * 100 + 1e-6)) + 1
                b = min(t.d0 + int(np.floor(t.end_s * 100 + 1e-6)), t.d0 + t.nd - 1)
                on = np.flatnonzero(state[a:b + 1])
                if len(on):
                    onset_any[i] = True
                    lat_any[i] = (a + on[0] - t.d0) / 100 - t.start_s
            cache[key] = (fire, matched, false, stop_dec, censored, onset_any, lat_any)
        fire, matched, false, stop_dec, censored, shown, lat_any = cache[key]
        _, test = clip_masks(g.C, folds[r.test], r.text_fold)
        m = test[g.T_clip]
        t = g.T[m].copy()
        t["op"], t["fire_s"], t["shown"] = r.op, matched[m], shown[m]
        T_all.append(t)
        fm = false[test[g.clip_of[false]]]
        F_all.append(pd.DataFrame({"op": r.op, "speaker": r.test, "bucket": seg.bucket.to_numpy()[g.seg_of[fm]],
                                   "cmu": seg.cmu.to_numpy()[g.seg_of[fm]]}))
        # marker runs on the test clips: what kind of quiet is it, and how long does it last?
        keep = test[g.clip_of[fire]]
        matched_pos = {int(g.T.d0.iloc[i] + round(matched[i] * 100)): g.T.cmu.iloc[i]
                       for i in np.flatnonzero(m & np.isfinite(matched))}
        for j in np.flatnonzero(keep):
            a, b = fire[j], stop_dec[j]
            labs = g.seg_of[a: b + 1]
            labs = labs[labs >= 0]
            pau = labs[is_pause[labs]]
            c = g.clip_of[a]
            where, pstart = "", np.nan
            if len(pau) >= 3:                                   # the run covers >= 30 ms of labeled pause
                s = seg.iloc[pau[0]]
                last_end = g.seg_end[c]
                where = "leading" if s.start_s <= 0.001 else ("trailing" if s.end_s >= last_end - 0.001 else "mid")
                pstart = s.start_s
            cmu = matched_pos.get(int(a), "")
            if where:
                kind = "stop before a pause" if cmu else f"pause ({where})"
            elif cmu:
                kind = "affricate closure" if cmu in ("ch", "jh") else "stop closure"
            else:
                kind = "other"
            R_all.append((r.op, r.test, kind, (b - a) / 100, bool(censored[j]),
                          (a - g.starts[c]) / 100 - pstart))
        # labeled mid-utterance pauses: does the marker come on?
        pz = seg[is_pause & (seg.start_s > 0.001)]
        ft = g.local_t[fire]
        fc = g.clip_of[fire]
        ci = {c: i for i, c in enumerate(g.C.clip_id)}
        for s in pz.itertuples():
            c = ci[s.clip_id]
            if not test[c] or s.end_s >= g.seg_end[c] - 0.001:
                continue
            hit = first_fire(ft[np.searchsorted(fc, c): np.searchsorted(fc, c, side="right")], s.start_s, s.end_s)
            P_all.append((r.op, r.test, s.end_s - s.start_s, hit - s.start_s))
    T = pd.concat(T_all, ignore_index=True)
    T["context"] = [ctx.get((c, i), "") for c, i in zip(T.clip_id, T.i)]
    R = pd.DataFrame(R_all, columns=["op", "speaker", "kind", "on_s", "censored", "into_pause_s"])
    P = pd.DataFrame(P_all, columns=["op", "speaker", "label_dur_s", "latency_s"])
    return T, pd.concat(F_all, ignore_index=True), R, P


def lat_cols(t: pd.DataFrame) -> dict:
    out = {}
    hit = t.fire_s.notna()
    for ch in CHUNKS:
        lat = K.arrival(t.fire_s[hit].to_numpy(), ch) - t.start_s[hit].to_numpy() if hit.any() else []
        n = int(1000 * ch)
        out[f"lat_med_ms_{n}"], out[f"lat_p90_ms_{n}"] = ms(lat), ms(lat, 0.9)
        out[f"on_screen_before_end_{n}"] = round(float((K.arrival(t.fire_s[hit].to_numpy(), ch)
                                                        <= t.end_s[hit].to_numpy()).mean()), 3) if hit.any() else np.nan
    return out


def gap_tables(g: Gap, T, F, R, P):
    test_min = g.other_min.sum()
    bucket_min = g.seg[g.seg.bucket.isin(OTHER_BUCKETS)].groupby(["speaker", "bucket"]).dur_s.sum() / 60
    det, by_spk, by_ctx = [], [], []
    for op, t in T.groupby("op"):
        t = t.assign(found=t.fire_s.notna())
        groups = [(c, t[t.cmu == c]) for c in SOUNDS] + [("p t k b d g", t[t.cmu.isin(STOPS6)])]
        for name, x in groups:
            per = x.groupby("speaker")[["found", "shown"]].mean()
            lm = pd.Series({s: ms(K.arrival(y.fire_s.dropna().to_numpy(), 0.01) - y.dropna(subset=["fire_s"]).start_s)
                            for s, y in x.groupby("speaker")})
            det.append({"op": op, "sound": name, "n": len(x), "detected": round(x.found.mean(), 3),
                        "detected_median_spk": med_worst(per.found)[0], "detected_worst_spk": med_worst(per.found)[1],
                        "fired_before_start": round((x.fire_s < x.start_s).mean(), 3),
                        "fired_inside_label": round((x.fire_s >= x.start_s).mean(), 3),
                        "shown": round(x.shown.mean(), 3), "shown_worst_spk": med_worst(per.shown)[1],
                        **lat_cols(x), "lat_med_ms_10_worst_spk": lm.max()})
            for s, y in x.groupby("speaker"):
                by_spk.append({"op": op, "sound": name, "speaker": s, "n": len(y),
                               "detected": y.found.mean(), "shown": y.shown.mean(), **lat_cols(y)})
        for (cx, c), x in t[t.cmu.isin(STOPS6)].assign(
                voicing=lambda z: np.where(z.cmu.isin(VOICED), "b d g", "p t k")).groupby(["context", "voicing"]):
            per = x.groupby("speaker").found.mean()
            by_ctx.append({"op": op, "context": cx, "sounds": c, "n": len(x), "detected": x.found.mean(),
                           "detected_worst_spk": per.min(), "shown": x.shown.mean(),
                           "lat_med_ms_10": lat_cols(x)["lat_med_ms_10"]})
    save(pd.DataFrame(det), "gap_detection.csv")
    save(pd.DataFrame(by_spk), "gap_by_speaker.csv")
    save(pd.DataFrame(by_ctx), "gap_by_context.csv")
    false = []
    for op, f in F.groupby("op"):
        for b in OTHER_BUCKETS + ["all four"]:
            x = f if b == "all four" else f[f.bucket == b]
            mins = bucket_min.groupby(level=0).sum() if b == "all four" else bucket_min.xs(b, level=1)
            per = (x.groupby("speaker").size().reindex(mins.index, fill_value=0) / mins)
            false.append({"op": op, "sound": b, "false_gaps": len(x), "minutes": mins.sum(),
                          "per_min": len(x) / mins.sum(), "per_min_median_spk": per.median(),
                          "per_min_worst_spk": per.max(), "main_cmu": ""})
        top = f.cmu.value_counts().head(8)
        durs = g.seg.groupby("cmu").dur_s.sum() / 60
        for c, n in top.items():
            false.append({"op": op, "sound": f"phone {c}", "false_gaps": int(n), "minutes": durs[c],
                          "per_min": n / durs[c], "per_min_median_spk": np.nan, "per_min_worst_spk": np.nan,
                          "main_cmu": c})
    assert test_min > 0
    save(pd.DataFrame(false), "gap_false.csv")


def pause_tables(g: Gap, R, P):
    runs, wait = [], []
    for op, r in R.groupby("op"):
        for kind, x in r.groupby("kind"):
            done = x[~x.censored]
            runs.append({"op": op, "what": f"marker run: {kind}", "n": len(x), "censored_at_clip_end": x.censored.sum(),
                         "p50_ms": ms(done.on_s), "p90_ms": ms(done.on_s, 0.9), "p95_ms": ms(done.on_s, 0.95),
                         "p99_ms": ms(done.on_s, 0.99), "latency_into_pause_med_ms": ms(x.into_pause_s)})
        lab = g.seg[g.seg.cmu.isin(SOUNDS)].dur_s
        p = P[P.op == op]
        for name, v in [("label: stop/affricate duration", lab), ("label: mid-utterance pause duration", p.label_dur_s)]:
            runs.append({"op": op, "what": name, "n": len(v), "censored_at_clip_end": 0, "p50_ms": ms(v),
                         "p90_ms": ms(v, 0.9), "p95_ms": ms(v, 0.95), "p99_ms": ms(v, 0.99),
                         "latency_into_pause_med_ms": np.nan})
        runs.append({"op": op, "what": "mid-utterance pauses where the marker newly comes on", "n": len(p),
                     "censored_at_clip_end": 0, "p50_ms": np.nan, "p90_ms": np.nan, "p95_ms": np.nan,
                     "p99_ms": np.nan, "latency_into_pause_med_ms": ms(p.latency_s),
                     "share": p.latency_s.notna().mean()})
        clos = r[r.kind.isin(["stop closure", "affricate closure"])]
        for name, pz in [("mid-utterance", r[r.kind == "pause (mid)"]),
                         ("any non-leading", r[r.kind.isin(["pause (mid)", "pause (trailing)", "stop before a pause"])])]:
            for w in np.arange(0, 0.601, 0.02):
                c_known, p_known = clos[~clos.censored | (clos.on_s > w)], pz[~pz.censored | (pz.on_s > w)]
                nc, np_ = int((c_known.on_s > w + 1e-9).sum()), int((p_known.on_s > w + 1e-9).sum())
                wait.append({"op": op, "pauses": name, "wait_ms": round(1000 * w),
                             "closures_still_on": nc / len(c_known), "pauses_still_on": np_ / len(p_known),
                             "n_closures_on": nc, "n_pauses_on": np_,
                             "share_of_still_on_that_are_pauses": np_ / (nc + np_) if nc + np_ else np.nan})
    save(pd.DataFrame(runs), "gap_pause.csv")
    save(pd.DataFrame(wait), "gap_pause_wait.csv")


# ---------------------------------------------------------------- voicing -------------------------------------------
def stop_frame(pdx, C, seg, st):
    st = st.merge(C[["clip_id", "d0", "nd"]], on="clip_id").reset_index(drop=True)
    st["voiced"] = st.cmu.isin(VOICED)
    voiceless_prev = K.common.VOICELESS | {"hh"}
    st["before"] = np.select([st.prev.isin(K.PAUSES), st.prev.isin(voiceless_prev),
                              st.prev.isin(K.VOWELS), st.prev.isin({"m", "n", "ng", "l", "r", "w", "y"})],
                             ["after pause", "after voiceless sound", "after vowel", "after nasal/approximant"],
                             "after voiced obstruent")
    return st


def at(per, st, anchor, after_s):
    d = np.clip(decision_at(anchor, after_s), 0, st.nd.to_numpy() - 1)
    return per[st.d0.to_numpy() + d]


def fold_rows(st):
    for f in K.speaker_folds():
        for q in range(K.N_TEXT):
            tr = (st.speaker.isin(f.train) & (st.text_fold != q)).to_numpy()
            te = ((st.speaker == f.test) & (st.text_fold == q)).to_numpy()
            yield f, q, tr, te


def speaker_bal(st_part: pd.DataFrame, pred: np.ndarray, min_n: int = 5) -> pd.DataFrame:
    x = st_part[["speaker", "voiced"]].assign(pred=pred)
    rows = {}
    for s, y in x.groupby("speaker"):
        v, u = y[y.voiced], y[~y.voiced]
        if len(v) >= min_n and len(u) >= min_n:
            rows[s] = {"voiced_recall": v.pred.mean(), "voiceless_recall": (~u.pred).mean()}
    r = pd.DataFrame.from_dict(rows, orient="index")
    if len(r):
        r["bal_acc"] = (r.voiced_recall + r.voiceless_recall) / 2
    return r


def summary(st_part, pred) -> dict:
    r = speaker_bal(st_part, pred)
    if not len(r):
        return {"speakers": 0}
    return {"speakers": len(r), "bal_acc_median": r.bal_acc.median(), "bal_acc_worst": r.bal_acc.min(),
            "voiced_recall_median": r.voiced_recall.median(), "voiceless_recall_median": r.voiceless_recall.median()}


def voicing(pdx, C, seg, st):
    per = pdx[:, 2]
    st = stop_frame(pdx, C, seg, st)
    n = len(st)
    start, end = st.start_s.to_numpy(), st.end_s.to_numpy()
    rel = st.release_s.to_numpy()
    closure_end = np.where(np.isfinite(rel), rel, end)

    # closure decisions, for the single threshold
    owner, pos = [], []
    for i, r in enumerate(st.itertuples()):
        a = int(np.ceil((r.start_s + 0.025) * 100 - 1e-6))
        b = min(int(np.floor(closure_end[i] * 100 + 1e-6)), r.nd - 1)
        owner += [i] * max(0, b - a + 1)
        pos += range(r.d0 + a, r.d0 + b + 1)
    owner, cper = np.array(owner), per[np.array(pos)]
    cvoiced = st.voiced.to_numpy()[owner]

    X = np.stack([at(per, st, start, t / 1000) for t in T_MS], 1)
    released = np.isfinite(rel)
    Y = np.stack([at(per, st, np.where(released, rel, 0), t / 1000) for t in POST_MS], 1)
    # cumulative alternative: mean periodicity of the decisions from 30 ms after the start up to t
    cum = {t: np.mean([at(per, st, start, u / 1000) for u in range(30, t + 1, 10)], 0) for t in T_MS if t >= 40}

    single, preds, post = np.zeros(n), {}, np.zeros((n, len(POST_MS)), bool)
    own = np.zeros((n, len(T_MS)), bool)
    cpred = {t: np.zeros(n, bool) for t in cum}
    pick_t = np.zeros(n, int)
    rows = []
    voiced = st.voiced.to_numpy()
    for f, q, tr, te in fold_rows(st):
        m = tr[owner]
        th = fit_threshold(cper[m], cvoiced[m])
        single[te] = th
        train_score = []
        for j, t in enumerate(T_MS):
            tht = fit_threshold(X[tr, j], voiced[tr])
            own[te, j] = X[te, j] >= tht
            h = X[tr, j] >= th
            train_score.append((h[voiced[tr]].mean() + (~h[~voiced[tr]]).mean()) / 2)
        best_t = int(T_MS[int(np.argmax(train_score))])
        pick_t[te] = best_t
        for t, v in cum.items():
            cpred[t][te] = v[te] >= fit_threshold(v[tr], voiced[tr])
        tr_r, te_r = tr & released, te & released
        for j in range(len(POST_MS)):
            post[te_r, j] = Y[te_r, j] >= fit_threshold(Y[tr_r, j], voiced[tr_r])
        rows.append({"test": f.test, "text_fold": q, "closure_threshold": th, "verdict_time_ms": best_t})
    save(pd.DataFrame(rows), "voicing_thresholds.csv")
    preds = X >= single[:, None]

    curve, by_spk, by_ctx = [], [], []
    for j, t in enumerate(T_MS):
        going = start + t / 1000 <= end
        relpass = released & (start + t / 1000 > rel)
        base = {"t_ms": int(t), "share_stop_still_going": going.mean(), "share_release_already_past": relpass.mean()}
        for rule, pr, idx in [("one threshold", preds[:, j], np.ones(n, bool)),
                              ("threshold per t", own[:, j], np.ones(n, bool)),
                              ("one threshold, stop still going", preds[:, j], going),
                              ("one threshold, before release/end", preds[:, j], start + t / 1000 <= closure_end)]:
            curve.append({"rule": rule, **base, "n": int(idx.sum()), **summary(st[idx], pr[idx])})
        if t in cum:
            curve.append({"rule": "mean from 30 ms to t", **base, "n": n, **summary(st, cpred[t])})
        for s, r in speaker_bal(st, preds[:, j]).iterrows():
            by_spk.append({"rule": "one threshold", "t_ms": int(t), "speaker": s, **r.to_dict()})
        for col in ("context", "before"):
            for cx, idx in st.groupby(col).groups.items():
                i = idx.to_numpy()
                by_ctx.append({"split": col, "context": cx, "t_ms": int(t), "n": len(i),
                               **summary(st.iloc[i], preds[i, j])})
    save(pd.DataFrame(curve), "voicing_curve.csv")
    save(pd.DataFrame(by_spk), "voicing_by_speaker.csv")
    save(pd.DataFrame(by_ctx), "voicing_by_context.csv")

    after = []
    for j, t in enumerate(POST_MS):
        sub = st[released]
        for cx, idx in [("all released", np.ones(len(sub), bool))] + \
                       [(c, (sub.context == c).to_numpy()) for c in sorted(sub.context.unique())]:
            after.append({"context": cx, "after_release_ms": int(t), "n": int(idx.sum()),
                          "n_voiced": int(sub.voiced[idx].sum()), **summary(sub[idx], post[released, j][idx])})
    save(pd.DataFrame(after), "voicing_after_release.csv")

    leak(per, st, single, closure_end)
    router(st, X, preds, single, pick_t)


def leak(per, st, th, closure_end):
    """How long does periodicity stay above threshold after the labeled start of a stop?"""
    start = st.start_s.to_numpy()
    first_off = np.full(len(st), np.nan)          # time after start of the first unvoiced decision
    on0 = np.zeros(len(st), bool)
    for i, r in enumerate(st.itertuples()):
        a = int(np.floor(r.start_s * 100 + 1e-6))
        b = min(int(np.floor(closure_end[i] * 100 + 1e-6)), r.nd - 1)
        v = per[r.d0 + a: r.d0 + b + 1] >= th[i]
        if not len(v):
            continue
        on0[i] = v[0]
        off = np.flatnonzero(~v)
        if len(off):
            first_off[i] = max(0.0, (a + off[0]) / 100 - r.start_s)
    x = st.assign(on_at_start=on0, off_s=first_off, never=np.isnan(first_off))
    rows = []
    for (before, voiced), y in x.groupby(["before", "voiced"]):
        z = y[y.on_at_start]                      # stops where voicing was showing when the stop began
        lasted = z.off_s.fillna(np.inf)
        per_spk = z.assign(v=lasted).groupby("speaker").v.median()
        rows.append({"previous_sound": before, "label": "b d g" if voiced else "p t k", "n": len(y),
                     "voicing_on_at_start": y.on_at_start.mean(),
                     "off_ms_p50": 1000 * lasted.quantile(0.5, interpolation="lower"),
                     "off_ms_p75": 1000 * lasted.quantile(0.75, interpolation="lower"),
                     "off_ms_p90": 1000 * lasted.quantile(0.9, interpolation="lower"),
                     "off_ms_p50_worst_spk": 1000 * per_spk.max() if len(per_spk) else np.nan,
                     "never_off_before_release": z.never.mean() if len(z) else np.nan,
                     **{f"still_voiced_at_{t}ms": float((lasted > t / 1000).mean()) if len(z) else np.nan
                        for t in (20, 40, 60, 80)}})
    save(pd.DataFrame(rows), "voicing_leak.csv")
    # the 25 ms window on its own: a synthetic voice that stops dead at a known instant
    rows = []
    rng = np.random.default_rng(0)
    for f0 in (90, 120, 180, 240):
        t = np.arange(K.SR) / K.SR
        s = 0.2 * sum(np.sin(2 * np.pi * f0 * h * t) / h for h in (1, 2, 3))
        for off in range(0, 160, 16):
            y = s.copy()
            stop = 8000 + off
            y[stop:] = 1e-4 * rng.standard_normal(len(y) - stop)
            p = K.features(y)["periodicity"]
            for thr in sorted(set(np.round(th, 2))):
                d = stop // K.HOP + int(np.argmax(p[stop // K.HOP:] < thr))
                rows.append({"threshold": thr, "f0_hz": f0, "lag_ms": 1000 * (d * K.HOP - stop) / K.SR})
    x = pd.DataFrame(rows)
    save(x.groupby("threshold").lag_ms.agg(["median", "max"]).reset_index(), "voicing_window_leak.csv")


def router(st, X, preds, single, pick_t):
    """The same stops: the router's first live stop emission overlapping the label, and its two delays."""
    norm = {"pʰ": "p", "kʰ": "k", "ɡ": "g"}
    ph = pd.read_parquet(K.ROOT / "data" / "cache" / "generalist_phones.parquet")
    ph = ph[ph["mode"] == "live"].assign(sym=lambda z: z.p.map(lambda s: norm.get(s, s)))
    ph = {c: g for c, g in ph.groupby("clip_id")}
    fr = pd.read_parquet(K.ROOT / "data" / "cache" / "generalist_frames.parquet",
                         columns=["clip_id", "mode", "t", "delay_ms"])
    fr = {c: (g.t.to_numpy(), g.delay_ms.to_numpy()) for c, g in fr[fr["mode"] == "live"].groupby("clip_id")}
    infer = float(np.median(json.load(open(K.ROOT / "data" / "cache" / "generalist_meta.json"))["hop_infer_ms"])) / 1000
    said, prov, comm = [], np.full(len(st), np.nan), np.full(len(st), np.nan)
    for i, r in enumerate(st.itertuples()):
        E = ph.get(r.clip_id)
        hit = None
        if E is not None:
            es, ee = E.start_s.to_numpy(), E.end_s.to_numpy()
            ov = np.flatnonzero((es <= r.end_s + EARLY) & (ee >= r.start_s - EARLY) & E.sym.isin(STOPS6).to_numpy())
            if len(ov):
                mid = (es[ov] + ee[ov]) / 2
                inside = ov[(mid >= r.start_s) & (mid < r.end_s)]
                k = inside[0] if len(inside) else ov[np.argmin(np.abs(mid - (r.start_s + r.end_s) / 2))]
                hit = E.sym.iloc[k]
                tc = es[k] + 0.01
                ft, fd = fr.get(r.clip_id, (np.zeros(0), np.zeros(0)))
                if len(ft):
                    q = int(np.argmin(np.abs(ft - tc)))
                    if abs(ft[q] - tc) < 0.015:
                        prov[i] = tc + fd[q] / 1000 - r.start_s
                comm[i] = float(commit_window_end(ee[k])) + infer - r.start_s
        said.append(hit)
    said = pd.Series(said, index=st.index)
    answered = said.notna().to_numpy()
    rpred = said.isin(VOICED).to_numpy()
    idx_t = np.searchsorted(T_MS, pick_t)
    rule = preds[np.arange(len(st)), idx_t]
    rows = []
    for subset, m in [("all stops", np.ones(len(st), bool)), ("stops the router answers", answered)] + \
                     [(f"router answers, {c}", answered & (st.context == c).to_numpy())
                      for c in sorted(st.context.unique())]:
        for who, pr, mm in [("router", rpred, m & answered), ("rule at its trained time", rule, m),
                            ("rule at 60 ms", preds[:, 5], m), ("rule at 80 ms", preds[:, 7], m)]:
            row = {"subset": subset, "who": who, "n": int(mm.sum()), "coverage": mm.sum() / m.sum(),
                   **summary(st[mm], pr[mm])}
            if who == "router":
                for name, v in (("provisional", prov), ("committed", comm)):
                    v = v[mm]
                    row[f"{name}_delay_med_ms"], row[f"{name}_delay_p90_ms"] = ms(v), ms(v, 0.9)
                    row[f"{name}_after_stop_ended"] = float(np.mean((st.start_s.to_numpy()[mm] + v
                                                                     > st.end_s.to_numpy()[mm])[np.isfinite(v)]))
            else:
                d = idx_t if "trained" in who else np.full(len(st), 5 if "60" in who else 7)
                when = st.start_s.to_numpy() + T_MS[d] / 1000
                for ch in CHUNKS:
                    lat = K.arrival(np.floor(when[mm] * 100 + 1e-6) / 100, ch) - st.start_s.to_numpy()[mm]
                    row[f"rule_delay_med_ms_{int(1000 * ch)}"] = ms(lat)
                    row[f"rule_delay_p90_ms_{int(1000 * ch)}"] = ms(lat, 0.9)
            rows.append(row)
    save(pd.DataFrame(rows), "voicing_router.csv")
    st.assign(router=said, prov=prov, comm=comm).pipe(gap_router_table)


GAP_TARGETS = None


def gap_router_table(st):
    """Gap rule vs router on the same stops: who shows something first, counted from the labeled start."""
    T = GAP_TARGETS[GAP_TARGETS.cmu.isin(STOPS6)]
    x = T.merge(st[["clip_id", "i", "router", "prov", "comm"]], on=["clip_id", "i"], how="left")
    rows = []
    for op, y in x.groupby("op"):
        for c in STOPS6 + ["p t k b d g"]:
            z = y if c == "p t k b d g" else y[y.cmu == c]
            both = z[z.fire_s.notna() & z.prov.notna() & z.comm.notna()]
            row = {"op": op, "sound": c, "n": len(z), "gap_detected": z.fire_s.notna().mean(),
                   "router_emits_a_stop": z.router.notna().mean(), "n_both": len(both),
                   "router_provisional_med_ms": ms(both.prov), "router_committed_med_ms": ms(both.comm)}
            for ch in CHUNKS:
                g = K.arrival(both.fire_s.to_numpy(), ch) - both.start_s.to_numpy()
                n = int(1000 * ch)
                row[f"gap_med_ms_{n}"] = ms(g)
                row[f"gap_before_provisional_{n}"] = float(np.mean(g < both.prov.to_numpy()))
                row[f"saved_vs_provisional_med_ms_{n}"] = ms(both.prov.to_numpy() - g)
            rows.append(row)
    save(pd.DataFrame(rows), "gap_router.csv")


def main():
    global GAP_TARGETS
    pdx, C, seg, st = load()
    g = Gap(pdx, C, seg)
    ci = {c: i for i, c in enumerate(C.clip_id)}
    g.seg_end = np.zeros(len(C))
    np.maximum.at(g.seg_end, seg.clip_id.map(ci).to_numpy(), seg.end_s.to_numpy())
    choices = save(g.choose(), "gap_choices.csv")
    T, F, R, P = gap_evaluate(g, choices, st)
    gap_tables(g, T, F, R, P)
    pause_tables(g, R, P)
    GAP_TARGETS = T
    voicing(pdx, C, seg, st)


if __name__ == "__main__":
    pd.set_option("display.width", 250)
    main()
