"""Run live over whole clips, how often does the k / p / t classifier mark the right stop, how often does it fire
where there is no k / p / t, and how long after the stop starts does the mark reach the screen, next to the router?

Inputs: cache/post_<model>.npz (probabilities from 03, strict split: test speaker and test sentences unseen),
results/stops.parquet, results/timing.json (compute time), phonetic_buckets segments, the router's CACHED decodes.

Definitions
  theta        one per test speaker and model, from the tuning speaker only: the lowest threshold such that it and
               every higher one give <= 3.0 false fires per minute of audio outside labeled k p t. ("Every higher one"
               because at a very low threshold marks merge into a few long ones and the count drops again.)
  mark         kplib.events: committed at the first decision where some stop reaches theta; keeps that class.
  match        a mark whose onset is from 40 ms before a labeled k p t starts to 100 ms after it ends. Each stop takes
               its first such mark, a mark is used once. Every other mark is a false fire (a second mark too).
  outcome      per stop: correct, wrong or abstained (no mark). In a two-letter task (k vs p) only those stops count
               and the third letter is an error. accuracy = correct / answered; wrong_per_100 = wrong / all stops.
  latency      kplib.arrival(onset, chunk) + median compute - labeled start (or - ESTIMATED release), correct marks
               only. Parts: to_release (labeled start to release) + window_lag (release to the next 10 ms decision) +
               evidence (that decision to the mark's decision) + chunk_wait + compute. Excludes capture and paint.
  release      ESTIMATED by a detector; ARCTIC has no release labels. No estimate does not mean unreleased.
  router       the same stops, the same matching, on the start times of the committed list (mode live). ɾ and ʔ count
               as t only on a labeled t (router_strict: never).
  router delay published: frame centre + that frame's live delay, for the first decode that held the frame.
               commit: end of the first decode whose window ends >= phone end + 300 ms, + median inference time.
               The cache does not store which k/p/t each earlier decode showed, so "published" assumes the very first
               decode already showed the final letter: a best case.

Rerun: .venv/bin/python studies/kp_stops/scripts/05_stream_eval.py       (reads timing.json; run 04 first)
Outputs: results/stream_{thresholds,summary,by_speaker,by_context,false_fires,ff_by_speaker,latency,latency_by_speaker,
         latency_common,router_latency,agreement,paired,curve,stops}.csv   (not stream_train_*)
"""
from __future__ import annotations

import json
import math

import kplib as K
import numpy as np
import pandas as pd

MODELS = ("lr", "mlp", "mlp_eq")
CHUNKS = (0.010, 0.050)
BUDGET = 3.0
BEFORE_S, AFTER_S = 0.04, 0.10
GRID = np.round(np.r_[np.arange(0.05, 0.99, 0.005), 0.99, 0.992, 0.994, 0.996, 0.998, 0.999, 0.9995, 0.9999], 4)
TASKS = {"k_vs_p": ("k", "p"), "k_vs_t": ("k", "t"), "k_p_t": ("k", "p", "t")}
GAP = 100                                    # empty decisions put between clips on the global time axis
HOP_S = K.HOP / K.SR


# ---------------------------------------------------------------- pure logic (tested) ------------------------------
def clip_of_rows(lens: np.ndarray) -> np.ndarray:
    return np.repeat(np.arange(len(lens)), lens)


def marks(p: np.ndarray, clip: np.ndarray, theta: float, release_hops: int = 3) -> dict:
    """kplib.events over many concatenated clips at once. on / off are row numbers in p."""
    s = p[:, :3]
    hit = np.flatnonzero(s.max(1) >= theta)
    if not len(hit):
        return {k: np.zeros(0, int) for k in ("on", "cls", "off", "flip")}
    cls = s[hit].argmax(1)
    new = np.r_[True, (np.diff(hit) > release_hops) | (np.diff(clip[hit]) != 0)]
    first = np.flatnonzero(new)
    group = np.cumsum(new) - 1
    other = np.flatnonzero(cls != cls[first][group])              # hits that disagree with their mark's first class
    flip = np.full(len(first), -1)
    g, i = np.unique(group[other], return_index=True)
    flip[g] = cls[other[i]]
    return {"on": hit[first], "cls": cls[first], "off": hit[np.r_[first[1:], len(hit)] - 1], "flip": flip}


def match(onset: np.ndarray, start: np.ndarray, end: np.ndarray) -> np.ndarray:
    """For each stop (sorted by time) the index of its mark (onset sorted), or -1."""
    lo = np.searchsorted(onset, start - BEFORE_S - 1e-9)
    hi = end + AFTER_S + 1e-9
    out, free = np.full(len(start), -1), 0
    for i in range(len(start)):
        j = max(int(lo[i]), free)
        if j < len(onset) and onset[j] <= hi[i]:
            out[i], free = j, j + 1
    return out


def pick_theta(false_per_min, grid: np.ndarray, budget: float) -> float:
    best = grid[-1]
    for t in grid[::-1]:
        if false_per_min(t) > budget:
            break
        best = t
    return float(best)


def score(label: np.ndarray, answer: np.ndarray, task: str) -> dict:
    """label: true letter per stop. answer: 'k' / 'p' / 't' or '' (abstained)."""
    letters = TASKS[task]
    keep = np.isin(label, letters)
    y, a = label[keep], answer[keep]
    said = a != ""
    ok = a == y
    per = [ok[said & (y == c)].mean() for c in letters if (said & (y == c)).any()]
    n = len(y)
    return {"n": n, "coverage": said.mean() if n else np.nan,
            "accuracy": ok[said].mean() if said.any() else np.nan,
            "bal_accuracy": np.mean(per) if len(per) == len(letters) else np.nan,
            "correct_per_100": 100 * ok.mean() if n else np.nan,
            "wrong_per_100": 100 * (said & ~ok).mean() if n else np.nan}


def commit_window_end(phone_end_s: float, lag: float = 0.3, first: float = 0.5, hop: float = 0.1) -> float:
    """End of the first decode that can commit a phone ending at phone_end_s. Decodes end at 0.5, 0.6, 0.7 ... s."""
    return round(first + hop * max(0, math.ceil((phone_end_s + lag - first) / hop - 1e-6)), 6)


def latency_parts(on: np.ndarray, start: np.ndarray, release: np.ndarray, chunk: float, compute_s: float) -> dict:
    """All in ms. on = mark decision time, start = labeled start, release = estimated (may be NaN)."""
    arr = K.arrival(on, chunk)
    grid = np.ceil(release / HOP_S - 1e-6) * HOP_S
    ms = lambda v: 1000 * v
    return {"total": ms(arr + compute_s - start), "from_release": ms(arr + compute_s - release),
            "to_release": ms(release - start), "window_lag": ms(grid - release), "evidence": ms(on - grid),
            "chunk_wait": ms(arr - on), "compute": np.full(len(on), ms(compute_s))}


# ---------------------------------------------------------------- data ---------------------------------------------
class Data:
    def __init__(self):
        C = pd.read_parquet(K.CACHE / "clips.parquet")
        self.clips = C
        self.speaker = C.clip_id.str.split("_").str[0].values
        self.row_clip = clip_of_rows(C.nd.values)
        self.shift = np.arange(len(C)) * GAP
        self.t0 = dict(zip(C.clip_id, (C.d0.values + self.shift) * HOP_S))        # clip start on the global axis
        st = pd.read_parquet(K.RES / "stops.parquet")
        st = st[st.cmu.isin(list("kpt"))].reset_index(drop=True)
        off = st.clip_id.map(self.t0).values
        st["g_start"], st["g_end"] = off + st.start_s, off + st.end_s
        self.stops = st.sort_values("g_start").reset_index(drop=True)
        seg = pd.read_parquet(K.BUCKETS / "results" / "segments.parquet")
        off = seg.clip_id.map(self.t0).values
        seg["g_start"], seg["g_end"] = off + seg.start_s, off + seg.end_s
        self.seg = seg.sort_values("g_start").reset_index(drop=True)
        total = C.groupby(self.speaker).dur_s.sum()
        kpt = self.stops.groupby("speaker").dur_s.sum()
        self.minutes = ((total - kpt) / 60).to_dict()                              # audio outside k p t
        names = self.seg.cmu.where(~self.seg.cmu.isin(K.PAUSES), "pause")
        self.seg["sound"] = names
        self.sound_minutes = (self.seg.groupby("sound").dur_s.sum() / 60).to_dict()

    def sound_at(self, g_time: np.ndarray) -> np.ndarray:
        i = np.clip(np.searchsorted(self.seg.g_start.values, g_time + 1e-9, side="right") - 1, 0, len(self.seg) - 1)
        inside = g_time < self.seg.g_end.values[i] - 1e-9
        return np.where(inside, self.seg.sound.values[i], "unlabeled")

    def speaker_marks(self, P: np.ndarray, spk: str, theta: float) -> dict:
        """Marks of one speaker's clips. P has a row for every decision of every clip."""
        rows = self.rows[spk]
        m = marks(P[rows], self.row_clip[rows], theta)
        r = rows[m["on"]]
        clip = self.row_clip[r]
        d = r - self.clips.d0.values[clip]
        return {"t": (r + self.shift[clip]) * HOP_S, "local": d * HOP_S, "clip": clip, "speaker": self.speaker[clip],
                "letter": np.array(K.CLASSES[:3])[m["cls"]], "flip": m["flip"]}

    @property
    def rows(self) -> dict:
        if not hasattr(self, "_rows"):
            spk = self.speaker[self.row_clip]
            self._rows = {s: np.flatnonzero(spk == s) for s in K.SPEAKERS}
        return self._rows


def evaluate(D: Data, P: np.ndarray, theta: dict) -> tuple[pd.DataFrame, pd.DataFrame]:
    """(stops with answer / on / flip, marks with stop matched or not) at one theta per speaker."""
    stops, fires = [], []
    for spk in K.SPEAKERS:
        S = D.stops[D.stops.speaker == spk]
        M = D.speaker_marks(P, spk, theta[spk])
        j = match(M["t"], S.g_start.values, S.g_end.values)
        got = j >= 0
        pick = lambda v, empty: np.where(got, v[np.where(got, j, 0)], empty) if len(v) else np.full(len(j), empty)
        stops.append(S.assign(answer=pick(M["letter"], ""), on_g=pick(M["t"], np.nan), on_s=pick(M["local"], np.nan),
                              flip=pick(M["flip"], -1), mark=np.where(got, pick(np.arange(len(M["t"])), -1), -1)))
        used = np.zeros(len(M["t"]), bool)
        used[j[got]] = True
        fires.append(pd.DataFrame({"speaker": spk, "g": M["t"], "letter": M["letter"], "flip": M["flip"],
                                   "matched": used}))
    fires = pd.concat(fires, ignore_index=True)
    fires["sound"] = D.sound_at(fires.g.values)
    # a second mark inside a k/p/t window is still a false fire, but it is a different kind: name it
    st = D.stops
    i = np.searchsorted(st.g_start.values - BEFORE_S, fires.g.values + 1e-9, side="right") - 1
    near = (i >= 0) & (fires.g.values <= st.g_end.values[np.clip(i, 0, None)] + AFTER_S + 1e-9)
    fires["kind"] = np.where(fires.matched, "stop", np.where(near, "extra_near_kpt", "elsewhere"))
    return pd.concat(stops, ignore_index=True), fires


def tune_theta(D: Data, T: np.ndarray) -> pd.DataFrame:
    out = []
    for f in K.speaker_folds():
        S = D.stops[D.stops.speaker == f.tune]

        def ff(t, S=S, spk=f.tune):
            M = D.speaker_marks(T, spk, t)
            return (len(M["t"]) - (match(M["t"], S.g_start.values, S.g_end.values) >= 0).sum()) / D.minutes[spk]

        th = pick_theta(ff, GRID, BUDGET)
        out.append({"test": f.test, "tune": f.tune, "theta": th, "tune_false_per_min": round(ff(th), 3)})
    return pd.DataFrame(out)


# ---------------------------------------------------------------- router -------------------------------------------
def router(D: Data, strict: bool, infer_s: float) -> tuple[pd.DataFrame, pd.DataFrame]:
    ph = pd.read_parquet(K.ROOT / "data" / "cache" / "generalist_phones.parquet")
    ph = ph[(ph["mode"] == "live") & ph.clip_id.isin(D.t0)].copy()
    ph["g"] = ph.clip_id.map(D.t0) + ph.start_s
    ph = ph.sort_values("g", kind="stable").reset_index(drop=True)
    ph["letter"] = ph.p.map({"k": "k", "kʰ": "k", "p": "p", "pʰ": "p", "t": "t"}).fillna("")
    alt = ph.p.isin(["ɾ", "ʔ"]).values
    A = ph[ph.letter != ""].reset_index()
    st = D.stops
    j = match(A.g.values, st.g_start.values, st.g_end.values)
    idx = np.where(j >= 0, A["index"].values[np.clip(j, 0, None)], -1)
    used = set(idx[idx >= 0])
    if not strict:                               # a t heard as flap or glottal stop, on labeled t only
        V = ph[alt].reset_index()
        need = np.flatnonzero((st.cmu.values == "t") & (idx < 0))
        jj = match(V.g.values, st.g_start.values[need], st.g_end.values[need])
        idx[need[jj >= 0]] = V["index"].values[jj[jj >= 0]]
    got = idx >= 0
    letter = ph.letter.values[np.clip(idx, 0, None)]
    answer = np.where(got, np.where(letter == "", "t", letter), "")
    r = ph.iloc[np.clip(idx, 0, None)]
    on_g = np.where(got, r.g.values, np.nan)
    stops = st.assign(answer=answer, on_g=on_g, flip=-1,
                      phone_start=np.where(got, r.start_s.values, np.nan),
                      phone_end=np.where(got, r.end_s.values, np.nan))
    fr = pd.read_parquet(K.ROOT / "data" / "cache" / "generalist_frames.parquet",
                         columns=["clip_id", "mode", "t", "delay_ms"])
    frames = {c: (g.t.values, g.delay_ms.values) for c, g in fr[fr["mode"] == "live"].groupby("clip_id")}
    pub = np.full(len(st), np.nan)
    for i in np.flatnonzero(got):
        ft, fd = frames.get(st.clip_id.iat[i], (np.zeros(0), None))
        tc = stops.phone_start.iat[i] + 0.01
        if len(ft):
            q = int(np.argmin(np.abs(ft - tc)))
            if abs(ft[q] - tc) < 0.015:
                pub[i] = tc + fd[q] / 1000 - st.start_s.iat[i]
    stops["delay_published_s"] = pub
    stops["delay_commit_s"] = [commit_window_end(e) + infer_s - s if np.isfinite(e) else np.nan
                               for e, s in zip(stops.phone_end, stops.start_s)]
    clip_end = stops.clip_id.map(dict(zip(D.clips.clip_id, D.clips.dur_s))).values
    stops["commit_after_clip"] = got & (np.array([commit_window_end(e) if np.isfinite(e) else 0
                                                  for e in stops.phone_end]) > clip_end + 1e-6)
    B = ph[ph.letter != ""]
    fires = pd.DataFrame({"speaker": B.clip_id.str.split("_").str[0].values, "g": B.g.values,
                          "letter": B.letter.values, "flip": -1, "matched": B.index.isin(used)})
    fires["sound"] = D.sound_at(fires.g.values)
    i = np.searchsorted(st.g_start.values - BEFORE_S, fires.g.values + 1e-9, side="right") - 1
    near = (i >= 0) & (fires.g.values <= st.g_end.values[np.clip(i, 0, None)] + AFTER_S + 1e-9)
    fires["kind"] = np.where(fires.matched, "stop", np.where(near, "extra_near_kpt", "elsewhere"))
    return stops, fires


# ---------------------------------------------------------------- tables -------------------------------------------
def score_tables(system: str, S: pd.DataFrame) -> tuple[list, list, list]:
    summary, by_spk, by_ctx = [], [], []
    lab, ans = S.cmu.values.astype(str), S.answer.values.astype(str)
    rel = S.release_s.notna().values
    groups = [("all", "all", np.ones(len(S), bool))]
    groups += [("context", c, (S.context == c).values) for c in sorted(S.context.unique())]
    groups += [("release", "estimated", rel), ("release", "none detected", ~rel)]
    groups += [("label", c, lab == c) for c in "kpt"]
    for task in TASKS:
        per = {s: score(lab[S.speaker.values == s], ans[S.speaker.values == s], task) for s in K.SPEAKERS}
        by_spk += [{"system": system, "task": task, "speaker": s, **v} for s, v in per.items()]
        P = pd.DataFrame(per).T
        row = {"system": system, "task": task, **score(lab, ans, task)}
        for c in ("coverage", "accuracy", "bal_accuracy", "correct_per_100", "wrong_per_100"):
            row[f"{c}_spk_median"] = P[c].astype(float).median()
            row[f"{c}_spk_worst"] = P[c].astype(float).max() if c == "wrong_per_100" else P[c].astype(float).min()
        summary.append(row)
        for kind, name, m in groups:
            if not np.isin(lab[m], TASKS[task]).any() or (kind == "label" and name not in TASKS[task]):
                continue
            r = score(lab[m], ans[m], task)
            sp = [score(lab[m & (S.speaker.values == s)], ans[m & (S.speaker.values == s)], task) for s in K.SPEAKERS]
            acc = [v["accuracy"] for v in sp if np.isfinite(v["accuracy"])]
            cov = [v["coverage"] for v in sp if np.isfinite(v["coverage"])]
            by_ctx.append({"system": system, "task": task, "group": kind, "value": name, **r,
                           "coverage_spk_median": np.median(cov), "coverage_spk_worst": min(cov),
                           "accuracy_spk_median": np.median(acc) if acc else np.nan,
                           "accuracy_spk_worst": min(acc) if acc else np.nan})
    return summary, by_spk, by_ctx


def ff_tables(D: Data, system: str, F: pd.DataFrame) -> tuple[list, list]:
    total = sum(D.minutes.values())
    bad = F[~F.matched]
    rows = [{"system": system, "by": "total", "value": "all", "n": len(bad), "minutes": total}]
    rows += [{"system": system, "by": "kind", "value": k, "n": int(n), "minutes": total}
             for k, n in bad.kind.value_counts().items()]
    rows += [{"system": system, "by": "letter_shown", "value": k, "n": int(n), "minutes": total}
             for k, n in bad.letter.value_counts().items()]
    rows += [{"system": system, "by": "sound_at_onset", "value": k, "n": int(n),
              "minutes": D.sound_minutes.get(k, np.nan)} for k, n in bad.sound.value_counts().items()]
    for r in rows:
        r["per_min"] = r["n"] / total                                   # share of the overall rate
        r["per_min_of_that_sound"] = r["n"] / r["minutes"] if r["by"] == "sound_at_onset" else np.nan
        r["share"] = r["n"] / max(len(bad), 1)
    spk = [{"system": system, "speaker": s, "n": int((bad.speaker == s).sum()), "minutes": D.minutes[s],
            "per_min": (bad.speaker == s).sum() / D.minutes[s]} for s in K.SPEAKERS]
    return rows, spk


def dist(v: np.ndarray) -> dict:
    v = v[np.isfinite(v)]
    if not len(v):
        return {"n": 0, "median_ms": np.nan, "p90_ms": np.nan, "mean_ms": np.nan}
    return {"n": len(v), "median_ms": np.median(v), "p90_ms": np.percentile(v, 90), "mean_ms": v.mean()}


def latency_tables(system: str, S: pd.DataFrame, compute: dict) -> tuple[list, list]:
    rows, spk = [], []
    C = S[S.answer == S.cmu]
    for chunk in CHUNKS:
        ms = int(chunk * 1000)
        p = latency_parts(C.on_s.values, C.start_s.values, C.release_s.values.astype(float), chunk, compute[ms])
        before_end = (p["total"] / 1000 + C.start_s.values) < C.end_s.values
        for lab in ("kpt", "k", "p", "t"):
            m = np.isin(C.cmu.values, list(lab))
            for part, v in p.items():
                rows.append({"system": system, "chunk_ms": ms, "label": lab, "part": part, **dist(v[m]),
                             "share_before_stop_ends": before_end[m].mean() if part == "total" else np.nan,
                             "share_negative": ((v[m][np.isfinite(v[m])] < 0).mean() if part == "from_release"
                                                else np.nan)})
        for s in K.SPEAKERS:
            m = C.speaker.values == s
            for part in ("total", "from_release"):
                spk.append({"system": system, "chunk_ms": ms, "speaker": s, "part": part, **dist(p[part][m])})
    return rows, spk


def latency_common(system: str, S: pd.DataFrame, R: pd.DataFrame, compute: dict) -> list:
    """Classifier and router delay on the SAME stops: those both marked correctly. saved = router minus classifier."""
    both = ((S.answer == S.cmu).values & (R.answer == R.cmu).values & np.isfinite(R.delay_published_s.values))
    C, Q = S[both], R[both]
    rows = []
    for chunk in CHUNKS:
        ms = int(chunk * 1000)
        rel = C.release_s.values.astype(float)
        t = latency_parts(C.on_s.values, C.start_s.values, rel, chunk, compute[ms])["total"]
        for name, d in (("published (best case)", 1000 * Q.delay_published_s.values),
                        ("estimated commit", 1000 * Q.delay_commit_s.values)):
            for lab in ("kpt", "k", "p", "t"):
                m = np.isin(C.cmu.values, list(lab))
                a, b, c = dist(t[m]), dist(d[m]), dist((d - t)[m])
                rows.append({"system": system, "chunk_ms": ms, "router_definition": name, "label": lab, "n": a["n"],
                             "classifier_median_ms": a["median_ms"], "classifier_p90_ms": a["p90_ms"],
                             "router_median_ms": b["median_ms"], "router_p90_ms": b["p90_ms"],
                             "saved_median_ms": c["median_ms"], "share_classifier_first": (t[m] < d[m]).mean()})
    return rows


def router_latency(S: pd.DataFrame, published_rows: pd.DataFrame, infer_s: float) -> pd.DataFrame:
    rows = []
    g = published_rows
    for lab in ("kpt", "k", "p", "t"):
        d = 1000 * g[g.cmu.isin(list(lab))].display_delay_s.values
        rows.append({"definition": "published (generalist_segments, lenient overlap)", "label": lab, **dist(d),
                     "share_before_stop_ends": np.nan, "share_commit_after_clip": np.nan})
    C = S[S.answer == S.cmu]
    for col, name in (("delay_published_s", "published timing, this study's matching (first decode: best case)"),
                      ("delay_commit_s", "estimated commit (window end >= phone end + 300 ms) + median inference")):
        for lab in ("kpt", "k", "p", "t"):
            x = C[C.cmu.isin(list(lab))]
            d = x[col].values
            ok = np.isfinite(d)
            base = {"definition": name, "label": lab,
                    "share_before_stop_ends": (x.start_s.values + d < x.end_s.values)[ok].mean(),
                    "share_commit_after_clip": x.commit_after_clip.mean() if col == "delay_commit_s" else np.nan}
            rows.append({**base, **dist(1000 * d)})
            r = x.release_s.values.astype(float)
            rows.append({**base, "definition": name + ", minus estimated release",
                         **dist(1000 * (x.start_s.values + d - r)), "share_before_stop_ends": np.nan})
    out = pd.DataFrame(rows)
    out["median_inference_ms"] = 1000 * infer_s
    return out


def agreement(system: str, S: pd.DataFrame, F: pd.DataFrame, R: pd.DataFrame, RF: pd.DataFrame) -> list:
    """S, F: classifier stops and marks. R, RF: router's. S and R hold the same stops in the same order."""
    rows = []

    def add(group, value, k, n, speaker="all"):
        rows.append({"system": system, "speaker": speaker, "group": group, "value": value, "count": int(k),
                     "of": int(n), "share": k / n if n else np.nan})

    a, b, y = S.answer.values.astype(str), R.answer.values.astype(str), S.cmu.values.astype(str)
    for spk in ("all", *K.SPEAKERS):
        m = np.ones(len(S), bool) if spk == "all" else (S.speaker.values == spk)
        both = m & (a != "") & (b != "")
        dis = both & (a != b)
        add("stops where both answer", "disagree", dis.sum(), both.sum(), spk)
        add("when they disagree", "classifier matches label", (dis & (a == y)).sum(), dis.sum(), spk)
        add("when they disagree", "router matches label", (dis & (b == y)).sum(), dis.sum(), spk)
        add("when they disagree", "neither", (dis & (a != y) & (b != y)).sum(), dis.sum(), spk)
        for name, sub in (("marks on stops", m & (a != "")), ("correct marks on stops", m & (a == y)),
                          ("wrong marks on stops", m & (a != "") & (a != y))):
            add(name, "confirmed by router", (sub & (b == a)).sum(), sub.sum(), spk)
            add(name, "overturned (router says another of k p t)", (sub & (b != "") & (b != a)).sum(), sub.sum(), spk)
            add(name, "never confirmed (router says none of k p t)", (sub & (b == "")).sum(), sub.sum(), spk)
        # false fires: is there a router k/p/t within 100 ms of the mark?
        f = F[~F.matched] if spk == "all" else F[~F.matched & (F.speaker == spk)]
        g, L = RF.g.values, RF.letter.values
        lo, hi = np.searchsorted(g, f.g.values - 0.1 - 1e-9), np.searchsorted(g, f.g.values + 0.1 + 1e-9)
        same = np.array([x in L[i:j] for i, j, x in zip(lo, hi, f.letter.values)], bool)
        add("false-fire marks", "router shows same letter within 100 ms", same.sum(), len(f), spk)
        add("false-fire marks", "router shows only another of k p t within 100 ms", ((hi > lo) & ~same).sum(), len(f),
            spk)
        add("false-fire marks", "never confirmed (no router k p t within 100 ms)", (hi == lo).sum(), len(f), spk)
        ff = F if spk == "all" else F[F.speaker == spk]
        add("all marks", "flips to another letter by itself", (ff.flip >= 0).sum(), len(ff), spk)
        ss = S[m & (a != "")]
        add("marks on stops", "flips to another letter by itself", (ss.flip >= 0).sum(), len(ss), spk)
        add("marks on stops", "flips, first letter was wrong and flip is the label",
            ((ss.flip >= 0) & (ss.answer != ss.cmu)
             & (np.array(K.CLASSES)[ss.flip.clip(0).values.astype(int)] == ss.cmu.values)).sum(), len(ss), spk)
    return rows


def paired(by_spk: pd.DataFrame, ffs: pd.DataFrame, lat: pd.DataFrame) -> pd.DataFrame:
    long = by_spk.melt(["system", "task", "speaker"], ["coverage", "accuracy", "bal_accuracy", "correct_per_100",
                                                       "wrong_per_100"], "metric", "v")
    ff = ffs.assign(task="all", metric="false_per_min", v=ffs.per_min)
    la = lat[lat.part == "total"].assign(task="k_p_t", v=lat.median_ms,
                                         metric=lambda d: "latency_median_ms_chunk" + d.chunk_ms.astype(str))
    long = pd.concat([long, ff[long.columns], la[long.columns]])
    W = long.set_index(["system", "task", "metric", "speaker"]).v.unstack("system")
    rows = []
    for other in ("lr", "mlp_eq"):
        d = (W["mlp"] - W[other]).astype(float)
        for (task, metric), g in d.groupby(level=["task", "metric"]):
            v = g.droplevel([0, 1])
            rows.append({"comparison": f"mlp minus {other}", "task": task, "metric": metric, "median": v.median(),
                         "min": v.min(), "max": v.max(), "speakers_above_0": int((v > 0).sum()),
                         "speakers_below_0": int((v < 0).sum()), **{s: v.get(s) for s in K.SPEAKERS}})
    return pd.DataFrame(rows)


def save(df, name: str):
    pd.DataFrame(df).to_csv(K.RES / f"stream_{name}.csv", index=False, float_format="%.4f", lineterminator="\n")


def main():
    D = Data()
    T = json.loads((K.RES / "timing.json").read_text())["models"]
    T["mlp_eq"] = T["mlp"]                                            # same network size; no live code path of its own
    compute = {m: {ms: T[m][f"chunk_{ms}ms"]["median_ms"] / 1000 for ms in (10, 50)} for m in MODELS}
    meta = json.loads((K.ROOT / "data" / "cache" / "generalist_meta.json").read_text())
    infer_s = float(np.median(meta["hop_infer_ms"])) / 1000

    routers = {"router": router(D, False, infer_s), "router_strict": router(D, True, infer_s)}
    R, RF = routers["router"]
    thetas, summ, spk, ctx, ff, ffs, lat, lats, agr, curve, per_stop = [], [], [], [], [], [], [], [], [], [], []
    common = []
    keep = ["clip_id", "speaker", "i", "cmu", "context"]
    for model in MODELS:
        z = np.load(K.CACHE / f"post_{model}.npz")
        test = z["test"]
        th = tune_theta(D, z["tune"])
        thetas.append(th.assign(model=model))
        S, F = evaluate(D, test, dict(zip(th.test, th.theta)))
        for out, rows in zip((summ, spk, ctx), score_tables(model, S)):
            out += rows
        for out, rows in zip((ff, ffs), ff_tables(D, model, F)):
            out += rows
        for out, rows in zip((lat, lats), latency_tables(model, S, compute[model])):
            out += rows
        agr += agreement(model, S, F, R, RF)
        common += latency_common(model, S, R, compute[model])
        per_stop.append(S[keep + ["answer", "on_s", "flip"]].assign(system=model))
        for t in (0.3, 0.4, 0.5, 0.6, 0.7, 0.8, 0.85, 0.9, 0.93, 0.95, 0.97, 0.98, 0.99, 0.995, 0.998):
            S2, F2 = evaluate(D, test, {s: t for s in K.SPEAKERS})
            row = {"note": "computed after the fact on test speakers; not for choosing theta", "model": model,
                   "theta": t,
                   "false_per_min": (~F2.matched).sum() / sum(D.minutes.values())}
            for task in TASKS:
                r = score(S2.cmu.values.astype(str), S2.answer.values.astype(str), task)
                row.update({f"{task}_{k}": r[k] for k in ("coverage", "accuracy", "wrong_per_100")})
            C = S2[S2.answer == S2.cmu]
            for chunk in CHUNKS:
                ms = int(chunk * 1000)
                p = latency_parts(C.on_s.values, C.start_s.values, C.release_s.values.astype(float), chunk,
                                  compute[model][ms])
                d = dist(p["total"])
                row.update({f"latency_median_ms_chunk{ms}": d["median_ms"], f"latency_p90_ms_chunk{ms}": d["p90_ms"]})
            curve.append(row)
    for name, (S, F) in routers.items():
        for out, rows in zip((summ, spk, ctx), score_tables(name, S)):
            out += rows
        for out, rows in zip((ff, ffs), ff_tables(D, name, F)):
            out += rows
        per_stop.append(S[keep + ["answer", "phone_start", "delay_published_s", "delay_commit_s"]].assign(system=name))
    G = pd.read_parquet(K.BUCKETS / "results" / "generalist_segments.parquet")
    G = G[(G["mode"] == "live") & G.cmu.isin(list("kpt"))]

    save(pd.concat(thetas)[["model", "test", "tune", "theta", "tune_false_per_min"]], "thresholds")
    save(summ, "summary")
    save(spk, "by_speaker")
    save(ctx, "by_context")
    save(ff, "false_fires")
    save(ffs, "ff_by_speaker")
    save(lat, "latency")
    save(lats, "latency_by_speaker")
    save(router_latency(R, G, infer_s), "router_latency")
    save(agr, "agreement")
    save(common, "latency_common")
    save(paired(pd.DataFrame(spk), pd.DataFrame(ffs), pd.DataFrame(lats)), "paired")
    save(curve, "curve")
    save(pd.concat(per_stop, ignore_index=True), "stops")


if __name__ == "__main__":
    main()
