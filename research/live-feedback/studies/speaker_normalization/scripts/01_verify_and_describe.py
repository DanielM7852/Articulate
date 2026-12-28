"""Phase 1, steps 1-4 and 7: verify the preliminary segment-level results, then describe the S/SH centroid
distributions per speaker (raw and calibrated), the gate, and uncertainty with speaker- and clip-aware bootstraps.

Outputs (studies/speaker_normalization/results/):
  segments_verified.csv        one row per S/SH segment of the test speakers' non-enrolment clips: decisions per system
  f1_verification.json         pooled / per-speaker macro F1, confusion, precision/recall, none-rate per system
  per_speaker_centroid_stats.csv   frame- and segment-level descriptive statistics, raw and calibrated
  gate_by_label.csv            share of frames the gate lets through ("known"), per speaker and true label
  bootstrap_f1.json            clip-cluster bootstrap CIs per speaker, speaker-level bootstrap CIs pooled, paired diffs
"""
from __future__ import annotations

import json

import numpy as np
import pandas as pd

from common import (SPEAKERS, SYSTEMS, RES, auc, cohens_d, confusion, f1, folds, frames_in_segments,
                    load_manifest, load_specialist, overlap_coef, seg_decide, target_segments, write_json,
                    youden_threshold)

rng = np.random.default_rng(20261220)

man = load_manifest()
cols = ["clip_id", "speaker_id", "t", "seg_label", "label_c", "known", "level_db", "fric_frac", "centroid",
        "spread", "hf_frac", "centroid_cal", "hf_frac_cal"] + list(SYSTEMS.values())
sp = load_specialist(cols)
clips = set(sp.clip_id.unique())
segs = target_segments(man, clips)
fs = frames_in_segments(sp, segs)

# ---------------------------------------------------------------- 1. verify segment-level F1 -------------------
for name, col in SYSTEMS.items():
    segs[name] = seg_decide(fs, segs, col).values
# also the raw centroid median per segment (known frames only) for AUC work
known_fs = fs[fs.known]
for c in ("centroid", "centroid_cal", "spread", "hf_frac", "position", "position_cal", "p_lr", "p_lr_cal",
          "p_lr_bands"):
    segs[f"med_{c}"] = known_fs.groupby("seg_uid")[c].median().reindex(segs.seg_uid).values
segs["n_frames"] = fs.groupby("seg_uid").size().reindex(segs.seg_uid).fillna(0).astype(int).values
segs["n_known"] = known_fs.groupby("seg_uid").size().reindex(segs.seg_uid).fillna(0).astype(int).values
segs["dur_ms"] = 1000 * (segs.end_s - segs.start_s)
segs.to_csv(RES / "segments_verified.csv", index=False)


def prf(true, pred, c):
    tp = sum((t == c) and (p == c) for t, p in zip(true, pred))
    fp = sum((t != c) and (p == c) for t, p in zip(true, pred))
    fn = sum((t == c) and (p != c) for t, p in zip(true, pred))
    return {"precision": tp / (tp + fp) if tp + fp else 0.0, "recall": tp / (tp + fn) if tp + fn else 0.0}


ver = {"counts": {"segments": len(segs), "s": int((segs.label == "s").sum()), "sh": int((segs.label == "sh").sum()),
                  "clips": int(segs.clip_id.nunique()),
                  "per_speaker": segs.groupby(["speaker_id", "label"]).size().unstack().to_dict(orient="index")}}
for name in SYSTEMS:
    r = {"pooled_f1": round(f1(segs.label, segs[name]), 4),
         "none_rate": round(float((segs[name] == "none").mean()), 4),
         "per_speaker_f1": {s: round(f1(g.label, g[name]), 4) for s, g in segs.groupby("speaker_id")},
         "per_speaker": {}}
    for s, g in segs.groupby("speaker_id"):
        r["per_speaker"][s] = {"confusion": confusion(g.label.tolist(), g[name].tolist()),
                               **{f"{c}_{k}": round(v, 4) for c in ("s", "sh")
                                  for k, v in prf(g.label.tolist(), g[name].tolist(), c).items()}}
    r["pooled_confusion"] = confusion(segs.label.tolist(), segs[name].tolist())
    ver[name] = r
write_json(ver, "f1_verification.json")
print("pooled F1:", {k: ver[k]["pooled_f1"] for k in SYSTEMS})
print(pd.DataFrame({k: ver[k]["per_speaker_f1"] for k in SYSTEMS}).T)

# ---------------------------------------------------------------- 2. per-speaker distribution statistics -------
fold_by_test = {f["test"]: f for f in folds()}
rows = []
clean = sp[sp.known & sp.seg_label.isin(["s", "sh"])]          # window fully inside one S or SH interval, gated
for spk in SPEAKERS:
    d = clean[clean.speaker_id == spk]
    sg = segs[(segs.speaker_id == spk)]
    f = fold_by_test[spk]
    pop_thr = (f["population_anchors"]["c_s"] + f["population_anchors"]["c_sh"]) / 2
    en_thr = (f["enrolment_anchors"]["c_s"] + f["enrolment_anchors"]["c_sh"]) / 2
    for feat, lo, hi in (("centroid", 1000, 8000), ("centroid_cal", -3, 3)):
        a, b = d.loc[d.seg_label == "s", feat].values, d.loc[d.seg_label == "sh", feat].values
        sa = sg.loc[sg.label == "s", f"med_{feat}"].dropna().values
        sb = sg.loc[sg.label == "sh", f"med_{feat}"].dropna().values
        thr, ba = youden_threshold(a, b)
        sthr, sba = youden_threshold(sa, sb)
        row = {"speaker": spk, "feature": feat, "n_frames_s": len(a), "n_frames_sh": len(b),
               "n_segs_s": len(sa), "n_segs_sh": len(sb),
               "mean_s": a.mean(), "mean_sh": b.mean(), "median_s": np.median(a), "median_sh": np.median(b),
               "sd_s": a.std(ddof=1), "sd_sh": b.std(ddof=1),
               "iqr_s": np.subtract(*np.percentile(a, [75, 25])), "iqr_sh": np.subtract(*np.percentile(b, [75, 25])),
               "cohens_d_frames": cohens_d(a, b), "ovl_frames": overlap_coef(a, b, lo, hi),
               "auc_frames": auc(a, b),          # P(S centroid > SH centroid)
               "auc_segments": auc(sa, sb), "cohens_d_segments": cohens_d(sa, sb),
               "ovl_segments": overlap_coef(sa, sb, lo, hi, bins=60),
               "diag_best_thr_frames": thr, "diag_best_balacc_frames": ba,
               "diag_best_thr_segments": sthr, "diag_best_balacc_segments": sba}
        if feat == "centroid":
            row.update(population_thr=pop_thr, enrolment_thr=en_thr,
                       pop_thr_error_in_contrast_units=(pop_thr - (np.median(a) + np.median(b)) / 2)
                       / (np.median(a) - np.median(b)),
                       enrol_thr_error_in_contrast_units=(en_thr - (np.median(a) + np.median(b)) / 2)
                       / (np.median(a) - np.median(b)))
        rows.append(row)
stats = pd.DataFrame(rows)
stats.to_csv(RES / "per_speaker_centroid_stats.csv", index=False)
with pd.option_context("display.width", 250, "display.max_columns", 40):
    print(stats.round(3))

# AUC invariance check: centroid_cal is an affine map of centroid within a speaker -> AUCs must be identical.
inv = stats.pivot(index="speaker", columns="feature", values="auc_frames")
print("max |AUC(raw) - AUC(cal)| frames:", float((inv.centroid - inv.centroid_cal).abs().max()))
# clipped position (0..1) creates ties -> AUC can only fall; the segment decision is unaffected (clip is monotone)
auc_pos = {}
for spk in SPEAKERS:
    sg = segs[segs.speaker_id == spk]
    auc_pos[spk] = {
        "seg_auc_centroid": auc(sg.loc[sg.label == "s", "med_centroid"], sg.loc[sg.label == "sh", "med_centroid"]),
        "seg_auc_centroid_cal": auc(sg.loc[sg.label == "s", "med_centroid_cal"], sg.loc[sg.label == "sh", "med_centroid_cal"]),
        "seg_auc_position_cal(1-)": auc(-sg.loc[sg.label == "s", "med_position_cal"], -sg.loc[sg.label == "sh", "med_position_cal"]),
        "seg_auc_p_lr": auc(-sg.loc[sg.label == "s", "med_p_lr"], -sg.loc[sg.label == "sh", "med_p_lr"]),
        "seg_auc_p_lr_bands": auc(-sg.loc[sg.label == "s", "med_p_lr_bands"], -sg.loc[sg.label == "sh", "med_p_lr_bands"]),
        "seg_auc_p_lr_cal": auc(-sg.loc[sg.label == "s", "med_p_lr_cal"], -sg.loc[sg.label == "sh", "med_p_lr_cal"]),
    }
auc_tab = pd.DataFrame(auc_pos).T
auc_tab.to_csv(RES / "segment_auc_by_system.csv")
print(auc_tab.round(4))

# ---------------------------------------------------------------- 3. gate behaviour -----------------------------
g = sp.assign(lab=np.where(sp.seg_label != "", sp.seg_label, "straddle:" + sp.label_c))
gate = (g[g.seg_label != ""].groupby(["speaker_id", "seg_label"]).known.mean().unstack().round(4))
gate.to_csv(RES / "gate_by_label.csv")
print(gate)
segs_none = segs.groupby(["speaker_id", "label"]).apply(lambda x: float((x.n_known == 0).mean())).unstack()
segs_none.to_csv(RES / "segments_with_no_known_frame.csv")
print("share of target segments with zero gated frames\n", segs_none.round(4))
# segment durations and number of frames
print(segs.groupby(["speaker_id", "label"]).dur_ms.median().unstack())

# ---------------------------------------------------------------- 4. uncertainty --------------------------------
# Vectorised: per clip, the six confusion counts (TP/FP/FN for s and for sh) per system. A bootstrap resample is a
# vector of clip multiplicities; summed counts give macro F1 exactly as fricatives.metrics.macro_f1 would.
B = 2000
systems = list(SYSTEMS)
clip_ids = segs.clip_id.values
uclips, cidx = np.unique(clip_ids, return_inverse=True)
clip_spk = pd.Series(segs.speaker_id.values, index=clip_ids).groupby(level=0).first().reindex(uclips).values


def clip_counts(pred: np.ndarray) -> np.ndarray:
    t = segs.label.values
    cols = []
    for c in ("s", "sh"):
        cols += [(t == c) & (pred == c), (t != c) & (pred == c), (t == c) & (pred != c)]
    X = np.stack(cols, 1).astype(float)
    return np.stack([np.bincount(cidx, X[:, j], minlength=len(uclips)) for j in range(6)], 1)   # [clips, 6]


def f1_from(C: np.ndarray) -> np.ndarray:
    """C: [..., 6] summed counts -> macro F1 [...]"""
    out = []
    for k in (0, 3):
        tp, fp, fn = C[..., k], C[..., k + 1], C[..., k + 2]
        with np.errstate(invalid="ignore", divide="ignore"):
            pr = np.where(tp + fp > 0, tp / (tp + fp), 0.0)
            rc = np.where(tp + fn > 0, tp / (tp + fn), 0.0)
            out.append(np.where(pr + rc > 0, 2 * pr * rc / (pr + rc), 0.0))
    return (out[0] + out[1]) / 2


CC = {s: clip_counts(segs[s].values) for s in systems}
for s in systems:  # sanity: identical to the reference implementation
    assert abs(f1_from(CC[s].sum(0)) - ver[s]["pooled_f1"]) < 1e-4


def ci(v):
    return [round(float(np.percentile(v, 2.5)), 4), round(float(np.percentile(v, 97.5)), 4)]


boot = {"method": {"per_speaker": "clip-cluster bootstrap within speaker (resample that speaker's clips with "
                                  "replacement), 2000 resamples, percentile 95% CI",
                   "pooled": "two-stage bootstrap: resample the 7 speakers with replacement, then clips within each "
                             "chosen speaker; 2000 resamples; macro F1 over the pooled resampled segments",
                   "warning": "with 7 speakers the speaker-level interval is itself unreliable (it cannot reflect "
                              "speakers unlike any of the 7); treat it as a lower bound on real uncertainty"},
        "per_speaker": {}, "pooled": {}, "paired_pooled": {}}
spk_clips = {s: np.where(clip_spk == s)[0] for s in SPEAKERS}


def resample_weights(spk_list):
    w = np.zeros(len(uclips))
    for spk in spk_list:
        ids = spk_clips[spk]
        np.add.at(w, rng.choice(ids, len(ids), replace=True), 1)
    return w


Wspk = {spk: np.stack([resample_weights([spk]) for _ in range(B)]) for spk in SPEAKERS}
for spk in SPEAKERS:
    bb = {s: f1_from(Wspk[spk] @ CC[s]) for s in systems}
    boot["per_speaker"][spk] = {s: {"f1": ver[s]["per_speaker_f1"][spk], "ci95": ci(bb[s])} for s in systems}
    boot["per_speaker"][spk]["rule_cal_minus_rule_ci95"] = ci(bb["rule_cal"] - bb["rule"])
    boot["per_speaker"][spk]["lr_cal_minus_lr_ci95"] = ci(bb["lr_cal"] - bb["lr"])
    boot["per_speaker"][spk]["n_clips"] = int(len(spk_clips[spk]))
W = np.stack([resample_weights(rng.choice(SPEAKERS, len(SPEAKERS), replace=True)) for _ in range(B)])
pooled = {s: f1_from(W @ CC[s]) for s in systems}
for s in systems:
    boot["pooled"][s] = {"pooled_f1": ver[s]["pooled_f1"], "ci95": ci(pooled[s]),
                         "mean_of_speaker_f1": round(float(np.mean(list(ver[s]["per_speaker_f1"].values()))), 4)}
from math import comb
for a, b in (("rule_cal", "rule"), ("lr_cal", "lr"), ("lr", "rule"), ("lr_cal", "rule_cal"), ("lr_bands", "lr")):
    dlt = pooled[a] - pooled[b]
    wins = sum(ver[a]["per_speaker_f1"][s] > ver[b]["per_speaker_f1"][s] for s in SPEAKERS)
    p_two = min(1.0, 2 * min(sum(comb(7, k) for k in range(wins, 8)), sum(comb(7, k) for k in range(0, wins + 1))) / 128)
    boot["paired_pooled"][f"{a}_minus_{b}"] = {
        "observed": round(ver[a]["pooled_f1"] - ver[b]["pooled_f1"], 4), "ci95": ci(dlt),
        "share_of_resamples_le_0": round(float((dlt <= 0).mean()), 4),
        "speakers_where_first_better": f"{wins}/7", "exact_sign_test_two_sided_p": round(p_two, 4)}
write_json(boot, "bootstrap_f1.json")
print(json.dumps(boot["pooled"], indent=0))
print(json.dumps(boot["paired_pooled"], indent=0))
print(json.dumps({k: {s: v[s] for s in ("rule", "rule_cal", "lr", "lr_cal")} for k, v in boot["per_speaker"].items()}, indent=0))
