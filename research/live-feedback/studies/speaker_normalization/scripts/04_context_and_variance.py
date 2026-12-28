"""Phase 1 step 5 and secondary question 2: how much of the variability in a segment's centroid is speaker, sound
class, phonetic context, and residual? Where do the calibrated rule's remaining errors come from?

Unit of analysis: one S or SH segment (test speakers' non-enrolment clips), summarised by the median centroid of its
gated ("known") frames. Descriptive only: sums of squares and group means, no fitted classifier.

Outputs: results/variance_decomposition.json, results/context_effects.csv, results/rule_cal_errors_by_context.csv
"""
from __future__ import annotations

import json

import numpy as np
import pandas as pd

from common import RES, load_manifest, write_json

seg = pd.read_csv(RES / "segments_verified.csv")
man = load_manifest().sort_values(["clip_id", "start_s"]).reset_index(drop=True)
man["prev_ph"] = man.groupby("clip_id").prompt.shift(1).fillna("pau")
man["next_ph"] = man.groupby("clip_id").prompt.shift(-1).fillna("pau")
seg = seg.merge(man[["clip_id", "start_s", "prompt", "prev_ph", "next_ph"]], on=["clip_id", "start_s", "prompt"],
                how="left")
ROUNDED = {"uw", "uh", "ow", "ao", "oy", "w", "r", "er", "axr"}   # lip rounding / protrusion (r is often rounded)
FRONT_HIGH = {"iy", "ih", "y", "ey"}
SIB = {"s", "sh", "z", "zh", "ch", "jh"}


def ctx(r):
    if r.label == "s" and r.next_ph in ("sh", "zh", "ch", "jh", "y"):
        return "s_before_postalveolar_or_y"
    if r.next_ph in ROUNDED or r.prev_ph in ROUNDED:
        return "rounded_neighbour"
    if r.next_ph in ("p", "t", "k"):
        return "before_voiceless_stop"
    if r.next_ph in FRONT_HIGH or r.prev_ph in FRONT_HIGH:
        return "front_high_neighbour"
    if r.next_ph == "pau" or r.prev_ph == "pau":
        return "next_to_pause"
    return "other"


seg["context"] = seg.apply(ctx, axis=1)
seg["short"] = seg.dur_ms < 60
d = seg.dropna(subset=["med_centroid"]).copy()
y = d.med_centroid.values
grand = y.mean()
SS_tot = ((y - grand) ** 2).sum()


def ss_between(df, keys):
    m = df.groupby(keys).med_centroid.transform("mean")
    return float(((m - df.med_centroid.mean()) ** 2).sum())


ss_class = ss_between(d, "label")
ss_spk_class = ss_between(d, ["speaker_id", "label"])
ss_spk_class_ctx = ss_between(d, ["speaker_id", "label", "context"])
dec = {"unit": "segment median centroid (Hz) of gated frames; test speakers' non-enrolment clips",
       "n_segments": int(len(d)),
       "share_of_variance": {
           "class_only (S vs SH)": ss_class / SS_tot,
           "speaker_and_speaker_x_class, beyond class": (ss_spk_class - ss_class) / SS_tot,
           "context within speaker x class (6 coarse categories)": (ss_spk_class_ctx - ss_spk_class) / SS_tot,
           "residual (token-to-token, alignment error, measurement noise)": 1 - ss_spk_class_ctx / SS_tot},
       "note": "sequential sums of squares (order: class, speaker, context); shares depend on order and on the "
               "unbalanced design; read them as rough magnitudes, not as causal attributions. Speaker here bundles "
               "anatomy, habitual articulation, dialect AND recording chain: with one session per speaker these "
               "cannot be separated."}
# within each class separately: between-speaker vs within-speaker
for lab in ("s", "sh"):
    dd = d[d.label == lab]
    tot = ((dd.med_centroid - dd.med_centroid.mean()) ** 2).sum()
    dec[f"within_{lab}: between-speaker share"] = ss_between(dd, "speaker_id") / tot
    dec[f"within_{lab}: between-speaker SD of speaker means (Hz)"] = float(dd.groupby("speaker_id").med_centroid.mean().std())
    dec[f"within_{lab}: median within-speaker SD (Hz)"] = float(dd.groupby("speaker_id").med_centroid.std().median())
write_json(dec, "variance_decomposition.json")
print(json.dumps(dec, indent=1))

# context effect: within speaker & class, deviation of context mean from the speaker-class mean (in Hz) and in
# units of that speaker's S-SH median distance
d["spk_cls_mean"] = d.groupby(["speaker_id", "label"]).med_centroid.transform("mean")
contrast = d.groupby(["speaker_id", "label"]).med_centroid.median().unstack()
contrast = (contrast.s - contrast.sh).rename("contrast_hz")
d = d.join(contrast, on="speaker_id")
d["dev_hz"] = d.med_centroid - d.spk_cls_mean
d["dev_contrast_units"] = d.dev_hz / d.contrast_hz
ce = (d.groupby(["label", "context"]).agg(n=("dev_hz", "size"), mean_dev_hz=("dev_hz", "mean"),
                                           mean_dev_contrast_units=("dev_contrast_units", "mean"),
                                           n_speakers_same_sign=("dev_hz", lambda v: 0))
      .reset_index())
# consistency across speakers: in how many of the 7 speakers does the context shift go the same way as pooled?
per = d.groupby(["label", "context", "speaker_id"]).dev_hz.mean().reset_index()
for i, r in ce.iterrows():
    p = per[(per.label == r.label) & (per.context == r.context)].dev_hz
    ce.loc[i, "n_speakers_same_sign"] = int((np.sign(p) == np.sign(r.mean_dev_hz)).sum())
    ce.loc[i, "n_speakers_with_context"] = int(len(p))
ce.to_csv(RES / "context_effects.csv", index=False)
print(ce.round(3))

# errors of the calibrated rule by context and duration
seg["err_rule_cal"] = (seg.rule_cal != seg.label)
seg["err_rule"] = (seg.rule != seg.label)
er = (seg.groupby(["label", "context"]).agg(n=("err_rule_cal", "size"), err_rule_cal=("err_rule_cal", "mean"),
                                             err_rule=("err_rule", "mean")).reset_index())
er2 = seg.groupby(["label", "short"]).agg(n=("err_rule_cal", "size"), err_rule_cal=("err_rule_cal", "mean")).reset_index()
er.to_csv(RES / "rule_cal_errors_by_context.csv", index=False)
print(er.round(3))
print(er2.round(3))
print("share of all rule_cal errors that are S before a postalveolar/y:",
      round(float((seg.err_rule_cal & (seg.context == "s_before_postalveolar_or_y")).sum() / seg.err_rule_cal.sum()), 3))
seg.to_csv(RES / "segments_with_context.csv", index=False)
