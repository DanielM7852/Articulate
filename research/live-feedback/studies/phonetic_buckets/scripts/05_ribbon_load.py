"""How much is there to look at? Speaking rate, bucket switches, and when the router's answer lands.

Outputs:
  results/ribbon_load.json        phones/s, bucket switches/s, share of speaking time per bucket (ARCTIC read speech)
  results/route_lag_vs_end.csv    per bucket: router answer time relative to the sound's *end* (live replay)
"""
from __future__ import annotations

import json

import numpy as np
import pandas as pd

from common import BUCKETS, RES

seg = pd.read_parquet(RES / "segments.parquet")
sp = seg[seg.bucket != "silence"].copy()
speech_s = sp.dur_s.sum()
# runs of speech between pauses ("breath groups"), for switch rates
switch, runs = 0, 0
for cid, g in seg.groupby("clip_id"):
    b = g.sort_values("i").bucket.values
    for k in range(1, len(b)):
        if b[k] != "silence" and b[k - 1] != "silence" and b[k] != b[k - 1]:
            switch += 1
load = {
    "speech_seconds": round(float(speech_s), 1),
    "phones_per_second_of_speech": round(len(sp) / speech_s, 2),
    "bucket_switches_per_second_of_speech": round(switch / speech_s, 2),
    "share_of_speaking_time": {b: round(float(sp[sp.bucket == b].dur_s.sum() / speech_s), 3) for b in BUCKETS},
    "segments_per_second": {b: round(float((sp.bucket == b).sum() / speech_s), 2) for b in BUCKETS},
    "note": "ARCTIC is read, fluent adult speech; learners practising single words will be far slower.",
}
(RES / "ribbon_load.json").write_text(json.dumps(load, indent=1))

G = pd.read_parquet(RES / "generalist_segments.parquet")
G = G[(G["mode"] == "live") & G.display_delay_s.notna()].copy()
G["after_end_ms"] = 1000 * (G.start_s + G.display_delay_s - G.end_s)
out = G.groupby("bucket").after_end_ms.describe(percentiles=[0.1, 0.5, 0.9])[["count", "10%", "50%", "90%"]].round(0)
out.to_csv(RES / "route_lag_vs_end.csv")
print(json.dumps(load, indent=1))
print(out.to_string())
