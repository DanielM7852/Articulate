"""Secondary question 3: is the centroid usable as a CONTINUOUS signal, independent of an S/SH decision?
Per speaker, inside labeled S and SH segments (gated frames, test speakers' non-enrolment clips):
  * within-segment SD of the frame centroid (Hz, and in units of the speaker's own S-SH gap)
  * frame-to-frame jitter (SD of consecutive differences) raw and after the pipeline's EMA (alpha 0.3)
  * share of single FRAMES on the wrong side of the speaker's enrolment midpoint, vs share of SEGMENTS wrong
    (how much a moment-to-moment display would flicker even when the segment-level answer is right)
Output: results/continuous_trace.csv
"""
from __future__ import annotations

import numpy as np
import pandas as pd

from common import RES, SPEAKERS, folds, frames_in_segments, load_manifest, load_specialist, target_segments
from fricatives.acoustic import ema

F = {f["test"]: f for f in folds()}
sp = load_specialist(["clip_id", "speaker_id", "t", "known", "centroid"])
man = load_manifest()
segs = target_segments(man, set(sp.clip_id))
fs = frames_in_segments(sp, segs)
seg_dec = pd.read_csv(RES / "segments_verified.csv").set_index("seg_uid")
rows = []
for spk in SPEAKERS:
    a = F[spk]["enrolment_anchors"]
    mid, gap = (a["c_s"] + a["c_sh"]) / 2, a["c_s"] - a["c_sh"]
    d = fs[fs.speaker_id == spk].sort_values(["seg_uid", "t"])
    for lab in ("s", "sh"):
        dl = d[d.label == lab]
        sds, jit, jit_ema, wrong_frames, n_frames = [], [], [], 0, 0
        for uid, g in dl.groupby("seg_uid"):
            c = np.where(g.known.values, g.centroid.values, np.nan)
            v = c[np.isfinite(c)]
            if len(v) >= 5:
                sds.append(v.std())
                dif = np.diff(c)
                jit.append(np.nanstd(dif))
                e = ema(c, np.isfinite(c), 0.3)
                jit_ema.append(np.nanstd(np.diff(e)))
            wrong = (v > mid) if lab == "sh" else (v < mid)
            wrong_frames += int(wrong.sum())
            n_frames += len(v)
        sg = seg_dec[(seg_dec.speaker_id == spk) & (seg_dec.label == lab)]
        rows.append({"speaker": spk, "label": lab, "own_gap_hz": gap, "segments_with_5plus_frames": len(sds),
                     "within_seg_sd_hz_median": np.median(sds), "within_seg_sd_gap_units": np.median(sds) / gap,
                     "jitter_hz_median": np.nanmedian(jit), "jitter_gap_units": np.nanmedian(jit) / gap,
                     "jitter_ema_gap_units": np.nanmedian(jit_ema) / gap,
                     "frames_wrong_side_share": wrong_frames / max(n_frames, 1),
                     "segments_wrong_share_rule_cal": float((sg.rule_cal != lab).mean())})
out = pd.DataFrame(rows)
out.to_csv(RES / "continuous_trace.csv", index=False)
with pd.option_context("display.width", 200, "display.max_columns", 20):
    print(out.round(3))
