"""How many examples of each sound do we have, and how biased is the clip selection?

The 2,997 clips the generalist decoded were chosen to contain sh (every sh-clip plus 150 s-only clips per speaker),
so they over-represent s, sh and their neighbours. This script counts every labeled phone in those clips and in the
whole ARCTIC release, per speaker, and reports the over-representation ratio.

Outputs:
  results/segments.parquet          one row per labeled phone in the 2,997 clips (used by later scripts)
  results/inventory_by_phone.csv    count per phone: selected clips, full corpus, ratio of shares, bucket
  results/inventory_by_bucket.csv   count per bucket x speaker in the selected clips
"""
from __future__ import annotations

import pandas as pd

from common import BUCKET_OF_CMU, CMU2IPA, RES, ROOT, SPEAKERS, UNPLACED, USER_EXAMPLES, load_segments, read_lab

seg = load_segments()
seg.to_parquet(RES / "segments.parquet")

full = []
for spk in SPEAKERS:
    for lab in sorted((ROOT / "data" / "raw" / "arctic" / f"cmu_us_{spk}_arctic" / "lab").glob("*.lab")):
        for a, b, ph in read_lab(lab):
            full.append((spk, ph, b - a))
full = pd.DataFrame(full, columns=["speaker", "cmu", "dur_s"])

sel_n = seg.groupby("cmu").size()
full_n = full.groupby("cmu").size()
speech_sel = seg[seg.bucket != "silence"].shape[0]
speech_full = full[full.cmu.isin(BUCKET_OF_CMU)].shape[0]
inv = pd.DataFrame({"selected": sel_n, "full_corpus": full_n}).fillna(0).astype(int)
inv = inv[inv.index.isin(BUCKET_OF_CMU)]
inv["ipa"] = inv.index.map(CMU2IPA)
inv["bucket"] = inv.index.map(BUCKET_OF_CMU)
inv["share_ratio_selected_vs_full"] = ((inv.selected / speech_sel) / (inv.full_corpus / speech_full)).round(2)
inv["median_dur_ms"] = (seg.groupby("cmu").dur_s.median() * 1000).reindex(inv.index).round(0)
inv["user_example"] = inv.index.isin(USER_EXAMPLES)
inv["unplaced_by_user"] = inv.index.isin(UNPLACED)
inv = inv.sort_values(["bucket", "selected"], ascending=[True, False])
inv.to_csv(RES / "inventory_by_phone.csv")

bk = seg[seg.bucket != "silence"].groupby(["bucket", "speaker"]).size().unstack(fill_value=0)
bk["total"] = bk.sum(axis=1)
bk["median_dur_ms"] = (seg.groupby("bucket").dur_s.median() * 1000).round(0)
bk.to_csv(RES / "inventory_by_bucket.csv")

print(f"clips: {seg.clip_id.nunique()}   speech segments: {speech_sel}   full-corpus speech segments: {speech_full}")
print(bk.to_string())
print(inv.to_string())
