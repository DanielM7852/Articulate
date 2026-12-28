"""Within- vs across-speaker separability of cheap cues, one contrast at a time, for every bucket.

Question per contrast: is the information there *inside each person* (within-speaker AUC), does one population scale
work for everyone (pooled AUC), and does a line drawn on six speakers transfer to the seventh (LOSO balanced
accuracy)? This mirrors the S/SH finding (within-speaker AUC 0.94-0.999, pooled threshold misplaced).

Fitted quantities: a 1-D threshold per contrast (LOSO: chosen on the 6 other speakers) and, for vowels, class means
(nearest-centroid, LOSO). Nothing is tuned on the held-out speaker. Tests use a-priori cue choices from the phonetics
literature, not cues picked by searching this data.

Outputs:
  results/contrasts.csv            one row per (contrast, cue)
  results/stop_release.csv         release-burst detection rate by stop and by what follows it
  results/vowel_normalization.csv  nearest-centroid accuracy for 9 monophthongs under 5 normalizations + stress test
  results/vowel_dynamics.csv       formant movement 20 % -> 80 % for diphthongs vs monophthongs
  results/durations.csv            segment-duration quantiles per bucket, and share shorter than key latencies
"""
from __future__ import annotations

import json

import numpy as np
import pandas as pd

from common import DIPHTHONGS, FEMALE, MONOPHTHONGS, RES, SPEAKERS, VOICED, VOICELESS, auc, contrast_stats

D = pd.read_parquet(RES / "segment_cues.parquet")
D["sex"] = np.where(D.speaker.isin(FEMALE), "F", "M")
SIB = {"s", "z", "sh", "zh"}
NONSIB = {"f", "v", "th", "dh"}
D["grp"] = D.cmu
D.loc[D.cmu.isin(SIB), "fric_class"] = "sibilant"
D.loc[D.cmu.isin(NONSIB), "fric_class"] = "nonsibilant"
D["voicing"] = np.where(D.cmu.isin(VOICED), "voiced", np.where(D.cmu.isin(VOICELESS), "voiceless", "other"))
D["prevocalic"] = D.next.isin({"aa", "ae", "ah", "ao", "aw", "ax", "axr", "ay", "eh", "er", "ey", "ih", "iy", "ow",
                               "oy", "uh", "uw"})
D["prepausal"] = D.next.isin({"pau", "ssil", "h#", "H#"})
for p in (20, 50, 80):
    for n in (1, 2, 3):
        c = f"F{n}_{p}"
        if c in D:
            D[f"l{c}"] = np.log(D[c])
D["traj"] = np.sqrt((D.lF1_80 - D.lF1_20) ** 2 + (D.lF2_80 - D.lF2_20) ** 2)   # natural-log units

rows = []


def add(bucket, name, df, col, pos, neg, lab_col="cmu"):
    r = contrast_stats(df, col, pos, neg, lab_col)
    r.update({"bucket": bucket, "contrast": name})
    rows.append(r)


F = D[D.bucket.isin(["fricative", "affricate"])]
add("fricative", "s vs sh (place; replication)", F, "centroid", "s", "sh")
add("fricative", "s vs f (sibilant vs non-sibilant)", F, "rel_level_db", "s", "f")
add("fricative", "sibilant vs non-sibilant", F, "rel_level_db", "sibilant", "nonsibilant", "fric_class")
add("fricative", "f vs th (place)", F, "centroid", "th", "f")
add("fricative", "f vs th (level)", F, "rel_level_db", "th", "f")
add("fricative", "z vs s (voicing)", F, "periodicity", "z", "s")
add("fricative", "v vs f (voicing)", F, "periodicity", "v", "f")
add("fricative", "dh vs th (voicing)", F, "periodicity", "dh", "th")
add("fricative", "zh vs sh (voicing)", F, "periodicity", "zh", "sh")
H = D[D.cmu.isin(["hh", "s", "f"]) | (D.bucket == "vowel")].copy()
H.loc[H.bucket == "vowel", "grp"] = "vowel"
add("fricative", "h vs vowel (aspiration noise)", H, "hiss_frac", "hh", "vowel", "grp")

S = D[D.bucket == "stop"]
Sv = S[S.prevocalic]
add("stop", "voiced vs voiceless stop, closure voicing (prevocalic)", Sv, "first_half_periodicity", "voiced",
    "voiceless", "voicing")
add("stop", "voiceless vs voiced stop, post-release time (prevocalic)", Sv, "post_rise_ms", "voiceless", "voiced",
    "voicing")
add("stop", "t vs p burst place (prevocalic)", Sv, "burst_centroid_nf", "t", "p")
add("stop", "t vs k burst place (prevocalic)", Sv, "burst_centroid_nf", "t", "k")
add("stop", "k vs p burst place (prevocalic)", Sv, "burst_centroid_nf", "k", "p")
add("stop", "d vs b burst place (prevocalic)", Sv, "burst_centroid_nf", "d", "b")

A = D[D.cmu.isin(["ch", "sh", "jh", "zh", "t"])]
add("affricate", "ch vs sh (abrupt onset, first 50 ms of label)", A, "onset_rise_db", "ch", "sh")
add("affricate", "ch vs sh (largest hiss rise anywhere)", A, "max_rise_db", "ch", "sh")
add("affricate", "sh vs ch (closure: quietest frame, relative level)", A, "min_rel_level_db", "sh", "ch")
add("affricate", "sh vs ch (rise time from frication onset)", A, "frication_rise_ms", "sh", "ch")
add("affricate", "sh vs ch (duration)", A, "dur_s", "sh", "ch")
add("affricate", "jh vs ch (voicing)", A, "periodicity", "jh", "ch")
add("affricate", "ch vs t (frication share)", A, "hiss_frac", "ch", "t")

N = D[(D.bucket == "nasal") | (D.bucket == "vowel")].copy()
N.loc[N.bucket == "vowel", "grp"] = "vowel"
N.loc[N.bucket == "nasal", "grp"] = "nasal"
add("nasal", "vowel vs nasal murmur (F1)", N, "F1_50", "vowel", "nasal", "grp")
add("nasal", "vowel vs nasal murmur (relative level)", N, "rel_level_db", "vowel", "nasal", "grp")
add("nasal", "vowel vs nasal murmur (1-8 kHz energy share)", N, "hiss_frac", "vowel", "nasal", "grp")
add("nasal", "n vs m murmur (F2)", D, "F2_50", "n", "m")
add("nasal", "ng vs n murmur (F2)", D, "F2_50", "ng", "n")
# place from the following vowel: F2 at 20 % minus F2 at 50 % of the vowel after the nasal / stop (formant transition)
V = D[D.bucket == "vowel"].copy()
V["dF2_onset"] = V.F2_20 - V.F2_50
V["after"] = V.prev
add("nasal", "n vs m, following-vowel F2 transition", V, "dF2_onset", "n", "m", "after")
add("stop", "d vs b, following-vowel F2 transition", V, "dF2_onset", "d", "b", "after")

AP = D[D.bucket == "approximant"]
add("approximant", "l vs r (F3)", AP, "F3_50", "l", "r")
add("approximant", "w vs r (F3)", AP, "F3_50", "w", "r")
add("approximant", "y vs w (F2)", AP, "F2_50", "y", "w")
add("approximant", "l vs w (F2)", AP, "F2_50", "l", "w")
Ww = D[D.cmu.isin(["w", "uw"])]
add("approximant", "uw vs w (duration)", Ww, "dur_s", "uw", "w")

VV = D[D.bucket == "vowel"]
add("vowel", "ih vs iy (F1)", VV, "F1_50", "ih", "iy")
add("vowel", "iy vs ih (F2)", VV, "F2_50", "iy", "ih")
add("vowel", "ae vs eh (F1)", VV, "F1_50", "ae", "eh")
add("vowel", "iy vs uw (F2)", VV, "F2_50", "iy", "uw")
add("vowel", "aa vs iy (F1)", VV, "F1_50", "aa", "iy")
add("vowel", "uh vs uw (F1)", VV, "F1_50", "uh", "uw")
VD = VV.copy()
VD["dyn"] = np.where(VD.cmu.isin(DIPHTHONGS), "diphthong", np.where(VD.cmu.isin(MONOPHTHONGS), "monophthong", "x"))
add("vowel", "diphthong vs monophthong (formant path length)", VD, "traj", "diphthong", "monophthong", "dyn")
add("vowel", "ay vs aa (formant path length)", VV, "traj", "ay", "aa")

# voicing as one shared dimension: the same cue (median periodicity) across manners
Vo = D[D.voicing != "other"]
for b in ("fricative", "stop", "affricate"):
    add("voicing", f"voiced vs voiceless {b}s (median periodicity)", Vo[Vo.bucket == b], "periodicity", "voiced",
        "voiceless", "voicing")
add("voicing", "voiced vs voiceless obstruents, all manners (median periodicity)", Vo, "periodicity", "voiced",
    "voiceless", "voicing")
for b in ("fricative", "stop", "affricate"):
    sub = Vo[(Vo.bucket == b) & Vo.prevocalic]
    add("voicing", f"voiced vs voiceless {b}s, prevocalic (median periodicity)", sub, "periodicity", "voiced",
        "voiceless", "voicing")

C = pd.DataFrame(rows)
cols = ["bucket", "contrast", "cue", "pos", "neg", "n_pos", "n_neg", "speakers_used", "within_auc_median",
        "within_auc_min", "pooled_auc", "own_bal_acc_median", "loso_bal_acc_median", "loso_bal_acc_min",
        "midpoint_spread_over_contrast", "per_speaker_within_auc", "per_speaker_loso_bal_acc"]
C = C[[c for c in cols if c in C]]
for c in C.columns:
    if C[c].dtype == float:
        C[c] = C[c].round(3)
C.to_csv(RES / "contrasts.csv", index=False)

# ---------------------------------------------------------------- stop releases --------------------------------
# A release burst = a >= th dB rise in 1-8 kHz level over 20 ms on a noise-dominated frame (1-8 kHz share >= 0.3;
# see burst_rise_db in 03). "rise_only" drops the noise criterion, so it also counts vowel onsets: an upper bound.
# Both cut-offs are a-priori round numbers, reported at three rise thresholds; none was tuned.
rel = []
for th in (3.0, 6.0, 9.0):
    for ctx, m in (("before vowel", S.prevocalic), ("before pause", S.prepausal),
                   ("before consonant", ~S.prevocalic & ~S.prepausal)):
        g = S[m]
        for c, gg in list(g.groupby("cmu")) + [("all", g)]:
            rise = gg.max_rise_db >= th
            rel.append({"threshold_db": th, "context": ctx, "cmu": c, "n": len(gg),
                        "rise_only": round(float(rise.mean()), 3),
                        "release_detected": round(float((gg.burst_rise_db >= th).mean()), 3)})
R = pd.DataFrame(rel)
R.to_csv(RES / "stop_release.csv", index=False)
# generalist view of the same stops: what it emitted for prepausal / prevocalic t
G = pd.read_parquet(RES / "generalist_segments.parquet")
G = G[(G["mode"] == "live") & (G.cmu == "t")].copy()
G["ctx"] = np.where(G.next.isin(["pau", "ssil"]), "before pause",
                    np.where(G.next.isin(VV.cmu.unique()), "before vowel", "before consonant"))
gt = G.groupby("ctx").primary.value_counts(normalize=True).rename("share").reset_index()
gt = gt[gt.share >= 0.02]
gt.to_csv(RES / "t_variants_by_context.csv", index=False)

# ---------------------------------------------------------------- vowels: normalization ---------------------------
M = VV[VV.cmu.isin(MONOPHTHONGS) & np.isfinite(VV.lF1_50) & np.isfinite(VV.lF2_50) & (VV.dur_s >= 0.05)].copy()
X = M[["lF1_50", "lF2_50"]].values
spk_mean = M.groupby("speaker")[["lF1_50", "lF2_50"]].transform("mean").values      # all of a speaker's vowels
spk_sd = M.groupby("speaker")[["lF1_50", "lF2_50"]].transform("std").values
pop_mean = M.groupby("speaker")[["lF1_50", "lF2_50"]].mean()
sex_of = {s: ("F" if s in FEMALE else "M") for s in SPEAKERS}


def nearest_centroid(train: pd.DataFrame, test: pd.DataFrame, cols) -> float:
    cen = train.groupby("cmu")[cols].mean()
    d = ((test[cols].values[:, None, :] - cen.values[None, :, :]) ** 2).sum(2)
    pred = cen.index.values[d.argmin(1)]
    return float((pred == test.cmu.values).mean())


M["raw1"], M["raw2"] = X[:, 0], X[:, 1]
M["lm1"], M["lm2"] = X[:, 0] - spk_mean[:, 0], X[:, 1] - spk_mean[:, 1]
M["lob1"], M["lob2"] = (X[:, 0] - spk_mean[:, 0]) / spk_sd[:, 0], (X[:, 1] - spk_mean[:, 1]) / spk_sd[:, 1]
vn = []
for s in SPEAKERS:
    te, tr = M[M.speaker == s], M[M.speaker != s]
    # within-speaker: even vs odd clips of the same speaker
    clips = sorted(te.clip_id.unique())
    half = set(clips[::2])
    a, b = te[te.clip_id.isin(half)], te[~te.clip_id.isin(half)]
    within = (nearest_centroid(a, b, ["raw1", "raw2"]) * len(b) + nearest_centroid(b, a, ["raw1", "raw2"]) * len(a)) / len(te)
    # target-free group sizing: shift the test speaker by the mean offset of same-sex training speakers
    same = [o for o in SPEAKERS if o != s and sex_of[o] == sex_of[s]]
    others = [o for o in SPEAKERS if o != s]
    off = pop_mean.loc[same].mean() - pop_mean.loc[others].mean()
    trg = tr.copy()
    trg["g1"], trg["g2"] = trg.raw1, trg.raw2
    teg = te.copy()
    teg["g1"], teg["g2"] = te.raw1 - off.iloc[0], te.raw2 - off.iloc[1]
    vn.append({"speaker": s, "n": len(te), "within_speaker_raw": within,
               "loso_raw_no_normalization": nearest_centroid(tr, te, ["raw1", "raw2"]),
               "loso_sex_group_shift_target_free": nearest_centroid(trg, teg, ["g1", "g2"]),
               "loso_log_mean_self_referenced": nearest_centroid(tr, te, ["lm1", "lm2"]),
               "loso_lobanov_self_referenced": nearest_centroid(tr, te, ["lob1", "lob2"])})
VN = pd.DataFrame(vn)
VN.loc[len(VN)] = {"speaker": "pooled", "n": VN.n.sum(),
                   **{c: float(np.average(VN[c], weights=VN.n)) for c in VN.columns if c not in ("speaker", "n")}}
VN.round(3).to_csv(RES / "vowel_normalization.csv", index=False)

# synthetic stress test: how much of a simulated learner error survives each normalization?
# (a) vowel-space compression: every token moved 50 % toward the speaker's own mean (log-formant space)
# (b) global backing: F2 lowered by 15 % on every vowel (log F2 - 0.1625)
stress = []
for s in SPEAKERS:
    te = M[M.speaker == s]
    mu = te[["raw1", "raw2"]].mean().values
    sd = te[["raw1", "raw2"]].std().values
    for err, Y in (("compress_50pct", mu + 0.5 * (te[["raw1", "raw2"]].values - mu)),
                   ("F2_minus_15pct", te[["raw1", "raw2"]].values + np.array([0.0, np.log(0.85)]))):
        orig = te[["raw1", "raw2"]].values
        shown = {}
        for meth in ("raw / group shift", "log-mean", "Lobanov"):
            if meth == "raw / group shift":
                a, b = orig, Y
            elif meth == "log-mean":
                a, b = orig - mu, Y - Y.mean(0)
            else:
                a, b = (orig - mu) / sd, (Y - Y.mean(0)) / Y.std(0, ddof=1)
            # displayed change as a share of the true change, measured in the raw space's units
            scale = sd if meth == "Lobanov" else 1.0
            shown[meth] = float(np.linalg.norm((b - a) * scale) / max(np.linalg.norm(Y - orig), 1e-12))
        stress.append({"speaker": s, "error": err, **shown})
ST = pd.DataFrame(stress).groupby("error").median(numeric_only=True).round(3)
ST.to_csv(RES / "vowel_normalization_stress.csv")

# ---------------------------------------------------------------- vowel dynamics ---------------------------------
dyn = VV[np.isfinite(VV.traj)].groupby("cmu").agg(n=("traj", "size"), traj_median=("traj", "median"),
                                                 dur_ms=("dur_s", lambda x: 1000 * x.median()))
dyn["kind"] = np.where(dyn.index.isin(DIPHTHONGS), "diphthong",
                       np.where(dyn.index.isin(MONOPHTHONGS), "monophthong", "r-coloured/reduced"))
dyn.sort_values("traj_median").round(3).to_csv(RES / "vowel_dynamics.csv")

# ---------------------------------------------------------------- durations vs latencies ---------------------------
du = []
for b, g in D.groupby("bucket"):
    ms = 1000 * g.dur_s
    du.append({"bucket": b, "n": len(g), "p10_ms": ms.quantile(0.1), "median_ms": ms.median(), "p90_ms": ms.quantile(0.9),
               "share_shorter_than_100ms": (ms < 100).mean(), "share_shorter_than_190ms": (ms < 190).mean(),
               "share_at_least_300ms": (ms >= 300).mean()})
pd.DataFrame(du).round(3).to_csv(RES / "durations.csv", index=False)

pd.set_option("display.width", 250)
pd.set_option("display.max_colwidth", 60)
print(C.drop(columns=["per_speaker_within_auc", "per_speaker_loso_bal_acc"]).to_string())
print(R[R.cmu == "all"].to_string())
print(R[(R.threshold_db == 6.0) & (R.cmu == "t")].to_string())
print(gt.to_string())
print(VN.round(3).to_string())
print(ST.to_string())
print(pd.read_csv(RES / "vowel_dynamics.csv").to_string())
print(pd.read_csv(RES / "durations.csv").to_string())
