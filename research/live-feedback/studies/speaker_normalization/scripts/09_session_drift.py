"""Within-session drift: ARCTIC set A (arctic_a*) is typically recorded in the morning and set B (arctic_b*) in the
afternoon (Kominek & Black 2003 tech report). Enrolment clips are the first 20 SH clips by id, i.e. from early set A.
Compare each speaker's S and SH segment-median centroids in enrolment clips vs non-enrolment set A vs set B.
Output: results/session_drift.csv"""
from __future__ import annotations

import pandas as pd

from common import RES, SPEAKERS, enrol_clip_set, folds, frames_in_segments, load_acoustic, load_manifest, target_segments

F = {f["test"]: f for f in folds()}
man = load_manifest()
ac = load_acoustic(["clip_id", "speaker_id", "t", "level_db", "fric_frac", "centroid"])
en = enrol_clip_set(ac, man)
segs = target_segments(man, set(ac.clip_id))
fs = frames_in_segments(ac, segs)
rows = []
for spk in SPEAKERS:
    g = F[spk]["gate"]
    d = fs[(fs.speaker_id == spk) & (fs.level_db >= g["level_min_db"]) & (fs.fric_frac >= g["fric_frac_min"])]
    med = d.groupby("seg_uid").centroid.median()
    s = segs[segs.speaker_id == spk].assign(med=lambda x: x.seg_uid.map(med))
    s["part"] = s.clip_id.map(lambda c: "enrolment" if c in en else ("setA_other" if "_arctic_a" in c else "setB"))
    m = s.groupby(["part", "label"]).med.median().unstack()
    n = s.groupby(["part", "label"]).size().unstack()
    for part in m.index:
        rows.append({"speaker": spk, "part": part, "s_median": m.loc[part, "s"], "sh_median": m.loc[part, "sh"],
                     "midpoint": (m.loc[part, "s"] + m.loc[part, "sh"]) / 2, "n_s": n.loc[part, "s"], "n_sh": n.loc[part, "sh"]})
out = pd.DataFrame(rows)
gap = out[out.part == "enrolment"].set_index("speaker").eval("s_median - sh_median")
out["mid_shift_vs_enrol_gap_units"] = out.apply(
    lambda r: (r.midpoint - out[(out.speaker == r.speaker) & (out.part == "enrolment")].midpoint.iloc[0]) / gap[r.speaker], axis=1)
out.to_csv(RES / "session_drift.csv", index=False)
print(out.round(2).to_string())
