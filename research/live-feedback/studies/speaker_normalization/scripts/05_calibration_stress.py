"""Phase 1 step 6: what does the enrolment calibration actually do, and when does it mislead?

A. Enrolment size. The pipeline uses 20 clips (~60 s of read speech containing SH). Re-draw the enrolment from k of
   those 20 clips (k = 1, 2, 3, 5, 10, 20; 300 random draws each) and re-score the calibrated rule on the same
   non-enrolment segments. Only the anchors change; nothing is trained.
B. Noise amplification. Within-class SD of the calibrated centroid = SD(Hz) / (speaker's S-SH distance in Hz).
C. SYNTHETIC stress test (illustrative, NOT evidence about any real learner, deaf or hearing): emulate a learner
   whose /s/ is produced partway towards /ʃ/. Every S frame's centroid (enrolment AND evaluation) is moved towards
   the speaker's SH median by a fraction lam of the speaker's own S-SH distance. SH frames are untouched.
   Compare what two displays would show for the learner's /s/:
     population anchors (fold's training speakers; no personal reference)  vs  personal enrolment anchors.
   Case C1: the learner enrols with the same shifted /s/ (the realistic case: they cannot produce the target).
   Case C2: the enrolment was made with correct sounds (e.g. a clinician-verified session) and only later
            productions drift. (Shows calibration is not inherently concealing: it depends on what it is anchored to.)

Outputs: results/enrolment_size.csv, results/noise_amplification.csv, results/stress_shifted_s.csv
"""
from __future__ import annotations

import numpy as np
import pandas as pd

from common import (RES, SPEAKERS, enrol_clip_set, f1, folds, load_acoustic, load_manifest, write_json)

rng = np.random.default_rng(7)
man = load_manifest()
ac = load_acoustic(["clip_id", "speaker_id", "seg_label", "level_db", "fric_frac", "centroid"])
enrol = enrol_clip_set(ac, man)
ac["enrol"] = ac.clip_id.isin(enrol)
seg = pd.read_csv(RES / "segments_verified.csv")
F = {f["test"]: f for f in folds()}


def decide(med_c, c_s, c_sh):
    pos = np.clip((c_s - med_c) / (c_s - c_sh), 0, 1)
    return np.where(np.isnan(med_c), "none", np.where(pos > 0.5, "sh", "s"))


# sanity: the full enrolment reproduces the pipeline's rule_cal decisions
chk = {}
for spk in SPEAKERS:
    sg = seg[seg.speaker_id == spk]
    a = F[spk]["enrolment_anchors"]
    chk[spk] = round(float((decide(sg.med_centroid.values, a["c_s"], a["c_sh"]) == sg.rule_cal.values).mean()), 4)
print("agreement of re-derived rule_cal with pipeline (should be ~1):", chk)

# ---------------- A. enrolment size
rows = []
for spk in SPEAKERS:
    g = F[spk]["gate"]
    e = ac[(ac.speaker_id == spk) & ac.enrol & ac.seg_label.isin(["s", "sh"])
           & (ac.level_db >= g["level_min_db"]) & (ac.fric_frac >= g["fric_frac_min"])]
    by_clip = {c: d for c, d in e.groupby("clip_id")}
    clips = sorted(by_clip)
    sg = seg[seg.speaker_id == spk]
    for k in (1, 2, 3, 5, 10, 20):
        for b in range(300 if k < 20 else 1):
            pick = clips if k == 20 else list(rng.choice(clips, k, replace=False))
            d = pd.concat([by_clip[c] for c in pick])
            cs, csh = d[d.seg_label == "s"].centroid.median(), d[d.seg_label == "sh"].centroid.median()
            if not (np.isfinite(cs) and np.isfinite(csh)):
                rows.append({"speaker": spk, "k_clips": k, "draw": b, "f1": np.nan, "c_s": cs, "c_sh": csh,
                             "n_s": int((d.seg_label == 's').sum()), "n_sh": int((d.seg_label == 'sh').sum())})
                continue
            rows.append({"speaker": spk, "k_clips": k, "draw": b, "c_s": cs, "c_sh": csh,
                         "n_s": int((d.seg_label == "s").sum()), "n_sh": int((d.seg_label == "sh").sum()),
                         "f1": f1(sg.label, decide(sg.med_centroid.values, cs, csh))})
es = pd.DataFrame(rows)
es.to_csv(RES / "enrolment_size_draws.csv", index=False)
summ = (es.groupby(["speaker", "k_clips"]).agg(f1_median=("f1", "median"), f1_p05=("f1", lambda v: np.nanpercentile(v, 5)),
                                                mid_sd_hz=("c_s", lambda v: 0), n_s_median=("n_s", "median"),
                                                n_sh_median=("n_sh", "median"),
                                                missing_class=("f1", lambda v: float(np.isnan(v).mean())))
        .reset_index())
mid = es.assign(mid=(es.c_s + es.c_sh) / 2).groupby(["speaker", "k_clips"]).mid.std().reset_index(drop=True)
summ["mid_sd_hz"] = mid.values
summ.to_csv(RES / "enrolment_size.csv", index=False)
print(summ.pivot(index="speaker", columns="k_clips", values="f1_median").round(3))
print(summ.pivot(index="speaker", columns="k_clips", values="f1_p05").round(3))
print(summ.pivot(index="speaker", columns="k_clips", values="mid_sd_hz").round(0))

# ---------------- B. noise amplification
stats = pd.read_csv(RES / "per_speaker_centroid_stats.csv")
raw = stats[stats.feature == "centroid"].set_index("speaker")
cal = stats[stats.feature == "centroid_cal"].set_index("speaker")
na = pd.DataFrame({"contrast_hz_eval_medians": raw.median_s - raw.median_sh,
                   "within_sd_s_hz": raw.sd_s, "within_sd_sh_hz": raw.sd_sh,
                   "within_sd_s_cal_units": cal.sd_s, "within_sd_sh_cal_units": cal.sd_sh,
                   "frame_auc": raw.auc_frames})
na.to_csv(RES / "noise_amplification.csv")
print(na.round(3))

# ---------------- C. synthetic stress test
rows = []
for spk in SPEAKERS:
    sg = seg[(seg.speaker_id == spk) & seg.med_centroid.notna()]
    f = F[spk]
    g = f["gate"]
    e = ac[(ac.speaker_id == spk) & ac.enrol & ac.seg_label.isin(["s", "sh"])
           & (ac.level_db >= g["level_min_db"]) & (ac.fric_frac >= g["fric_frac_min"])]
    es_, esh_ = e[e.seg_label == "s"].centroid.values, e[e.seg_label == "sh"].centroid.values
    cs0, csh0 = np.median(es_), np.median(esh_)
    dist = cs0 - csh0
    pa = f["population_anchors"]
    for lam in np.round(np.arange(0, 1.01, 0.1), 2):
        shift = -lam * dist                      # move /s/ down towards /ʃ/
        s_eval = sg[sg.label == "s"].med_centroid.values + shift
        sh_eval = sg[sg.label == "sh"].med_centroid.values
        for case in ("C1_enrol_with_shifted_s", "C2_enrol_with_correct_s"):
            cs = np.median(es_ + shift) if case.startswith("C1") else cs0
            pos_cal = np.clip((cs - s_eval) / (cs - csh0), 0, 1) if cs != csh0 else np.full(len(s_eval), np.nan)
            pos_pop = np.clip((pa["c_s"] - s_eval) / (pa["c_s"] - pa["c_sh"]), 0, 1)
            # raw (unclipped) calibrated coordinate: how far apart the learner's S and SH LOOK after calibration
            cal_s = (s_eval - (cs + csh0) / 2) / (cs - csh0) if cs != csh0 else np.full(len(s_eval), np.nan)
            cal_sh = (sh_eval - (cs + csh0) / 2) / (cs - csh0) if cs != csh0 else np.full(len(sh_eval), np.nan)
            rows.append({"speaker": spk, "lam": lam, "case": case,
                         "true_s_sh_distance_hz": float(np.median(s_eval) - np.median(sh_eval)),
                         "s_shown_position_population_median": float(np.median(pos_pop)),
                         "s_shown_position_personal_median": float(np.nanmedian(pos_cal)),
                         "s_called_sh_population": float(np.mean(pos_pop > 0.5)),
                         "s_called_sh_personal": float(np.nanmean(pos_cal > 0.5)),
                         "displayed_s_sh_gap_personal_units": float(np.nanmedian(cal_s) - np.nanmedian(cal_sh)),
                         "displayed_s_sh_gap_population_units": float((np.median(s_eval) - np.median(sh_eval))
                                                                      / (pa["c_s"] - pa["c_sh"]))})
st = pd.DataFrame(rows)
st.to_csv(RES / "stress_shifted_s.csv", index=False)
with pd.option_context("display.width", 220, "display.max_columns", 20):
    print(st.groupby(["case", "lam"])[["true_s_sh_distance_hz", "s_shown_position_population_median",
                                         "s_shown_position_personal_median", "s_called_sh_population",
                                         "s_called_sh_personal", "displayed_s_sh_gap_personal_units"]].median().round(3))
write_json({"rule_cal_rederivation_agreement": chk}, "calibration_stress_meta.json")
