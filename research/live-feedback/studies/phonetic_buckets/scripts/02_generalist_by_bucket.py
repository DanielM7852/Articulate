"""Does the generalist route every bucket as well as it routes S/SH, and how late does its answer arrive?

Reads only cached decodes (data/cache/generalist_phones.parquet, generalist_frames.parquet). Never runs the model.

Definitions (all per labeled reference segment; the labels are ARCTIC's dictionary phones, aligned automatically):
  emitted      at least one generalist phone overlaps the segment (+/- 40 ms, the tolerance fricatives/evaluate.py uses)
  bucket_ok    at least one overlapping emission belongs to the same bucket (vowel, fricative, stop, ...)
  phone_strict an overlapping emission is the dictionary phone (notation variants only: kʰ = k, r = ɹ, l̩ = l)
  phone_lenient also accepts the normal connected-speech variants: flapped/glottal t and d, reduced vowels, cot-caught
  primary      the emission whose midpoint is inside the segment with the highest confidence (else the nearest
               overlapping one); used for confusion matrices. "∅" = nothing emitted.
  display_delay (live only) = when the first lenient-correct emission would appear on screen, minus the segment's
               labeled start. Screen time = frame centre + that frame's measured live delay (window wait + inference),
               taken from generalist_frames.parquet. Excludes capture, network and paint, like the S/SH report.
  false activation: an emission of bucket B that overlaps no reference segment of bucket B (+/- 40 ms).

Outputs: results/generalist_segments.parquet, results/generalist_by_bucket.csv, results/generalist_by_phone.csv,
         results/generalist_bucket_confusion_{live,offline}.csv, results/generalist_voicing.csv
"""
from __future__ import annotations

import numpy as np
import pandas as pd

from common import BUCKET_OF_IPA, BUCKETS, LENIENT, RES, ROOT, STRICT, TOL, UNPLACED

seg = pd.read_parquet(RES / "segments.parquet")
ph = pd.read_parquet(ROOT / "data" / "cache" / "generalist_phones.parquet")
ph["bucket"] = ph.p.map(BUCKET_OF_IPA).fillna("other")
fr = pd.read_parquet(ROOT / "data" / "cache" / "generalist_frames.parquet", columns=["clip_id", "mode", "t", "delay_ms"])
fr = fr[fr["mode"] == "live"]
fr_by_clip = {c: (g.t.values, g.delay_ms.values) for c, g in fr.groupby("clip_id")}

VOICE_PARTNER = {"p": "b", "t": "d", "k": "ɡ", "f": "v", "θ": "ð", "s": "z", "ʃ": "ʒ", "tʃ": "dʒ"}
VOICE_PARTNER.update({v: k for k, v in list(VOICE_PARTNER.items())})
NORM = {"pʰ": "p", "kʰ": "k", "θʰ": "θ", "sʰ": "s", "r": "ɹ", "l̩": "l", "m̩": "m", "n̩": "n"}

rows, fa_rows = [], []
for mode in ("live", "offline"):
    P = ph[ph["mode"] == mode]
    pby = {c: g for c, g in P.groupby("clip_id")}
    for cid, S in seg.groupby("clip_id"):
        E = pby.get(cid)
        if E is None:
            E = P.iloc[:0]
        es, ee, ep, ec, eb = E.start_s.values, E.end_s.values, E.p.values, E.conf.values, E.bucket.values
        em = (es + ee) / 2
        ft, fd = fr_by_clip.get(cid, (np.zeros(0), np.zeros(0)))
        clip_dur = S.end_s.max()
        for r in S.itertuples():
            if r.bucket == "silence":
                continue
            ov = (es <= r.end_s + TOL) & (ee >= r.start_s - TOL)
            inside = (em >= r.start_s) & (em < r.end_s)
            syms = ep[ov]
            strict = np.isin(syms, list(STRICT[r.cmu]))
            lenient = np.isin(syms, list(LENIENT[r.cmu]))
            if inside.any():
                k = np.where(inside)[0][np.argmax(ec[inside])]
            elif ov.any():
                cand = np.where(ov)[0]
                k = cand[np.argmin(np.abs(em[cand] - (r.start_s + r.end_s) / 2))]
            else:
                k = -1
            prim = ep[k] if k >= 0 else "∅"
            delay = np.nan
            if mode == "live" and lenient.any() and len(ft):
                j = np.where(ov)[0][np.where(lenient)[0][0]]
                tc = es[j] + 0.01
                q = int(np.argmin(np.abs(ft - tc)))
                if abs(ft[q] - tc) < 0.015:
                    delay = tc + fd[q] / 1000 - r.start_s
            rows.append({"mode": mode, "clip_id": cid, "speaker": r.speaker, "cmu": r.cmu, "bucket": r.bucket,
                         "prev": r.prev, "next": r.next, "start_s": r.start_s, "end_s": r.end_s, "dur_s": r.dur_s,
                         "emitted": bool(ov.any()), "phone_strict": bool(strict.any()),
                         "phone_lenient": bool(lenient.any()),
                         "bucket_ok": bool(np.isin(eb[ov], [r.bucket]).any()),
                         "primary": prim, "primary_bucket": BUCKET_OF_IPA.get(prim, "∅" if prim == "∅" else "other"),
                         "display_delay_s": delay})
        # false activations per bucket
        for b in BUCKETS:
            R = S[S.bucket == b]
            for j in np.where(eb == b)[0]:
                hit = ((R.start_s.values - TOL <= ee[j]) & (R.end_s.values + TOL >= es[j])).any()
                if not hit:
                    lab = S[(S.start_s <= em[j]) & (S.end_s > em[j])]
                    fa_rows.append({"mode": mode, "clip_id": cid, "bucket": b, "p": ep[j],
                                    "landed_in": lab.bucket.iloc[0] if len(lab) else "none",
                                    "landed_cmu": lab.cmu.iloc[0] if len(lab) else "none"})

G = pd.DataFrame(rows)
G.to_parquet(RES / "generalist_segments.parquet")
FA = pd.DataFrame(fa_rows)

tot_min = seg.groupby("clip_id").end_s.max().sum() / 60
dur_by_bucket = seg.groupby("bucket").dur_s.sum() / 60

out = []
for (mode, b), g in G.groupby(["mode", "bucket"]):
    d = g.display_delay_s.dropna()
    nfa = int(((FA["mode"] == mode) & (FA.bucket == b)).sum()) if len(FA) else 0
    nem = int(((ph["mode"] == mode) & (ph.bucket == b)).sum())
    out.append({
        "mode": mode, "bucket": b, "n_segments": len(g), "median_dur_ms": round(1000 * g.dur_s.median()),
        "emitted": round(g.emitted.mean(), 4), "bucket_recall": round(g.bucket_ok.mean(), 4),
        "phone_recall_strict": round(g.phone_strict.mean(), 4), "phone_recall_lenient": round(g.phone_lenient.mean(), 4),
        "bucket_precision": round(1 - nfa / max(nem, 1), 4),
        "false_activations_per_min_other_speech": round(nfa / (tot_min - dur_by_bucket[b]), 2),
        "display_delay_median_ms": round(1000 * d.median()) if len(d) else None,
        "display_delay_p90_ms": round(1000 * d.quantile(0.9)) if len(d) else None,
        "share_answer_after_sound_ended": round(float((g.start_s + g.display_delay_s > g.end_s)[d.index].mean()), 3)
        if len(d) else None,
        "median_speaker_phone_recall_lenient": round(g.groupby("speaker").phone_lenient.mean().median(), 4),
        "min_speaker_phone_recall_lenient": round(g.groupby("speaker").phone_lenient.mean().min(), 4),
    })
B = pd.DataFrame(out)
B.to_csv(RES / "generalist_by_bucket.csv", index=False)

pp = []
for (mode, c), g in G.groupby(["mode", "cmu"]):
    conf = g.primary.map(lambda s: NORM.get(s, s)).value_counts()
    d = g.display_delay_s.dropna()
    pp.append({"mode": mode, "cmu": c, "bucket": g.bucket.iloc[0], "n": len(g),
               "phone_recall_strict": round(g.phone_strict.mean(), 3),
               "phone_recall_lenient": round(g.phone_lenient.mean(), 3), "bucket_recall": round(g.bucket_ok.mean(), 3),
               "nothing_emitted": round(1 - g.emitted.mean(), 3),
               "top_primary": "; ".join(f"{k} {v / len(g):.0%}" for k, v in conf.head(4).items()),
               "display_delay_median_ms": round(1000 * d.median()) if len(d) else None,
               "min_speaker_lenient": round(g.groupby("speaker").phone_lenient.mean().min(), 3),
               "unplaced_by_user": c in UNPLACED})
PP = pd.DataFrame(pp).sort_values(["mode", "bucket", "n"], ascending=[True, True, False])
PP.to_csv(RES / "generalist_by_phone.csv", index=False)

for mode in ("live", "offline"):
    g = G[G["mode"] == mode]
    cm = pd.crosstab(g.bucket, g.primary_bucket, normalize="index").round(4)
    cm.to_csv(RES / f"generalist_bucket_confusion_{mode}.csv")

# voicing: among obstruents whose primary emission is the dictionary phone or its voicing partner,
# how often is it the partner?
VO = []
OBS = {"p": "p", "b": "b", "t": "t", "d": "d", "k": "k", "g": "ɡ", "f": "f", "v": "v", "th": "θ", "dh": "ð",
       "s": "s", "z": "z", "sh": "ʃ", "zh": "ʒ", "ch": "tʃ", "jh": "dʒ"}
for (mode, c), g in G[G.cmu.isin(OBS)].groupby(["mode", "cmu"]):
    prim = g.primary.map(lambda s: NORM.get(s, s))
    same = (prim == OBS[c]).sum()
    partner = (prim == VOICE_PARTNER[OBS[c]]).sum()
    VO.append({"mode": mode, "cmu": c, "n": len(g), "primary_is_phone": round(same / len(g), 3),
               "primary_is_voicing_partner": round(partner / len(g), 3),
               "voicing_error_share_of_place_correct": round(partner / max(same + partner, 1), 3)})
pd.DataFrame(VO).to_csv(RES / "generalist_voicing.csv", index=False)

if len(FA):
    FA.to_parquet(RES / "generalist_false_activations.parquet")
    fa_sym = FA.groupby(["mode", "bucket", "p"]).size().rename("n").reset_index().sort_values("n", ascending=False)
    fa_sym.to_csv(RES / "generalist_false_activation_symbols.csv", index=False)
    FA.groupby(["mode", "bucket", "landed_in"]).size().unstack(fill_value=0).to_csv(RES / "generalist_false_activation_landing.csv")

pd.set_option("display.width", 250)
print(B.to_string())
print(PP[PP["mode"] == "live"].to_string())
print(pd.read_csv(RES / "generalist_bucket_confusion_live.csv").to_string())
print(pd.DataFrame(VO).query("mode == 'live'").to_string())
