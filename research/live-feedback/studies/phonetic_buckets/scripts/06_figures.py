"""All figures for the phonetic-bucket report (static PNGs; run after scripts 01-05).

Palette: the dataviz skill's validated default categorical slots 1-3 (blue, orange, aqua) on a white surface, plus
text inks. Orange and aqua are under 3:1 contrast on white, so every coloured mark also carries a direct label or a
legend entry (the skill's relief rule). No figure uses more than three categorical colours; buckets are encoded by
position and text, never by colour.
"""
from __future__ import annotations

import json

import matplotlib

matplotlib.use("Agg")
import matplotlib.pyplot as plt  # noqa: E402
import numpy as np  # noqa: E402
import pandas as pd  # noqa: E402
from matplotlib.patches import Rectangle  # noqa: E402

from common import BUCKETS, DIPHTHONGS, FEMALE, FIG, MONOPHTHONGS, RES, SPEAKERS  # noqa: E402

BLUE, ORANGE, AQUA = "#257de0", "#f47230", "#00b894"
INK, INK2, GRID, LIGHT = "#191919", "#666666", "#e6e6e6", "#bdbdbd"
plt.rcParams.update({"font.size": 9, "axes.edgecolor": INK2, "axes.labelcolor": INK, "xtick.color": INK2,
                     "ytick.color": INK2, "font.family": "DejaVu Sans"})
NAMES = {"vowel": "1 Vowels", "fricative": "2 Fricatives", "stop": "3 Stops", "affricate": "4 Affricates",
         "nasal": "5 Nasals", "approximant": "6 Approximants"}


def style(ax, grid="x"):
    ax.spines[["top", "right"]].set_visible(False)
    ax.grid(axis=grid, color=GRID, lw=0.8)
    ax.set_axisbelow(True)


def note(fig, text, y=0.01):
    fig.text(0.01, y, text, fontsize=8, color=INK2, ha="left", va="top")


# ---------------------------------------------------------------- fig01: router lag vs sound duration -------------
seg = pd.read_parquet(RES / "segments.parquet")
G = pd.read_parquet(RES / "generalist_segments.parquet")
G = G[G["mode"] == "live"]
fig, ax = plt.subplots(figsize=(8, 4.2))
for k, b in enumerate(BUCKETS[::-1]):
    d = 1000 * seg[seg.bucket == b].dur_s
    r = 1000 * G[G.bucket == b].display_delay_s.dropna()
    y = k
    for vals, off, col, lab in ((d, 0.14, INK2, "sound lasts (label end)"), (r, -0.14, BLUE, "router answer on screen")):
        q10, q50, q90 = np.percentile(vals, [10, 50, 90])
        ax.plot([q10, q90], [y + off] * 2, color=col, lw=2, solid_capstyle="round")
        ax.plot(q50, y + off, "o", ms=8, color=col, mec="white", mew=2, label=lab if k == 0 else None)
    share = (G[G.bucket == b].pipe(lambda g: (g.start_s + g.display_delay_s > g.end_s)[g.display_delay_s.notna()])).mean()
    ax.text(620, y, f"{share:.0%} answered\nafter the sound ended", va="center", fontsize=8, color=INK)
ax.set_yticks(range(len(BUCKETS)), [NAMES[b] for b in BUCKETS[::-1]])
ax.set_xlim(0, 800)
ax.set_xlabel("Time from the labeled start of the sound (ms)")
style(ax)
ax.legend(loc="upper center", bbox_to_anchor=(0.4, 1.12), ncol=2, frameon=False)
fig.suptitle("The router answers after almost every sound has already ended", x=0.01, ha="left", fontsize=11, y=1.03)
note(fig, "How to read: for each bucket, the grey line spans the 10th-90th percentile of how long the sound lasts and the "
          "dot is the median;\nthe blue line is when the live generalist's first correct phone reaches the screen. "
          "Read speech, 7 typical adults (CMU ARCTIC), 101,222 sounds;\ndisplay time excludes capture, network and paint.",
     y=-0.01)
fig.tight_layout()
fig.savefig(FIG / "fig01_router_lag_vs_duration.png", dpi=160, bbox_inches="tight")
plt.close(fig)

# ---------------------------------------------------------------- fig02: within vs pooled separability -------------
C = pd.read_csv(RES / "contrasts.csv")
pick = [
    ("vowel", "iy vs uw (F2)", "Vowels: ee vs oo (F2)"),
    ("vowel", "ih vs iy (F1)", "Vowels: i (sit) vs ee (seat) (F1)"),
    ("vowel", "ae vs eh (F1)", "Vowels: a (cat) vs e (bet) (F1)"),
    ("vowel", "diphthong vs monophthong (formant path length)", "Vowels: moving vs steady (path length)"),
    ("fricative", "s vs sh (place; replication)", "Fricatives: s vs sh (centroid)"),
    ("fricative", "s vs f (sibilant vs non-sibilant)", "Fricatives: s vs f (relative level)"),
    ("fricative", "f vs th (place)", "Fricatives: f vs th (centroid)"),
    ("stop", "t vs p burst place (prevocalic)", "Stops: t vs p (burst centroid)"),
    ("stop", "k vs p burst place (prevocalic)", "Stops: k vs p (burst centroid)"),
    ("affricate", "ch vs sh (largest hiss rise anywhere)", "Affricates: ch vs sh (burst rise)"),
    ("affricate", "sh vs ch (closure: quietest frame, relative level)", "Affricates: ch vs sh (closure depth)"),
    ("nasal", "vowel vs nasal murmur (F1)", "Nasals: nasal vs vowel (F1)"),
    ("nasal", "n vs m murmur (F2)", "Nasals: n vs m (murmur F2)"),
    ("nasal", "n vs m, following-vowel F2 transition", "Nasals: n vs m (vowel transition)"),
    ("approximant", "l vs r (F3)", "Approximants: l vs r (F3)"),
    ("approximant", "y vs w (F2)", "Approximants: y vs w (F2)"),
    ("voicing", "voiced vs voiceless obstruents, all manners (median periodicity)", "Voicing, all obstruents (periodicity)"),
]
rows = []
for b, c, lab in pick:
    r = C[(C.bucket == b) & (C.contrast == c)].iloc[0]
    flip = r.within_auc_median < 0.5
    f = (lambda v: 1 - v) if flip else (lambda v: v)
    rows.append((lab, f(r.within_auc_median), f(r.within_auc_min), f(r.pooled_auc), r.loso_bal_acc_min))
fig, ax = plt.subplots(figsize=(8, 6.4))
for k, (lab, wmed, wmin, pooled, lmin) in enumerate(rows[::-1]):
    lo, hi = min(wmin, wmed), max(wmin, wmed)
    ax.plot([lo, hi], [k, k], color=LIGHT, lw=2)
    ax.plot(wmed, k, "o", ms=8, color=BLUE, mec="white", mew=2, label="within one speaker (median of 7)" if k == 0 else None)
    ax.plot(wmin, k, "|", ms=10, color=BLUE, mew=2, label="within one speaker (worst of 7)" if k == 0 else None)
    ax.plot(pooled, k - 0.2, "D", ms=7, color=ORANGE, mec="white", mew=1.5, label="all speakers pooled, no normalization" if k == 0 else None)
ax.axvline(0.5, color=INK2, lw=1, ls=":")
ax.text(0.505, len(rows) - 0.4, "chance", fontsize=8, color=INK2)
ax.set_yticks(range(len(rows)), [r[0] for r in rows[::-1]])
ax.set_xlim(0.38, 1.0)
ax.set_xlabel("Separability, ROC-AUC (0.5 = no information, 1.0 = perfect ranking)")
style(ax)
ax.legend(loc="lower center", bbox_to_anchor=(0.4, 1.0), ncol=3, frameon=False, fontsize=8)
fig.suptitle("Cheap cues: strong inside one person for some contrasts, near chance for others", x=0.01, ha="left",
             fontsize=11)
note(fig, "How to read: each row is one contrast and one pre-chosen cue. Blue dot = median within-speaker AUC, blue tick "
          "= the worst speaker,\norange diamond = AUC with all 7 speakers pooled on one scale. A big gap between blue "
          "and orange means one population scale\nmisplaces people (the S/SH problem). Script 04; results/contrasts.csv.",
     y=-0.01)
fig.tight_layout()
fig.savefig(FIG / "fig02_within_vs_pooled_separability.png", dpi=160, bbox_inches="tight")
plt.close(fig)

# ---------------------------------------------------------------- fig03: router bucket confusion -------------------
cm = pd.read_csv(RES / "generalist_bucket_confusion_live.csv", index_col=0)
cm = cm.reindex(index=BUCKETS, columns=BUCKETS + ["∅"]).fillna(0)
fig, ax = plt.subplots(figsize=(7.2, 4.4))
from matplotlib.colors import LinearSegmentedColormap  # noqa: E402

cmap = LinearSegmentedColormap.from_list("blue", ["#ffffff", "#cfe2f9", BLUE, "#0b3f7a"])
ax.imshow(cm.values, cmap=cmap, vmin=0, vmax=1, aspect="auto")
for i in range(cm.shape[0]):
    for j in range(cm.shape[1]):
        v = cm.values[i, j]
        ax.text(j, i, f"{100 * v:.0f}" if v >= 0.005 else "·", ha="center", va="center", fontsize=8,
                color="white" if v > 0.55 else INK)
ax.set_xticks(range(cm.shape[1]), [NAMES.get(c, c).split(" ", 1)[-1] if c != "∅" else "nothing" for c in cm.columns],
              rotation=30, ha="right")
ax.set_yticks(range(cm.shape[0]), [NAMES[b] for b in cm.index])
ax.set_xlabel("Bucket of the router's main emitted phone")
ax.set_ylabel("Bucket of the dictionary label")
fig.suptitle("The router rarely puts a sound in the wrong bucket (live replay, % of labeled sounds)", x=0.01,
             ha="left", fontsize=11)
note(fig, "How to read: each row sums to 100 %. The diagonal is the share of sounds whose highest-confidence emitted "
          "phone lands\nin the same bucket; off-diagonal cells are bucket errors. Labels are dictionary phones aligned "
          "automatically,\nso some 'errors' are the speaker's real pronunciation. Script 02.", y=-0.01)
fig.tight_layout()
fig.savefig(FIG / "fig03_router_bucket_confusion.png", dpi=160, bbox_inches="tight")
plt.close(fig)

# ---------------------------------------------------------------- fig04: vowel spaces by speaker -------------------
D = pd.read_parquet(RES / "segment_cues.parquet")
V = D[(D.bucket == "vowel") & (D.dur_s >= 0.05)]
fig, axes = plt.subplots(1, 7, figsize=(14, 3.6), sharex=True, sharey=True)
LAB = {"iy": "ee", "ih": "i", "eh": "e", "ae": "a", "aa": "ah", "ah": "uh", "ao": "aw", "uh": "oo(k)", "uw": "oo"}
for ax, s in zip(axes, SPEAKERS):
    vs = V[V.speaker == s]
    med = vs[vs.cmu.isin(MONOPHTHONGS)].groupby("cmu")[["F1_50", "F2_50"]].median()
    ax.scatter(med.F2_50, med.F1_50, s=22, color=INK2, zorder=3)
    for c, r in med.iterrows():
        ax.text(r.F2_50, r.F1_50 - 25, LAB[c], fontsize=7, color=INK, ha="center", va="bottom")
    for c in ("ay", "aw", "oy"):
        dd = vs[vs.cmu == c][["F1_20", "F2_20", "F1_80", "F2_80"]].median()
        ax.annotate("", xy=(dd.F2_80, dd.F1_80), xytext=(dd.F2_20, dd.F1_20),
                    arrowprops=dict(arrowstyle="-|>", color=BLUE, lw=1.6))
    ax.set_title(f"{s} ({'F' if s in FEMALE else 'M'})", fontsize=9, color=INK)
    style(ax, "both")
axes[0].invert_xaxis()
axes[0].invert_yaxis()
axes[0].set_ylabel("F1 (Hz), mouth more open ↓")
for ax in axes:
    ax.set_xlabel("F2 (Hz), tongue front ←")
axes[3].text(0.5, -0.32, "", transform=axes[3].transAxes)
fig.suptitle("Each speaker's vowel map has the same shape but sits in a different place; diphthongs are paths",
             x=0.01, ha="left", fontsize=11, y=1.02)
note(fig, "How to read: one panel per speaker, axes reversed as in a phonetics chart (front vowels left, open vowels low). "
          "Grey dots = median of each steady vowel at its midpoint (labels: ee, i, e, a, ah, uh, aw, oo).\nBlue arrows = median "
          "path of the moving vowels in 'bike', 'how' and 'boy', from 20 % to 80 % of the vowel. Crude LPC formants on "
          "connected read speech; dictionary labels. Script 03.", y=-0.02)
fig.tight_layout()
fig.savefig(FIG / "fig04_vowel_maps_by_speaker.png", dpi=160, bbox_inches="tight")
plt.close(fig)

# ---------------------------------------------------------------- fig05: stop release by context -------------------
R = pd.read_csv(RES / "stop_release.csv")
R = R[(R.threshold_db == 6.0) & (R.cmu != "all")]
order = ["p", "t", "k", "b", "d", "g"]
ctxs = [("before vowel", BLUE), ("before consonant", AQUA), ("before pause", ORANGE)]
fig, ax = plt.subplots(figsize=(7.5, 3.8))
w = 0.26
for k, (cx, col) in enumerate(ctxs):
    sub = R[R.context == cx].set_index("cmu").reindex(order)
    xs = np.arange(len(order)) + (k - 1) * w
    ax.bar(xs, sub.release_detected, width=w - 0.03, color=col, label=cx)
    for x, v, n in zip(xs, sub.release_detected, sub.n):
        if n < 30:
            ax.text(x, v + 0.02, f"n={n}", ha="center", fontsize=6.5, color=INK2, rotation=90)
ax.set_xticks(range(len(order)), order)
ax.set_ylim(0, 1.08)
ax.set_ylabel("Share with a detected release burst")
ax.set_xlabel("Stop (dictionary label)")
style(ax, "y")
ax.legend(frameon=False, ncol=3, loc="upper center", bbox_to_anchor=(0.5, 1.13))
fig.suptitle("A simple burst detector misses many releases, most of all on b and d", x=0.01, ha="left", fontsize=11,
             y=1.04)
note(fig, "How to read: bar height = share of stops whose 1-8 kHz level rises by at least 6 dB within 20 ms on a "
          "noise-dominated frame\n(a-priori rule, not tuned). Colour = what follows the stop. Small groups are marked "
          "with n. A missed burst here is a detector\nlimit as often as a truly unreleased stop: ARCTIC is careful read "
          "speech. Script 04.", y=-0.01)
fig.tight_layout()
fig.savefig(FIG / "fig05_stop_release_by_context.png", dpi=160, bbox_inches="tight")
plt.close(fig)

# ---------------------------------------------------------------- fig06: SKETCH of the ribbon grammar -------------
CID = "bdl_arctic_b0058"
S = seg[(seg.clip_id == CID) & (seg.end_s <= 1.02)]
Gc = G[G.clip_id == CID]
fig, ax = plt.subplots(figsize=(11, 3.6))
y0 = 1.0
lane = 0
for r in S.itertuples():
    a, b = 1000 * r.start_s, 1000 * r.end_s
    if r.bucket == "silence":
        ax.add_patch(Rectangle((a, y0 - 0.02), b - a, 0.04, color=GRID))
        continue
    if r.bucket == "vowel":
        if r.cmu in DIPHTHONGS:
            ax.annotate("", xy=(b - 8, y0 + 0.18), xytext=(a + 8, y0 - 0.12),
                        arrowprops=dict(arrowstyle="-|>", color=INK, lw=2))
        else:
            ax.plot((a + b) / 2, y0, "o", ms=9, color=INK)
            ax.plot((a + b) / 2, y0, "o", ms=17, mfc="none", mec=INK2, mew=1)
    elif r.bucket == "fricative":
        xs = np.linspace(a, b, 40)
        ax.plot(xs, y0 + 0.05 * np.sin(xs / 3.0) * np.cos(xs / 1.3), color=INK, lw=1.5)
    elif r.bucket == "stop":
        ax.plot([a + 4, a + 4], [y0 - 0.15, y0 + 0.15], color=INK, lw=3)
        ax.plot(b - 6, y0 + 0.2, marker="*", ms=11, color=INK)
    elif r.bucket == "affricate":
        ax.plot([a + 4, a + 4], [y0 - 0.15, y0 + 0.15], color=INK, lw=3)
        xs = np.linspace(a + 12, b, 25)
        ax.plot(xs, y0 + 0.05 * np.sin(xs / 3.0) * np.cos(xs / 1.3), color=INK, lw=1.5)
        ax.add_patch(Rectangle((a - 2, y0 - 0.22), b - a + 4, 0.44, fill=False, ec=INK2, lw=0.8, ls="--"))
    elif r.bucket == "nasal":
        ax.add_patch(Rectangle((a + 3, y0 - 0.06), b - a - 6, 0.12, color=INK2))
    elif r.bucket == "approximant":
        ax.add_patch(Rectangle((a + 3, y0 - 0.08), b - a - 6, 0.16, fill=False, ec=INK, lw=1.2))
    ax.text((a + b) / 2, y0 - 0.36, r.cmu if r.cmu != "pau" else "", ha="center", fontsize=8, color=INK2)
    gg = Gc[(Gc.start_s == r.start_s) & (Gc.cmu == r.cmu)]
    if len(gg) and np.isfinite(gg.display_delay_s.iloc[0]):
        t = 1000 * (r.start_s + gg.display_delay_s.iloc[0])
        yy = y0 - 0.58 - 0.07 * (lane % 4)
        lane += 1
        ax.plot([a, b], [yy, yy], color=LIGHT, lw=3, solid_capstyle="butt")
        ax.annotate("", xy=(t, yy), xytext=(a, yy), arrowprops=dict(arrowstyle="-|>", color=BLUE, lw=1))
ax.text(0, y0 + 0.42, "Ribbon (drawn from the fast acoustic cue as the sound happens)", fontsize=8.5, color=INK)
ax.text(0, y0 - 0.5, "Router confirmation (grey = the sound itself; blue arrow = from its start to when its phone reaches the screen)",
        fontsize=8.5, color=BLUE)
ax.set_ylim(0.1, 1.55)
ax.set_xlim(-10, 1030)
ax.set_yticks([])
ax.set_xlabel("Time in the recording (ms) - 'We must achieve...' (bdl, CMU ARCTIC b0058)")
style(ax)
fig.suptitle("SKETCH (not a product design): the six proposed glyphs on real timings, with the router's lag",
             x=0.01, ha="left", fontsize=11, y=1.02)
note(fig, "How to read: glyphs follow the proposed table (dot = steady vowel, arrow = moving vowel, wavy line = fricative, "
          "bar + star = stop with release, bar + wavy line in a dashed box = affricate,\ngrey band = nasal, open box = "
          "approximant); positions are the ARCTIC label times. Every blue arrow ends after its glyph has finished: "
          "confirmation can only restyle the past.", y=-0.02)
fig.tight_layout()
fig.savefig(FIG / "fig06_SKETCH_ribbon_on_real_timings.png", dpi=160, bbox_inches="tight")
plt.close(fig)
print("figures written to", FIG)
