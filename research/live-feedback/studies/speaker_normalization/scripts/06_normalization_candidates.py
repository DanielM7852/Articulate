"""Phase 3 (EXPLORATORY): can a speaker/recording normalization that does NOT need correct productions of /s/ and
/ʃ/ put the S/SH decision threshold where the speaker's own boundary is?

Everything is leave-one-speaker-out. For the test speaker, a normalization parameter may only come from
  * the speaker's ENROLMENT clips (the same first 20 clips the pipeline uses for calibration; excluded from scoring), and
  * material in them that is NOT a labeled /s/ or /ʃ/ (methods N2-N5), or unlabeled hiss frames (N6-N7, which are
    'self-referenced': they use the target sounds without labels, and are included to show their risk).
The population threshold is the midpoint of the median normalized centroid of S and of SH frames of the fold's 5
TRAINING speakers (exactly like fricatives.specialist.fit_anchors, after normalization). No classifier is trained and
no parameter is chosen by looking at test-speaker results; every method's settings were fixed before scoring:
  smoothing width 500 Hz for equalization curves, gate = the fold's gate, reference = mean over training speakers.

Methods (c = 1-8 kHz spectral centroid of a frame; P(f) its power spectrum):
  N0 none           c                                                        (= the pipeline's 'rule')
  N1 enrolment      the pipeline's calibration (needs labeled correct S and SH)  (= 'rule_cal'), for reference
  N2 vtl_formants   c * dF_ref / dF_spk; dF = vowel formant spacing (LPC, F1-F3), labeled vowels in enrolment clips
  N3 sonorant_cent  c * m_ref / m_spk; m = median 1-8 kHz centroid of LABEL-FREE loud non-hiss frames (gate-rejected)
  N4 eq_f_th        centroid of P(f) / G(f); G = speaker LTAS / reference LTAS of labeled /f/ and /θ/ frames
  N5 eq_nonhiss     same, G from LABEL-FREE loud non-hiss frames (mostly vowels; includes glottal-source tilt)
  N4+N2             eq_f_th then vtl scaling
  N6 hiss_median    c * h_ref / h_spk; h = median centroid of LABEL-FREE gated hiss frames  (self-referenced)
  N7 otsu_2class    speaker-specific threshold = Otsu split of log-centroid of LABEL-FREE gated hiss frames in the
                    enrolment clips (self-referenced; ASSUMES the speaker makes two classes)

Outputs: results/normalization_loso.csv (per method x speaker), results/normalization_summary.json,
         results/normalization_scale_proxies.csv, results/normalization_stress.csv
"""
from __future__ import annotations

import numpy as np
import pandas as pd

from common import (RES, SPEAKERS, ci95, enrol_clip_set, f1, folds, load_acoustic, load_manifest, lpc_formants,
                    two_stage_boot, write_json)
from fricatives.audio import load_wav

SR, WIN, HOP, NFFT = 16000, 400, 160, 512
FREQ = np.fft.rfftfreq(NFFT, 1 / SR)
BAND = (FREQ >= 1000) & (FREQ <= 8000)
FB = FREQ[BAND]
GL, GF = -40.0, 0.375  # label-free class definitions use the most common fold gate

man = load_manifest()
ac = load_acoustic(["clip_id", "speaker_id", "t", "seg_label", "level_db", "fric_frac", "centroid"])
enrol = enrol_clip_set(ac, man)
seg = pd.read_csv(RES / "segments_verified.csv")
F = {f["test"]: f for f in folds()}
eval_segs = seg.groupby("clip_id")

# --------------------------------------------------------------------------- pass over audio
tgt_spec, tgt_meta = [], []                  # frames needed for anchors (clean S/SH) and for evaluation segments
ref_ltas = {s: {k: np.zeros(len(FREQ)) for k in ("fth", "nonhiss", "hiss")} for s in SPEAKERS}
ref_n = {s: {k: 0 for k in ("fth", "nonhiss", "hiss")} for s in SPEAKERS}
ref_cent = {s: {"nonhiss": [], "hiss": [], "hiss_lab": []} for s in SPEAKERS}
dF = {s: [] for s in SPEAKERS}
for cid, ivs in man.sort_values("start_s").groupby("clip_id", sort=True):
    spk = ivs.speaker_id.iloc[0]
    x, _ = load_wav(ivs.wav_path.iloc[0])
    ends = np.arange(WIN, len(x) + 1, HOP)
    idx = ends[:, None] - WIN + np.arange(WIN)[None, :]
    fr = x[idx].astype(np.float64)
    P = np.abs(np.fft.rfft(fr * np.hanning(WIN), n=NFFT, axis=1)) ** 2
    level = 10 * np.log10(np.mean(fr ** 2, 1) + 1e-12)
    ff = P[:, BAND].sum(1) / (P[:, FREQ >= 50].sum(1) + 1e-12)
    cent = (P[:, BAND] * FB).sum(1) / (P[:, BAND].sum(1) + 1e-12)
    t_end = ends / SR
    st, en = ivs.start_s.values, ivs.end_s.values
    k = np.searchsorted(st, t_end - WIN / SR, side="right") - 1
    inside = (k >= 0) & (t_end <= en[np.clip(k, 0, None)] + 1e-9)
    lab = np.where(inside, ivs.label.values[np.clip(k, 0, None)], "")
    ph = np.where(inside, ivs.prompt.values[np.clip(k, 0, None)], "")
    kc = np.searchsorted(st, t_end - WIN / SR / 2, side="right") - 1
    lab_c = ivs.label.values[np.clip(kc, 0, None)]
    is_enrol = cid in enrol
    if is_enrol:
        sel = {"fth": np.isin(ph, ["f", "th"]), "nonhiss": (level >= GL) & (ff < GF), "hiss": (level >= GL) & (ff >= GF)}
        for key, m in sel.items():
            ref_ltas[spk][key] += P[m].sum(0)
            ref_n[spk][key] += int(m.sum())
        ref_cent[spk]["nonhiss"] += list(cent[sel["nonhiss"]])
        ref_cent[spk]["hiss"] += list(cent[sel["hiss"]])
        ref_cent[spk]["hiss_lab"] += list(lab_c[sel["hiss"]])
        for r in ivs[(ivs.label == "vowel") & (ivs.end_s - ivs.start_s >= 0.06)].itertuples():
            c0 = int(((r.start_s + r.end_s) / 2) * SR)
            s_ = x[c0 - 200: c0 + 200].astype(np.float64)
            fo = lpc_formants(s_) if len(s_) == 400 else []
            if len(fo) >= 3:
                n = np.array([1, 3, 5]) / 2
                dF[spk].append(float((np.array(fo[:3]) * n).sum() / (n ** 2).sum()))
    # frames to keep: clean S/SH (for anchors) or centre inside an evaluation segment
    keep = np.isin(lab, ["s", "sh"])
    seg_uid = np.full(len(t_end), -1)
    if cid in eval_segs.groups:
        tc = t_end - WIN / SR / 2
        for r in eval_segs.get_group(cid).itertuples():
            m = (tc >= r.start_s) & (tc <= r.end_s)
            seg_uid[m] = r.seg_uid
            keep |= m
    if keep.any():
        tgt_spec.append(P[keep][:, BAND].astype(np.float32))
        tgt_meta.append(pd.DataFrame({"clip_id": cid, "speaker_id": spk, "enrol": is_enrol, "clean_label": lab[keep],
                                      "seg_uid": seg_uid[keep], "t": np.round(t_end[keep], 4), "level_db": level[keep], "fric_frac": ff[keep],
                                      "centroid": cent[keep]}))
S = np.concatenate(tgt_spec)
meta = pd.concat(tgt_meta, ignore_index=True)
# consistency with the pipeline's cached features (same windows, same FFT -> same centroid)
_c = meta.merge(ac.assign(t=ac.t.round(4))[["clip_id", "t", "centroid"]], on=["clip_id", "t"], suffixes=("", "_cache"))
print("target frames:", S.shape, "matched to cache:", len(_c), "max |centroid - cache| Hz:",
      float(np.nanmax(np.abs(_c.centroid - _c.centroid_cache))))

# --------------------------------------------------------------------------- per-speaker reference statistics
LT = {s: {k: 10 * np.log10(ref_ltas[s][k] / max(ref_n[s][k], 1) + 1e-20) for k in ref_ltas[s]} for s in SPEAKERS}
prox = pd.DataFrame({
    "dF_vowel_formant_spacing_hz": {s: np.median(dF[s]) for s in SPEAKERS},
    "n_vowels": {s: len(dF[s]) for s in SPEAKERS},
    "sonorant_centroid_median_hz": {s: np.median(ref_cent[s]["nonhiss"]) for s in SPEAKERS},
    "hiss_centroid_median_hz": {s: np.median(ref_cent[s]["hiss"]) for s in SPEAKERS},
    "n_fth_frames": {s: ref_n[s]["fth"] for s in SPEAKERS},
})
seg_med = seg.dropna(subset=["med_centroid"]).groupby(["speaker_id", "label"]).med_centroid.median().unstack()
prox["true_midpoint_hz_eval(diagnostic)"] = (seg_med.s + seg_med.sh) / 2
prox["true_contrast_hz_eval(diagnostic)"] = seg_med.s - seg_med.sh
prox.to_csv(RES / "normalization_scale_proxies.csv")
print(prox.round(1))
print("Pearson r with true midpoint (n=7, descriptive):",
      prox.drop(columns=["n_vowels", "n_fth_frames"]).corr()["true_midpoint_hz_eval(diagnostic)"].round(2).to_dict())


def smooth(v, w=16):  # 16 bins x 31.25 Hz = 500 Hz moving average
    return np.convolve(v, np.ones(w) / w, mode="same")


def eq_centroid(spk_rows: np.ndarray, gain_db: np.ndarray) -> np.ndarray:
    Pq = S[spk_rows] * (10 ** (-gain_db[BAND] / 10)).astype(np.float32)[None, :]
    return (Pq * FB).sum(1) / (Pq.sum(1) + 1e-20)


# --------------------------------------------------------------------------- LOSO evaluation
known_all = {}
rows, preds = [], {}
seg_eval = seg.copy()
for test in SPEAKERS:
    f = F[test]
    g = f["gate"]
    train = f["train"]
    known = (meta.level_db >= g["level_min_db"]) & (meta.fric_frac >= g["fric_frac_min"])
    ref = {k: np.mean([LT[s][k] for s in train], 0) for k in ("fth", "nonhiss")}
    norm = {}
    # scalar scale factors (reference = mean over training speakers)
    scal = {"vtl_formants": prox.dF_vowel_formant_spacing_hz, "sonorant_cent": prox.sonorant_centroid_median_hz,
            "hiss_median": prox.hiss_centroid_median_hz}
    c = meta.centroid.values.astype(float)
    for name, v in scal.items():
        r_ = float(np.mean([v[s] for s in train]))
        norm[name] = c * r_ / meta.speaker_id.map(v).values
    norm["none"] = c.copy()
    for name, key in (("eq_f_th", "fth"), ("eq_nonhiss", "nonhiss")):
        out = np.full(len(meta), np.nan)
        for s in train + [test]:
            rws = np.where(meta.speaker_id.values == s)[0]
            out[rws] = eq_centroid(rws, smooth(LT[s][key] - ref[key]))
        norm[name] = out
    r_ = float(np.mean([prox.dF_vowel_formant_spacing_hz[s] for s in train]))
    norm["eq_f_th+vtl"] = norm["eq_f_th"] * r_ / meta.speaker_id.map(prox.dF_vowel_formant_spacing_hz).values
    tr_mask = known & meta.speaker_id.isin(train) & meta.clean_label.isin(["s", "sh"])
    te_mask = known & (meta.speaker_id == test) & (meta.seg_uid >= 0)
    sg = seg[seg.speaker_id == test]
    for name, v in norm.items():
        cs = np.median(v[tr_mask & (meta.clean_label == "s")])
        csh = np.median(v[tr_mask & (meta.clean_label == "sh")])
        thr = (cs + csh) / 2
        med = pd.Series(v[te_mask]).groupby(meta.seg_uid.values[te_mask]).median().reindex(sg.seg_uid).values
        dec = np.where(np.isnan(med), "none", np.where(med < thr, "sh", "s"))
        ms = np.nanmedian(med[sg.label.values == "s"])
        msh = np.nanmedian(med[sg.label.values == "sh"])
        rows.append({"method": name, "speaker": test, "f1": f1(sg.label, dec), "threshold": thr,
                     "thr_error_contrast_units": (thr - (ms + msh) / 2) / (ms - msh),
                     "speaker_contrast_over_pop_contrast": (ms - msh) / (cs - csh)})
        preds.setdefault(name, {}).update(dict(zip(sg.seg_uid, dec)))
    # Otsu on log-centroid of label-free hiss frames in the test speaker's enrolment clips
    h = np.log(np.asarray(ref_cent[test]["hiss"]))
    grid = np.quantile(h, np.linspace(0.05, 0.95, 181))
    best = max(grid, key=lambda t: (np.mean(h < t) * np.mean(h >= t)) * (h[h < t].mean() - h[h >= t].mean()) ** 2)
    thr = float(np.exp(best))
    med = sg.med_centroid.values
    dec = np.where(np.isnan(med), "none", np.where(med < thr, "sh", "s"))
    ms, msh = np.nanmedian(med[sg.label.values == "s"]), np.nanmedian(med[sg.label.values == "sh"])
    rows.append({"method": "otsu_2class", "speaker": test, "f1": f1(sg.label, dec), "threshold": thr,
                 "thr_error_contrast_units": (thr - (ms + msh) / 2) / (ms - msh), "speaker_contrast_over_pop_contrast": np.nan})
    preds.setdefault("otsu_2class", {}).update(dict(zip(sg.seg_uid, dec)))
    # enrolment calibration, for reference
    a = f["enrolment_anchors"]
    thr = (a["c_s"] + a["c_sh"]) / 2
    rows.append({"method": "enrolment_cal", "speaker": test, "f1": f1(sg.label, sg.rule_cal), "threshold": thr,
                 "thr_error_contrast_units": (thr - (ms + msh) / 2) / (ms - msh), "speaker_contrast_over_pop_contrast": 1.0})
    preds.setdefault("enrolment_cal", {}).update(dict(zip(sg.seg_uid, sg.rule_cal)))

res = pd.DataFrame(rows)
res.to_csv(RES / "normalization_loso.csv", index=False)
for name, d in preds.items():
    seg_eval[f"pred_{name}"] = seg_eval.seg_uid.map(d)
methods = list(preds)
boot = two_stage_boot(seg_eval, [f"pred_{m}" for m in methods], B=2000, seed=1)
summary = {"note": "EXPLORATORY. Methods were designed after seeing the per-speaker descriptive statistics in "
                   "Phase 1, so this is hypothesis-generating, not confirmatory. 7 speakers only.", "methods": {}}
for m in methods:
    d = res[res.method == m]
    p = f1(seg_eval.label, seg_eval[f"pred_{m}"])
    dl = boot[f"pred_{m}"] - boot["pred_none"]
    summary["methods"][m] = {
        "pooled_f1": round(p, 4), "pooled_f1_ci95_two_stage": ci95(boot[f"pred_{m}"]),
        "minus_none_ci95": ci95(dl), "speakers_better_than_none": int((d.set_index("speaker").f1 >
                                                                        res[res.method == "none"].set_index("speaker").f1).sum()),
        "worst_speaker_f1": round(float(d.f1.min()), 4),
        "median_abs_thr_error_contrast_units": round(float(d.thr_error_contrast_units.abs().median()), 3),
        "max_abs_thr_error_contrast_units": round(float(d.thr_error_contrast_units.abs().max()), 3),
        "per_speaker_f1": d.set_index("speaker").f1.round(4).to_dict()}
write_json(summary, "normalization_summary.json")
with pd.option_context("display.width", 220, "display.max_columns", 20):
    print(res.pivot(index="method", columns="speaker", values="f1").round(3))
    print(res.pivot(index="method", columns="speaker", values="thr_error_contrast_units").round(2))
    print(res.pivot(index="method", columns="speaker", values="speaker_contrast_over_pop_contrast").round(2))
    print(pd.DataFrame({m: {k: v for k, v in s.items() if k != "per_speaker_f1"} for m, s in summary["methods"].items()}).T)

# --------------------------------------------------------------------------- stress test (SYNTHETIC, illustrative)
# Learner whose /s/ is shifted towards /ʃ/ by lam x own contrast, in enrolment and evaluation alike. Only methods whose
# reference depends on the speaker's hiss can absorb the shift; vowel/f/θ-based methods are unaffected by construction.
st = []
for test in SPEAKERS:
    sg = seg[(seg.speaker_id == test)].dropna(subset=["med_centroid"])
    contrast = prox.loc[test, "true_contrast_hz_eval(diagnostic)"]
    hc = np.asarray(ref_cent[test]["hiss"])
    hl = np.asarray(ref_cent[test]["hiss_lab"])
    f = F[test]
    pa = f["population_anchors"]
    pop_thr = (pa["c_s"] + pa["c_sh"]) / 2
    h_ref = float(np.mean([prox.hiss_centroid_median_hz[s] for s in f["train"]]))
    for lam in np.round(np.arange(0, 1.01, 0.1), 2):
        sh_ = -lam * contrast
        s_eval = sg[sg.label == "s"].med_centroid.values + sh_
        hcl = np.where(hl == "s", hc + sh_, hc)
        # N6: scale by own hiss median
        k6 = h_ref / np.median(hcl)
        h = np.log(np.clip(hcl, 1, None))
        grid = np.quantile(h, np.linspace(0.05, 0.95, 181))
        best = max(grid, key=lambda t: (np.mean(h < t) * np.mean(h >= t)) * (h[h < t].mean() - h[h >= t].mean()) ** 2)
        st.append({"speaker": test, "lam": lam,
                   "s_called_sh_none": float(np.mean(s_eval < pop_thr)),
                   "s_called_sh_hiss_median": float(np.mean(s_eval * k6 < pop_thr)),
                   "s_called_sh_otsu": float(np.mean(s_eval < np.exp(best)))})
st = pd.DataFrame(st)
st.to_csv(RES / "normalization_stress.csv", index=False)
print(st.groupby("lam")[["s_called_sh_none", "s_called_sh_hiss_median", "s_called_sh_otsu"]].median().round(3))
