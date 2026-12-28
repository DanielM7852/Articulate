"""All comparisons, computed on the same recordings for every system.

Systems
  gen_offline  pretrained recognizer, whole clip at once (sees the future: OFFLINE ONLY, an upper bound)
  gen_live     pretrained recognizer through the production stream replay (what the app would show)
  rule         centroid -> position with population anchors; SH if position > 0.5        (no per-speaker data)
  rule_cal     same, anchors from the speaker's own enrolment clips                      (~60-90 s of read sentences)
  lr           logistic regression on 5 measurements                                     (trained specialist)
  lr_bands     logistic regression on 5 measurements + 7 band energies                   (richer specialist)
  lr_cal       logistic regression on speaker-calibrated measurements                    (specialist + enrolment)
  lr_personal  self-recordings only: logistic regression trained on the speaker's own first take (smoke test)
  rule_cal_ema rule_cal smoothed with a causal exponential moving average (alpha 0.3, ~23 ms extra mean delay)

Continuous trace per system (0 = S-like, 1 = SH-like): position / p(SH) for the acoustic systems, sh_share =
P(ʃ) / (P(s) + P(ʃ)) for the generalist (NaN when P(s) + P(ʃ) < 0.05).
"""
from __future__ import annotations

import math

import numpy as np
import pandas as pd

from . import metrics as M
from .acoustic import WIN_MS, ema
from .manifest import TARGETS, Interval

ACOUSTIC = {"rule": "position", "rule_cal": "position_cal", "lr": "p_lr", "lr_bands": "p_lr_bands", "lr_cal": "p_lr_cal",
            "rule_cal_ema": "position_cal", "lr_personal": "p_lr_personal"}
EMA_ALPHA = 0.3
GENERALIST = ("gen_offline", "gen_live")
SYSTEMS = GENERALIST + tuple(ACOUSTIC)
GEN_ANSWER = 0.5     # a generalist frame "answers" when P(s) + P(ʃ) >= this (the model is emitting one of them)
GEN_SHARE_MIN = 0.05  # below this the S-vs-SH share is undefined
GRACE_S = 0.10       # a live answer up to 100 ms after the labeled end still counts as answering that sound
ROUTE_TOL_S = 0.04   # tolerance when matching an emitted phone or activation run to a labeled interval
MIN_RUN = 3          # acoustic activation must last >= 3 frames (30 ms) to count, a simple debounce


def _ceil_to(t: np.ndarray, step_s: float) -> np.ndarray:
    return np.ceil(np.round(t / step_s, 9)) * step_s


class Data:
    """Per-clip frame tables for every system, aligned to a common view."""

    def __init__(self, man: list[Interval], ac: pd.DataFrame, gen: pd.DataFrame, phones: pd.DataFrame,
                 chunk_ms: float = 50.0):
        eval_clips = set(ac.clip_id)
        self.man = [r for r in man if r.clip_id in eval_clips]
        self.ac = dict(tuple(ac.groupby("clip_id")))
        g = gen[gen.clip_id.isin(eval_clips)]
        self.gen = {m: dict(tuple(d.groupby("clip_id"))) for m, d in g.groupby("mode")}
        ph = phones[phones.clip_id.isin(eval_clips)]
        self.phones = {m: dict(tuple(d.groupby("clip_id"))) for m, d in ph.groupby("mode")}
        self.chunk_s = chunk_ms / 1000
        # acoustic systems whose column exists and has values (lr_personal only exists for self-recordings)
        gen_present = tuple(s for s in GENERALIST if ("offline" if s == "gen_offline" else "live") in self.gen)
        self.systems = gen_present + tuple(k for k, c in ACOUSTIC.items() if c in ac and ac[c].notna().any())

    def frames(self, system: str, clip: str) -> pd.DataFrame:
        """Common view: t (time the frame describes), t_avail (when a live user would see it; NaN offline),
        trace (0..1, NaN = no value), answer ('s' | 'sh' | '')."""
        if system in GENERALIST:
            mode = "offline" if system == "gen_offline" else "live"
            f = self.gen.get(mode, {}).get(clip)
            if f is None:
                return pd.DataFrame(columns=["t", "t_avail", "trace", "answer"])
            tot = f.s.values + f.sh.values
            trace = np.where(tot >= GEN_SHARE_MIN, f.sh.values / np.maximum(tot, 1e-9), np.nan)
            ans = np.where(tot >= GEN_ANSWER, np.where(f.sh.values > f.s.values, "sh", "s"), "")
            return pd.DataFrame({"t": f.t.values, "t_avail": f.t.values + f.delay_ms.values / 1000,
                                 "trace": trace, "answer": ans})
        f = self.ac[clip]
        v = f[ACOUSTIC[system]].values
        if system.endswith("_ema"):
            v = ema(v, np.isfinite(v), EMA_ALPHA)
        ans = np.where(np.isfinite(v), np.where(v > 0.5, "sh", "s"), "")
        # describe the window by its centre; a live user sees it once the 50 ms chunk holding its end has arrived
        return pd.DataFrame({"t": f.t.values - WIN_MS / 2000, "t_avail": _ceil_to(f.t.values, self.chunk_s),
                             "trace": v, "answer": ans})


def segment_decisions(d: Data) -> pd.DataFrame:
    """Controlled comparison: one forced S/SH choice per labeled target interval, per system."""
    rows = []
    cache: dict = {}
    for r in d.man:
        if r.label not in TARGETS:
            continue
        row = {"clip_id": r.clip_id, "speaker_id": r.speaker_id, "label": r.label, "start_s": r.start_s,
               "end_s": r.end_s}
        for sysname in d.systems:
            f = cache.setdefault((sysname, r.clip_id), d.frames(sysname, r.clip_id))
            if sysname in GENERALIST:
                g = d.gen.get("offline" if sysname == "gen_offline" else "live", {}).get(r.clip_id)
                if g is None:
                    row[sysname] = "none"
                    continue
                m = (g.t.values >= r.start_s - 0.02) & (g.t.values <= r.end_s + 0.02)
                S, SH = g.s.values[m].sum(), g.sh.values[m].sum()
                row[sysname] = "none" if S + SH < GEN_SHARE_MIN else ("sh" if SH > S else "s")
                row[f"{sysname}_score"] = SH / (S + SH) if S + SH > 0 else np.nan
            else:
                m = (f.t.values >= r.start_s) & (f.t.values <= r.end_s) & np.isfinite(f.trace.values)
                vals = f.trace.values[m]
                row[sysname] = "none" if len(vals) == 0 else ("sh" if np.median(vals) > 0.5 else "s")
                row[f"{sysname}_score"] = float(np.median(vals)) if len(vals) else np.nan
        rows.append(row)
    return pd.DataFrame(rows)


def recognition_summary(seg: pd.DataFrame, held_out: list[str], systems=SYSTEMS) -> dict:
    out = {}
    for sysname in systems:
        res = {"confusion": M.confusion(seg.label.tolist(), seg[sysname].tolist()),
               "macro_f1": round(M.macro_f1(seg.label.tolist(), seg[sysname].tolist()), 4),
               "none_rate": round(float((seg[sysname] == "none").mean()), 4)}
        res["per_speaker_f1"] = {
            spk: round(M.macro_f1(g.label.tolist(), g[sysname].tolist()), 4) for spk, g in seg.groupby("speaker_id")}
        ho = seg[seg.speaker_id.isin(held_out)]
        res["held_out_f1"] = round(M.macro_f1(ho.label.tolist(), ho[sysname].tolist()), 4)
        out[sysname] = res
    out["_counts"] = {"segments": len(seg), "s": int((seg.label == "s").sum()), "sh": int((seg.label == "sh").sum()),
                      "clips": int(seg.clip_id.nunique()), "speakers": int(seg.speaker_id.nunique())}
    return out


def feedback_summary(d: Data) -> dict:
    """Per system: frame answer rate and accuracy inside S/SH, steadiness within each sound, live onset delay."""
    out = {}
    for sysname in d.systems:
        answered, correct, sds, flips, delays, never = 0, 0, [], [], [], 0
        n_frames, n_seg = 0, 0
        for clip, ivs in _by_clip(d.man).items():
            f = d.frames(sysname, clip)
            t, ta, tr, an = f.t.values, f.t_avail.values, f.trace.values, f.answer.values
            for r in ivs:
                if r.label not in TARGETS:
                    continue
                n_seg += 1
                m = (t >= r.start_s) & (t <= r.end_s)
                n_frames += int(m.sum())
                a = an[m]
                answered += int((a != "").sum())
                correct += int((a == r.label).sum())
                v = tr[m]
                v = v[np.isfinite(v)]
                if len(v) >= 3:
                    sds.append(float(np.std(v)))
                    fr = M.flip_rate(a)
                    if not math.isnan(fr):
                        flips.append(fr)
                if sysname != "gen_offline":
                    w = (t >= r.start_s) & (t <= r.end_s + GRACE_S)
                    dl = M.onset_delay(ta[w], an[w], r.label, r.start_s, hold=1)
                    if math.isnan(dl):
                        never += 1
                    else:
                        delays.append(dl)
        res = {
            "frames_in_targets": n_frames,
            "answer_rate": round(answered / max(n_frames, 1), 4),
            "accuracy_when_answered": round(correct / max(answered, 1), 4),
            "within_sound_sd_median": round(float(np.nanmedian(sds)), 4) if sds else None,
            "flip_rate_median": round(float(np.nanmedian(flips)), 4) if flips else None,
            "segments_with_3plus_values": len(sds), "segments": n_seg,
        }
        if sysname == "gen_offline":
            res["onset_delay"] = "offline only: not a live result"
        else:
            res["onset_delay_ms"] = {
                "median": round(1000 * float(np.median(delays)), 1) if delays else None,
                "p90": round(1000 * float(np.percentile(delays, 90)), 1) if delays else None,
                "never_correct_rate": round(never / max(n_seg, 1), 4),
            }
        out[sysname] = res
    return out


def _by_clip(man: list[Interval]) -> dict[str, list[Interval]]:
    out: dict[str, list[Interval]] = {}
    for r in man:
        out.setdefault(r.clip_id, []).append(r)
    return out


def _label_at(ivs: list[Interval], t: float) -> str:
    for r in ivs:
        if r.start_s <= t < r.end_s:
            return r.label
    return "unlabeled"


def routing_summary(d: Data) -> dict:
    """Whole clips. Does the system fire on each labeled S/SH (coverage), and where else does it fire?
    Generalist: emitted s/sʰ/ʃ phones from greedy CTC decoding (what the app's phone strip uses).
    Acoustic: runs of >= 30 ms of 'known' (loud, hiss-dominated) frames."""
    out = {}
    total_dur: dict[str, float] = {}
    n_seg: dict[str, int] = {}
    for r in d.man:
        total_dur[r.label] = total_dur.get(r.label, 0.0) + r.dur_s
        n_seg[r.label] = n_seg.get(r.label, 0) + 1
    for name in ("gen_offline", "gen_live", "acoustic_gate"):
        covered, covered_right, false_by_cat = 0, 0, {}
        n_targets = 0
        for clip, ivs in _by_clip(d.man).items():
            if name == "acoustic_gate":
                f = d.ac[clip]
                runs = M.runs(f.known.values, MIN_RUN)
                tt = f.t.values - WIN_MS / 2000
                events = [(tt[a], tt[b - 1], "") for a, b in runs]
            else:
                p = d.phones.get("offline" if name == "gen_offline" else "live", {}).get(clip)
                events = [] if p is None else [
                    (row.start_s, row.end_s, "sh" if row.p == "ʃ" else "s")
                    for row in p.itertuples() if row.p in ("s", "sʰ", "ʃ")]
            targets = [r for r in ivs if r.label in TARGETS]
            n_targets += len(targets)
            for r in targets:
                hits = [e for e in events if M.overlaps(e[0], e[1], r.start_s, r.end_s, ROUTE_TOL_S)]
                covered += bool(hits)
                covered_right += any(e[2] in ("", r.label) for e in hits)
            for e in events:
                if any(M.overlaps(e[0], e[1], r.start_s, r.end_s, ROUTE_TOL_S) for r in targets):
                    continue
                cat = _label_at(ivs, (e[0] + e[1]) / 2)
                false_by_cat[cat] = false_by_cat.get(cat, 0) + 1
        non_target_min = sum(v for k, v in total_dur.items() if k not in TARGETS) / 60
        out[name] = {
            "coverage": round(covered / max(n_targets, 1), 4),
            "coverage_correct_class": round(covered_right / max(n_targets, 1), 4) if name != "acoustic_gate" else None,
            "false_activations_per_min_non_target": round(sum(false_by_cat.values()) / max(non_target_min, 1e-9), 2),
            "false_activations_per_100_segments": {
                k: round(100 * v / n_seg[k], 2) for k, v in sorted(false_by_cat.items(), key=lambda kv: -kv[1])
                if k in n_seg},
        }
    out["_targets"] = sum(n_seg.get(k, 0) for k in TARGETS)
    return out


def glide_and_sustained_summary(d: Data) -> dict:
    """Self-recording labels only: glides (direction, repeatability) and sustained S / SH (jitter)."""
    out: dict = {}
    for sysname in d.systems:
        res: dict = {"glides": [], "sustained": []}
        for clip, ivs in _by_clip(d.man).items():
            f = d.frames(sysname, clip)
            for r in ivs:
                m = (f.t.values >= r.start_s) & (f.t.values <= r.end_s)
                if r.label in ("glide_s_sh", "glide_sh_s"):
                    gd = M.glide_direction(f.t.values[m], f.trace.values[m])
                    want = 1 if r.label == "glide_s_sh" else -1
                    gd.update(clip_id=clip, take=r.take, label=r.label,
                              direction_ok=bool(np.sign(gd["delta"]) == want) if np.isfinite(gd["delta"]) else None)
                    res["glides"].append(gd)
                elif r.label in TARGETS and r.dur_s >= 0.5:
                    res["sustained"].append({"clip_id": clip, "label": r.label, "jitter": M.jitter(f.trace.values[m]),
                                             "flip_rate": M.flip_rate(f.answer.values[m]),
                                             "valid_share": float(np.isfinite(f.trace.values[m]).mean())})
        g = [x for x in res["glides"] if x["direction_ok"] is not None]
        res["glide_n"] = len(res["glides"])
        res["glide_direction_ok_rate"] = round(float(np.mean([x["direction_ok"] for x in g])), 3) if g else None
        for lab in ("glide_s_sh", "glide_sh_s"):  # repeatability: spread of net movement across takes
            ds = [x["delta"] for x in res["glides"] if x["label"] == lab and np.isfinite(x["delta"])]
            res[f"{lab}_delta_mean_sd"] = [round(float(np.mean(ds)), 3), round(float(np.std(ds)), 3)] if ds else None
        res["sustained_n"] = len(res["sustained"])
        out[sysname] = res
    return out


def routed_summary(d: Data) -> dict:
    """The routed pipeline: show an acoustic activation (>= 30 ms of gated hiss) only if the live generalist emits an
    s/sʰ/ʃ phone overlapping it (±40 ms). Coverage, false activations, and how long a viewer waits for the
    generalist's confirmation (labeled start -> first live frame with P(s)+P(ʃ) >= 0.5 shown on screen)."""
    total_dur: dict[str, float] = {}
    n_seg: dict[str, int] = {}
    for r in d.man:
        total_dur[r.label] = total_dur.get(r.label, 0.0) + r.dur_s
        n_seg[r.label] = n_seg.get(r.label, 0) + 1
    covered, n_targets, false_by_cat, confirm = 0, 0, {}, []
    never = 0
    for clip, ivs in _by_clip(d.man).items():
        f = d.ac[clip]
        tt = f.t.values - WIN_MS / 2000
        runs = [(tt[a], tt[b - 1]) for a, b in M.runs(f.known.values, MIN_RUN)]
        p = d.phones.get("live", {}).get(clip)
        gp = [] if p is None else [(row.start_s, row.end_s) for row in p.itertuples() if row.p in ("s", "sʰ", "ʃ")]
        routed = [e for e in runs if any(M.overlaps(e[0], e[1], a, b, ROUTE_TOL_S) for a, b in gp)]
        targets = [r for r in ivs if r.label in TARGETS]
        n_targets += len(targets)
        g = d.gen.get("live", {}).get(clip)
        for r in targets:
            covered += any(M.overlaps(e[0], e[1], r.start_s, r.end_s, ROUTE_TOL_S) for e in routed)
            if g is not None:
                m = (g.t.values >= r.start_s) & (g.t.values <= r.end_s + GRACE_S) & (g.s.values + g.sh.values >= GEN_ANSWER)
                if m.any():
                    confirm.append(float((g.t.values[m][0] + g.delay_ms.values[m][0] / 1000) - r.start_s))
                else:
                    never += 1
        for e in routed:
            if not any(M.overlaps(e[0], e[1], r.start_s, r.end_s, ROUTE_TOL_S) for r in targets):
                cat = _label_at(ivs, (e[0] + e[1]) / 2)
                false_by_cat[cat] = false_by_cat.get(cat, 0) + 1
    non_target_min = sum(v for k, v in total_dur.items() if k not in TARGETS) / 60
    return {
        "coverage": round(covered / max(n_targets, 1), 4),
        "false_activations_per_min_non_target": round(sum(false_by_cat.values()) / max(non_target_min, 1e-9), 2),
        "false_activations_per_100_segments": {
            k: round(100 * v / n_seg[k], 2) for k, v in sorted(false_by_cat.items(), key=lambda kv: -kv[1]) if k in n_seg},
        "confirmation_delay_ms": {"median": round(1000 * float(np.median(confirm)), 1) if confirm else None,
                                  "p90": round(1000 * float(np.percentile(confirm, 90)), 1) if confirm else None,
                                  "never_confirmed_rate": round(never / max(n_targets, 1), 4)},
        "class_accuracy": "class comes from whichever system is chosen to decide it; see recognition",
    }
