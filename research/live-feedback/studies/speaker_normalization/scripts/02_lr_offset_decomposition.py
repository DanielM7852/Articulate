"""Phase 1, step 5: WHY does the population logistic regression fail on awb, rms and slt while ranking their segments
almost perfectly (within-speaker AUC > 0.98)?

No model is trained here. The fold's LR weights are read from results/folds.json. The StandardScaler statistics
(mean and SD of each feature over the fold's train + tune frames) are recomputed exactly as fricatives/specialist.py
builds that training table; they are descriptive statistics, not a fit. The intercept is then recovered as
logit(p_lr) - sum_j w_j z_j for each test frame (constant up to the 3-decimal rounding of the saved weights).

Output: results/lr_contributions.csv - per test speaker and true class, the mean contribution (in logit units) of
each feature, i.e. w_j * (x_j - mu_j) / sd_j, plus the intercept. A positive contribution pushes towards SH.
"""
from __future__ import annotations

import numpy as np
import pandas as pd

from common import RES, SPEAKERS, enrol_clip_set, folds, load_acoustic, load_manifest, load_specialist

BASE = ["centroid", "spread", "hf_frac", "fric_frac", "level_db"]
man = load_manifest()
ac = load_acoustic(["clip_id", "speaker_id", "seg_label"] + BASE)
ac["enrol"] = ac.clip_id.isin(enrol_clip_set(ac, man))
sp = load_specialist(["clip_id", "speaker_id", "seg_label", "known", "p_lr"] + BASE)

rows, icpt = [], {}
for f in folds():
    test, tune, train = f["test"], f["tune"], f["train"]
    g = f["gate"]
    known = (ac.level_db >= g["level_min_db"]) & (ac.fric_frac >= g["fric_frac_min"])
    tgt = known & ac.seg_label.isin(["s", "sh"])
    tr = ac[tgt & ac.speaker_id.isin(train)]
    tu = ac[tgt & (ac.speaker_id == tune) & ~ac.enrol]
    fit = pd.concat([tr, tu])
    mu, sd = fit[BASE].mean(), fit[BASE].std(ddof=0)          # StandardScaler uses the population SD
    w = pd.Series(f["lr"]["weights"])[BASE]
    te = sp[(sp.speaker_id == test) & sp.known & sp.seg_label.isin(["s", "sh"])].copy()
    z = (te[BASE] - mu) / sd
    contrib = z * w
    p = te.p_lr.clip(1e-9, 1 - 1e-9)
    b = np.log(p / (1 - p)) - contrib.sum(axis=1)
    icpt[test] = (float(b.median()), float(b.std()))
    contrib["intercept"] = b.median()
    contrib["seg_label"] = te.seg_label.values
    m = contrib.groupby("seg_label").mean()
    # the training population's own mean contribution per class, for reference
    zt = (fit[BASE] - mu) / sd * w
    zt["seg_label"] = fit.seg_label.values
    mt = zt.groupby("seg_label").mean()
    for lab in ("s", "sh"):
        r = {"speaker": test, "label": lab, **{f"c_{k}": m.loc[lab, k] for k in BASE},
             "intercept": m.loc[lab, "intercept"], "total_logit": m.loc[lab, BASE + ["intercept"]].sum(),
             **{f"train_c_{k}": mt.loc[lab, k] for k in BASE},
             **{f"raw_median_{k}": te.loc[te.seg_label == lab, k].median() for k in BASE},
             **{f"train_median_{k}": fit.loc[fit.seg_label == lab, k].median() for k in BASE},
             **{f"w_{k}": w[k] for k in BASE}, "tune_speaker": tune}
        rows.append(r)
out = pd.DataFrame(rows)
out.to_csv(RES / "lr_contributions.csv", index=False)
print("recovered intercept (median, SD across frames; SD should be small):", {k: tuple(round(x, 3) for x in v) for k, v in icpt.items()})
with pd.option_context("display.width", 220, "display.max_columns", 30):
    print(out[["speaker", "label"] + [f"c_{k}" for k in BASE] + ["intercept", "total_logit"]].round(2))
    print(out[["speaker", "label"] + [f"raw_median_{k}" for k in BASE]].round(3))
    print(out[["speaker", "label"] + [f"train_median_{k}" for k in BASE]].round(3))
