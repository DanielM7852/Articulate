"""All figures for the speaker-normalization report (static PNG, light mode, colour-blind-safe palette:
blue = S-related, orange = SH-related, aqua = a third series; every series directly labelled; one y-axis per plot).
Run after scripts 01-06.
"""
from __future__ import annotations

import json

import matplotlib

matplotlib.use("Agg")
import matplotlib.pyplot as plt  # noqa: E402
import numpy as np  # noqa: E402
import pandas as pd  # noqa: E402

from common import (AQUA, BLUE, FIG, GRID, INK, INK2, ORANGE, RES, SPEAKERS, folds, load_manifest,  # noqa: E402
                    load_specialist, style)
from fricatives.audio import load_wav  # noqa: E402

plt.rcParams.update({"font.size": 9, "axes.titlesize": 10, "axes.labelcolor": INK, "text.color": INK,
                     "figure.dpi": 150, "savefig.bbox": "tight"})
F = {f["test"]: f for f in folds()}
seg = pd.read_csv(RES / "segments_verified.csv")
SPK_DESC = {"awb": "Scottish M", "bdl": "US M", "clb": "US F", "jmk": "Canadian M", "ksp": "Indian M",
            "rms": "US M", "slt": "US F"}


def save(fig, name):
    fig.savefig(FIG / name)
    plt.close(fig)
    print("wrote", name)


# ------------------------------------------------------------------ fig01: S vs SH spectra + centroid on real frames
man = load_manifest()
_b = seg[seg.speaker_id == "bdl"]
clip = sorted(set(_b[_b.label == "sh"].clip_id) & set(_b[_b.label == "s"].clip_id))[0]
ivs = man[man.clip_id == clip]
x, _ = load_wav(ivs.wav_path.iloc[0])
fig, axes = plt.subplots(1, 2, figsize=(10, 3.6), sharey=True)
freq = np.fft.rfftfreq(512, 1 / 16000)
for ax, lab, col in zip(axes, ("s", "sh"), (BLUE, ORANGE)):
    r = ivs[ivs.label == lab].assign(d=lambda v: v.end_s - v.start_s).sort_values("d").iloc[-1]  # longest
    mid = int((r.start_s + r.end_s) / 2 * 16000)
    fr = x[mid - 200: mid + 200].astype(float)
    P = np.abs(np.fft.rfft(fr * np.hanning(400), 512)) ** 2
    db = 10 * np.log10(P + 1e-12)
    db -= db.max()
    band = (freq >= 1000) & (freq <= 8000)
    c = (P[band] * freq[band]).sum() / P[band].sum()
    ax.axvspan(1, 8, color=GRID, alpha=0.5, lw=0)
    ax.plot(freq / 1000, db, color=col, lw=1.6)
    ax.axvline(c / 1000, color=INK, lw=1.2, ls="--")
    ax.text(c / 1000 + 0.1, -5, f"centroid\n{c:,.0f} Hz", fontsize=8, color=INK, va="top")
    ax.text(1.05, -62, "1–8 kHz band used\nfor the centroid", fontsize=7, color=INK2)
    word = {"s": "/s/", "sh": "/ʃ/"}[lab]
    ax.set_title(f"{word} in '{r.prompt}' segment of {clip} (one 25 ms frame)")
    ax.set_xlabel("Frequency (kHz)")
    ax.set_ylim(-70, 3)
    style(ax)
axes[0].set_ylabel("Power (dB re frame maximum)")
fig.suptitle("One real frame of each sound (speaker bdl): /ʃ/ puts its energy lower, so its centroid is lower",
             x=0.02, ha="left", fontsize=10)
save(fig, "fig01_frame_spectra_centroid.png")

# ------------------------------------------------------------------ fig02: per-speaker distributions raw vs calibrated
sp = load_specialist(["speaker_id", "seg_label", "known", "centroid", "centroid_cal"])
clean = sp[sp.known & sp.seg_label.isin(["s", "sh"])]
fig, axes = plt.subplots(7, 2, figsize=(10, 13), sharex="col")
for i, spk in enumerate(SPEAKERS):
    d = clean[clean.speaker_id == spk]
    f = F[spk]
    for j, (col, rng_, bins) in enumerate((("centroid", (1500, 8000), 80), ("centroid_cal", (-2.5, 2.5), 80))):
        ax = axes[i, j]
        for lab, c, name in (("s", BLUE, "S"), ("sh", ORANGE, "SH")):
            v = d.loc[d.seg_label == lab, col]
            ax.hist(v, bins=np.linspace(*rng_, bins), density=True, color=c, alpha=0.45, lw=0)
            ax.hist(v, bins=np.linspace(*rng_, bins), density=True, histtype="step", color=c, lw=1.2)
        if j == 0:
            pthr = (f["population_anchors"]["c_s"] + f["population_anchors"]["c_sh"]) / 2
            ethr = (f["enrolment_anchors"]["c_s"] + f["enrolment_anchors"]["c_sh"]) / 2
            ax.axvline(pthr, color=INK, lw=1.2, ls="--")
            ax.axvline(ethr, color=INK, lw=1.2, ls=":")
            ax.set_ylabel(f"{spk}\n({SPK_DESC[spk]})", rotation=0, ha="right", va="center")
        else:
            ax.axvline(0, color=INK, lw=1.2, ls=":")
        ax.set_yticks([])
        style(ax)
        ax.grid(False)
        if i == 0:
            ymax = ax.get_ylim()[1]
            if j == 0:
                ax.text(5900, ymax * 0.75, "S", color=BLUE, fontweight="bold")
                ax.text(3300, ymax * 0.75, "SH", color=ORANGE, fontweight="bold")
            else:
                ax.text(0.6, ymax * 0.75, "S", color=BLUE, fontweight="bold")
                ax.text(-0.9, ymax * 0.75, "SH", color=ORANGE, fontweight="bold")
axes[0, 0].set_title("Raw centroid (Hz)\n-- population threshold   ··· enrolment threshold")
axes[0, 1].set_title("Calibrated centroid (speaker's own S–SH distance = 1)\n··· threshold at 0")
axes[-1, 0].set_xlabel("Spectral centroid, 1–8 kHz (Hz)")
axes[-1, 1].set_xlabel("Calibrated centroid (unitless; + = S side)")
fig.suptitle("Gated S and SH frames per test speaker (non-enrolment clips): calibration moves and rescales each "
             "speaker,\nbut cannot pull apart distributions that overlap (ksp, rms)", x=0.02, ha="left", fontsize=10)
fig.tight_layout()
save(fig, "fig02_centroid_distributions_raw_vs_calibrated.png")

# ------------------------------------------------------------------ fig03: LTAS per speaker (s, sh, f/θ)
L = np.load(RES / "ltas_by_speaker.npz")
fq = L["freq"] / 1000
fig, axes = plt.subplots(2, 4, figsize=(12, 5.6), sharex=True, sharey=True)
for ax, spk in zip(axes.flat, SPEAKERS):
    for cls, c, name in (("s", BLUE, "/s/"), ("sh", ORANGE, "/ʃ/"), ("f", AQUA, "/f/")):
        p = L[f"{spk}|{cls}"]
        db = 10 * np.log10(p + 1e-20)
        db -= db[(L["freq"] >= 1000) & (L["freq"] < 2000)].mean()
        m = L["freq"] >= 500
        ax.plot(fq[m], db[m], color=c, lw=1.5)
        ax.text(7.95, db[(L["freq"] >= 7000) & (L["freq"] < 7600)].mean(), name, color=INK, fontsize=7, va="center")
    ax.set_title(f"{spk} ({SPK_DESC[spk]})")
    ax.axhline(0, color=INK2, lw=0.6)
    style(ax)
    ax.set_xlim(0.5, 8.6)
    ax.set_ylim(-40, 30)
axes.flat[-1].axis("off")
axes.flat[-1].text(0, 0.5, "Each curve: long-term average spectrum of\nall frames of that sound in 80 random clips,\n"
                   "in dB relative to its own 1–2 kHz level.\n\nawb: /s/ and even /f/ lose energy above\n~4 kHz; no "
                   "other speaker's /f/ does.\nThat points to the recording chain (or a\nspeaker-wide trait); it "
                   "cannot be decided\nfrom one session per speaker.", fontsize=8, color=INK, va="center")
for ax in axes[:, 0]:
    ax.set_ylabel("Level (dB re 1–2 kHz)")
for ax in axes[1, :3]:
    ax.set_xlabel("Frequency (kHz)")
fig.suptitle("Long-term spectra of /s/, /ʃ/ and /f/ per speaker: awb's high frequencies are attenuated across "
             "sounds", x=0.02, ha="left", fontsize=10)
fig.tight_layout()
save(fig, "fig03_ltas_by_speaker.png")

# ------------------------------------------------------------------ fig04: separability vs decision boundary
sp2 = load_specialist(["speaker_id", "seg_label", "known", "p_lr"])
fig, axes = plt.subplots(1, 2, figsize=(11, 3.8))
ax = axes[0]
d = seg[seg.speaker_id == "rms"]
for lab, c, name in (("s", BLUE, "S segments"), ("sh", ORANGE, "SH segments")):
    v = d.loc[d.label == lab, "med_p_lr"].dropna()
    ax.hist(v, bins=np.linspace(0, 1, 41), color=c, alpha=0.5, lw=0)
    ax.hist(v, bins=np.linspace(0, 1, 41), histtype="step", color=c, lw=1.2)
ax.axvline(0.5, color=INK, ls="--", lw=1.2)
ax.text(0.51, ax.get_ylim()[1] * 0.9, "decision threshold 0.5", fontsize=8)
ax.text(0.53, ax.get_ylim()[1] * 0.55, "S segments\n(blue)", color=INK, fontsize=8)
ax.text(0.88, ax.get_ylim()[1] * 0.75, "SH segments\n(orange)", color=INK, fontsize=8)
ax.set_xlabel("Population logistic regression: segment median p(SH)")
ax.set_ylabel("Segments (count)")
ax.set_title("rms: almost perfectly ranked (AUC 0.999) yet F1 0.35:\nthe two groups are separate, "
             "but both sit above 0.5")
style(ax)
ax = axes[1]
auc = pd.read_csv(RES / "segment_auc_by_system.csv", index_col=0)
ver = json.loads((RES / "f1_verification.json").read_text())
for sysn, col, c, mk in (("rule", "seg_auc_centroid", BLUE, "o"), ("lr", "seg_auc_p_lr", ORANGE, "s"),
                         ("rule_cal", "seg_auc_centroid", AQUA, "^")):
    xs = [auc.loc[s, col] for s in SPEAKERS]
    ys = [ver[sysn]["per_speaker_f1"][s] for s in SPEAKERS]
    ax.scatter(xs, ys, color=c, marker=mk, s=40, edgecolor="white", linewidth=1, zorder=3)
    for s, xx, yy in zip(SPEAKERS, xs, ys):
        if yy < 0.8:
            ax.text(xx - 0.002, yy, f"{s} ({sysn})", fontsize=7, ha="right", va="center")
ax.text(0.935, 0.30, "o rule (population centroid threshold)\n■ lr (population logistic regression)\n"
        "▲ rule_cal (same centroid, personal threshold)", fontsize=7.5, color=INK)
ax.set_xlabel("Within-speaker segment ROC-AUC (separability)")
ax.set_ylabel("Macro F1 at the system's threshold")
ax.set_title("Separability is high for everyone; F1 drops only\nwhere the threshold is misplaced")
ax.set_xlim(0.93, 1.002)
style(ax)
fig.tight_layout()
save(fig, "fig04_separability_vs_decision_boundary.png")

# ------------------------------------------------------------------ fig05: calibration transform + noise amplification
na = pd.read_csv(RES / "noise_amplification.csv", index_col=0)
fig, axes = plt.subplots(1, 2, figsize=(11, 3.8))
ax = axes[0]
cc = np.linspace(2000, 7500, 50)
for spk, c in (("awb", BLUE), ("clb", ORANGE), ("rms", AQUA)):
    a = F[spk]["enrolment_anchors"]
    y = (cc - (a["c_s"] + a["c_sh"]) / 2) / (a["c_s"] - a["c_sh"])
    ax.plot(cc, y, color=c, lw=2)
    ax.text(7550, y[-1], f"{spk}: mid {0.5 * (a['c_s'] + a['c_sh']):,.0f} Hz,\nslope 1/{a['c_s'] - a['c_sh']:,.0f} Hz",
            fontsize=7, va="center")
ax.axhline(0, color=INK2, lw=0.6)
ax.set_xlim(2000, 9800)
ax.set_xlabel("Raw centroid (Hz)")
ax.set_ylabel("Calibrated centroid (unitless)")
ax.set_title("The calibration is a straight line per speaker:\nshift by the speaker's midpoint, divide by their S–SH gap")
style(ax)
ax = axes[1]
xs = na.contrast_hz_eval_medians
ys = (na.within_sd_s_cal_units + na.within_sd_sh_cal_units) / 2
ax.scatter(xs, ys, color=BLUE, s=40, edgecolor="white", zorder=3)
for s in na.index:
    ax.text(xs[s] + 20, ys[s], s, fontsize=8, va="center")
ax.set_xlabel("Speaker's own S–SH gap (Hz, median of segments)")
ax.set_ylabel("Within-sound SD after calibration\n(fraction of the speaker's S–SH gap)")
ax.set_title("Smaller natural gap → the same frame-to-frame noise\nlooks 2–3x larger after calibration")
style(ax)
fig.tight_layout()
save(fig, "fig05_calibration_transform_and_noise.png")

# ------------------------------------------------------------------ fig06: stress test
st = pd.read_csv(RES / "stress_shifted_s.csv")
ns = pd.read_csv(RES / "normalization_stress.csv")
fig, axes = plt.subplots(1, 2, figsize=(11, 3.9))
ax = axes[0]
for case, col, c, name in (("C1_enrol_with_shifted_s", "s_shown_position_personal_median", ORANGE,
                            "personal calibration, enrolled\nwith the shifted /s/"),
                           ("C2_enrol_with_correct_s", "s_shown_position_personal_median", AQUA,
                            "personal calibration, enrolled\nwith a correct /s/"),
                           ("C1_enrol_with_shifted_s", "s_shown_position_population_median", BLUE,
                            "population reference\n(no personal anchors)")):
    g = st[st.case == case].groupby("lam")[col].median()
    g = g[g.index < 1.0]
    ax.plot(g.index, g.values, color=c, lw=2, marker="o", ms=4)
    dy = {"personal calibration, enrolled\nwith a correct /s/": 0.0, "population reference\n(no personal anchors)": -0.06}
    ax.text(0.92, g.values[-1] + dy.get(name, 0), name, fontsize=7, va="center")
ax.set_xlim(0, 1.35)
ax.set_ylim(-0.02, 1.08)
ax.set_xlabel("Synthetic shift of /s/ towards /ʃ/ (fraction of speaker's own S–SH gap)")
ax.set_ylabel("Displayed position of /s/ (0 = S, 1 = SH)\nmedian over 7 speakers")
ax.set_title("SYNTHETIC: a learner whose /s/ drifts towards /ʃ/.\nCalibrating on that /s/ hides the drift")
style(ax)
ax = axes[1]
g = ns.groupby("lam").median(numeric_only=True)
for col, c, name in (("s_called_sh_none", BLUE, "no normalization"), ("s_called_sh_hiss_median", AQUA,
                                                                       "scale by own median hiss\n(label-free, self-referenced)"),
                     ("s_called_sh_otsu", ORANGE, "own 2-cluster split\n(label-free, self-referenced)")):
    ax.plot(g.index, g[col], color=c, lw=2, marker="o", ms=4)
    ax.text(1.02, g[col].values[-1] + {"s_called_sh_none": 0.05, "s_called_sh_hiss_median": -0.06}.get(col, 0.02),
            name, fontsize=7, va="center")
ax.set_xlim(0, 1.45)
ax.set_xlabel("Synthetic shift of /s/ towards /ʃ/ (fraction of speaker's own S–SH gap)")
ax.set_ylabel("Share of /s/ segments shown as SH\nmedian over 7 speakers")
ax.set_title("SYNTHETIC: label-free self-referenced references\nabsorb part (hiss median) or all (2-cluster) of the error")
style(ax)
fig.tight_layout()
save(fig, "fig06_stress_test_concealment.png")

# ------------------------------------------------------------------ fig07: enrolment size
es = pd.read_csv(RES / "enrolment_size.csv")
fig, axes = plt.subplots(1, 2, figsize=(11, 3.6), sharey=True)
for ax, col, ttl in ((axes[0], "f1_median", "Median over 300 random enrolments"),
                     (axes[1], "f1_p05", "Unlucky enrolment (5th percentile)")):
    for spk in SPEAKERS:
        g = es[es.speaker == spk].set_index("k_clips")[col]
        ax.plot(g.index, g.values, color=BLUE, lw=1.4, marker="o", ms=3)
        ax.text(21, g.values[-1], spk, fontsize=7, va="center")
    ax.set_xscale("log")
    ax.set_xticks([1, 2, 3, 5, 10, 20])
    ax.set_xticklabels(["1", "2", "3", "5", "10", "20"])
    ax.set_xlabel("Enrolment clips used (each ≈ 3 s of read speech)")
    ax.set_title(ttl)
    style(ax)
axes[0].set_ylabel("Calibrated rule, segment macro F1")
fig.suptitle("Calibration quality vs amount of enrolment speech: medians plateau by ~3 clips; bad draws need 10+",
             x=0.02, ha="left", fontsize=10)
fig.tight_layout()
save(fig, "fig07_enrolment_size.png")

# ------------------------------------------------------------------ fig08: normalization comparison
nl = pd.read_csv(RES / "normalization_loso.csv")
order = ["none", "sonorant_cent", "eq_nonhiss", "eq_f_th", "vtl_formants", "eq_f_th+vtl", "hiss_median",
         "otsu_2class", "enrolment_cal"]
label = {"none": "N0 none (population)", "sonorant_cent": "N3 sonorant centroid scale", "eq_nonhiss":
         "N5 EQ from non-hiss speech", "eq_f_th": "N4 EQ from /f/,/θ/", "vtl_formants": "N2 vowel-formant (VTL) scale",
         "eq_f_th+vtl": "N4+N2 EQ /f θ/ + VTL", "hiss_median": "N6 own hiss median ⚠ self-ref",
         "otsu_2class": "N7 own 2-cluster ⚠ self-ref", "enrolment_cal": "N1 enrolment ⚠ needs correct S, SH"}
summ = json.loads((RES / "normalization_summary.json").read_text())["methods"]
fig, axes = plt.subplots(1, 2, figsize=(11.5, 4.2), sharey=True)
for k, m in enumerate(order):
    d = nl[nl.method == m]
    axes[0].scatter(d.f1, [k] * len(d), color=INK2, s=14, zorder=2)
    axes[0].scatter([summ[m]["pooled_f1"]], [k], color=BLUE, marker="D", s=45, zorder=3, edgecolor="white")
    axes[1].scatter(d.thr_error_contrast_units, [k] * len(d), color=INK2, s=14, zorder=2)
    low = d[d.f1 < 0.6].sort_values("f1")
    if len(low):
        axes[0].text(low.f1.min(), k + 0.28, "below 0.6: " + ", ".join(low.speaker), fontsize=6.5, color=INK2)
axes[0].set_yticks(range(len(order)))
axes[0].set_yticklabels([label[m] for m in order])
axes[0].set_xlabel("Segment macro F1 (grey = one speaker; blue diamond = pooled)")
axes[0].set_title("EXPLORATORY, leave-one-speaker-out")
axes[1].axvline(0, color=INK, lw=0.8)
axes[1].axvspan(-0.25, 0.25, color=GRID, alpha=0.6, lw=0)
axes[1].set_xlim(-2.5, 1.5)
axes[1].set_xlabel("Threshold error (units of the speaker's own S–SH gap; 0 = ideal)")
axes[1].set_title("Where the threshold lands vs the speaker's own boundary")
for ax in axes:
    style(ax)
    ax.grid(axis="x", color=GRID)
fig.tight_layout()
save(fig, "fig08_normalization_comparison.png")

# ------------------------------------------------------------------ fig09: scale proxies vs true midpoint
px = pd.read_csv(RES / "normalization_scale_proxies.csv", index_col=0)
fig, axes = plt.subplots(1, 3, figsize=(11.5, 3.5), sharey=True)
for ax, col, xl in ((axes[0], "dF_vowel_formant_spacing_hz", "Vowel formant spacing ΔF (Hz)\n(↑ = shorter vocal tract)"),
                    (axes[1], "sonorant_centroid_median_hz", "Median 1–8 kHz centroid of\nlabel-free non-hiss frames (Hz)"),
                    (axes[2], "hiss_centroid_median_hz", "Median centroid of label-free\nhiss frames (Hz) ⚠ self-referenced")):
    xs, ys = px[col], px["true_midpoint_hz_eval(diagnostic)"]
    ax.scatter(xs, ys, color=BLUE, s=40, edgecolor="white", zorder=3)
    for s in px.index:
        ax.text(xs[s], ys[s] + 60, s, fontsize=7, ha="center")
    r = np.corrcoef(xs, ys)[0, 1]
    ax.set_title(f"Pearson r = {r:.2f} (n = 7 speakers)")
    ax.set_xlabel(xl)
    style(ax)
axes[0].set_ylabel("Speaker's S/SH midpoint (Hz)\n(diagnostic: from evaluation labels)")
fig.suptitle("Which information that needs no correct /s/ or /ʃ/ predicts where a speaker's S/SH boundary lies?",
             x=0.02, ha="left", fontsize=10)
fig.tight_layout()
save(fig, "fig09_scale_proxies.png")

# ------------------------------------------------------------------ fig10: variance decomposition
vd = json.loads((RES / "variance_decomposition.json").read_text())["share_of_variance"]
fig, ax = plt.subplots(figsize=(8, 2.6))
names = ["S vs SH (the contrast)", "Speaker (anatomy + habit + dialect + recording, inseparable)",
         "Phonetic context (6 coarse categories)", "Residual (token, alignment, measurement)"]
vals = list(vd.values())
ax.barh(range(4)[::-1], vals, color=BLUE, height=0.55)
for i, v in enumerate(vals):
    ax.text(v + 0.01, 3 - i, f"{100 * v:.1f}%", va="center", fontsize=8)
ax.set_yticks(range(4)[::-1])
ax.set_yticklabels(names)
ax.set_xlim(0, 0.65)
ax.set_xlabel("Share of variance in segment median centroid (sequential sums of squares)")
ax.set_title("Who moves the centroid? Speaker differences are larger than the S/SH contrast itself", loc="left")
style(ax)
ax.grid(axis="x", color=GRID)
ax.grid(axis="y", visible=False)
save(fig, "fig10_variance_decomposition.png")
