"""One diagnostic comparison figure (static PNG, light mode).

Top: two example clips, chosen by rule, not by eye: the first clip (by id) containing both S and SH for a held-out
US speaker (slt) and for the speaker with the high-frequency roll-off (awb). For each: the spectrogram, the 0..1
S->SH traces of three live systems, and the generalist's raw P(s)+P(ʃ) per frame.
Bottom: segment-level macro F1 per system (one dot per speaker, diamond = pooled), and live onset delay per system.
"""
from __future__ import annotations

import json
from pathlib import Path

import matplotlib

matplotlib.use("Agg")
import matplotlib.pyplot as plt  # noqa: E402
import numpy as np  # noqa: E402
import pandas as pd  # noqa: E402

from . import manifest  # noqa: E402
from .audio import load_wav  # noqa: E402
from .evaluate import Data  # noqa: E402

# Default reference palette, categorical slots 1-3 (validated all-pairs, light mode). Orange and aqua sit below 3:1
# contrast on white, so every trace carries a direct label (relief rule).
BLUE, ORANGE, AQUA = "#257de0", "#f47230", "#00b894"
INK, INK2, GRID = "#191919", "#666666", "#e6e6e6"
TRACES = [("gen_live", "Generalist, live (P(ʃ) share)", BLUE), ("rule_cal", "Calibrated centroid rule", ORANGE),
          ("lr", "Logistic regression", AQUA)]
NAMES = {"gen_offline": "Generalist, offline*", "gen_live": "Generalist, live", "rule": "Centroid rule",
         "rule_cal": "Centroid rule, calibrated", "rule_cal_ema": "Calibrated rule + smoothing",
         "lr": "Logistic regression", "lr_bands": "Logistic regression + bands", "lr_cal": "Logistic regression, calibrated"}


def _style(ax):
    ax.spines[["top", "right"]].set_visible(False)
    ax.spines[["left", "bottom"]].set_color(INK2)
    ax.tick_params(colors=INK2, labelsize=8)
    ax.grid(axis="y", color=GRID, linewidth=0.8)
    ax.set_axisbelow(True)


def _pick(seg: pd.DataFrame, spk: str) -> str:
    both = seg[seg.speaker_id == spk].groupby("clip_id").label.agg(set)
    return sorted(c for c, labs in both.items() if {"s", "sh"} <= labs)[0]


def _shade(ax, ivs, ymax=1.0, text=True):
    for r in ivs:
        if r.label in ("s", "sh"):
            ax.axvspan(r.start_s, r.end_s, color="#f2f2f2", zorder=0)
            if text:
                ax.text((r.start_s + r.end_s) / 2, ymax, r.label, ha="center", va="bottom", fontsize=8, color=INK)


def diagnostic(manifest_path: Path, cache: Path, results: Path) -> Path:
    man = manifest.load(manifest_path)
    ac = pd.read_parquet(cache / "specialist.parquet")
    gen = pd.read_parquet(cache / "generalist_frames.parquet")
    phones = pd.read_parquet(cache / "generalist_phones.parquet")
    d = Data(man, ac, gen, phones)
    seg = pd.read_csv(results / "segments.csv")
    summ = json.loads((results / "summary.json").read_text())
    clips = {spk: _pick(seg, spk) for spk in ("slt", "awb")}
    by = manifest.by_clip(d.man)

    fig = plt.figure(figsize=(14, 12), dpi=130)
    gs = fig.add_gridspec(4, 2, height_ratios=[1.0, 1.25, 0.55, 1.5], hspace=0.5, wspace=0.12)
    for col, (spk, clip) in enumerate(clips.items()):
        ivs = by[clip]
        x, _ = load_wav(ivs[0].wav_path)
        ax0 = fig.add_subplot(gs[0, col])
        ax0.specgram(x, NFFT=400, Fs=16000, noverlap=240, cmap="Greys", vmin=-120)
        ax0.set_ylim(0, 8000)
        ax0.set_yticks([0, 2000, 4000, 6000, 8000], ["0", "2", "4", "6", "8 kHz"])
        words = " ".join(r.prompt for r in ivs if r.label in ("s", "sh"))
        ax0.set_title(f"{clip}  ({spk}{', held-out speaker' if spk == 'slt' else ', muffled high frequencies'})",
                      fontsize=10, color=INK, loc="left")
        for r in ivs:
            if r.label in ("s", "sh"):
                ax0.axvline(r.start_s, color=BLUE, lw=0.6, alpha=0.6)
                ax0.axvline(r.end_s, color=BLUE, lw=0.6, alpha=0.6)
        ax0.tick_params(colors=INK2, labelsize=8)
        del words

        ax1 = fig.add_subplot(gs[1, col], sharex=ax0)
        _shade(ax1, ivs, 1.02)
        for sysname, label, color in TRACES:
            f = d.frames(sysname, clip)
            if sysname == "gen_live":
                ax1.plot(f.t, f.trace, "o", ms=4.5, color=color, mec="white", mew=1, zorder=3)
            else:
                ax1.plot(f.t, f.trace, "-", lw=2, color=color, zorder=2)
        ax1.axhline(0.5, color=INK2, lw=0.8, ls=(0, (2, 3)))
        ax1.set_ylim(-0.05, 1.12)
        ax1.set_yticks([0, 0.5, 1], ["S-like 0", "0.5", "SH-like 1"])
        _style(ax1)
        if col == 0:
            ax1.set_ylabel("S → SH trace", fontsize=9, color=INK)
        # labels in a row above the panel (identity never by colour alone: dots vs lines, plus names)
        x0 = 0.0
        for k, (_, label, color) in enumerate(TRACES):
            mark = "●" if k == 0 else "━"
            ax1.text(x0, 1.13, mark, color=color, fontsize=9, transform=ax1.transAxes, va="bottom")
            ax1.text(x0 + 0.025, 1.13, label, color=INK, fontsize=7.5, transform=ax1.transAxes, va="bottom")
            x0 += 0.36
        ax2 = fig.add_subplot(gs[2, col], sharex=ax0)
        _shade(ax2, ivs, text=False)
        f = d.gen["live"].get(clip)
        if f is not None:
            ax2.fill_between(f.t, 0, f.s + f.sh, step="mid", color=BLUE, alpha=0.85, lw=0)
        a = d.ac[clip]
        ax2.plot(a.t - 0.0125, np.where(a.known, -0.12, np.nan), color=ORANGE, lw=3, solid_capstyle="butt")
        ax2.set_ylim(-0.2, 1.05)
        ax2.set_yticks([0, 1])
        _style(ax2)
        ax2.set_xlabel("time (s)", fontsize=8, color=INK2)
        ax2.text(0.0, 1.0, "Generalist live P(s)+P(ʃ) per 20 ms frame (blue);  frames the acoustic gate accepts (orange bar)",
                 transform=ax2.transAxes, fontsize=7.5, color=INK2, va="bottom")

    order = ["gen_offline", "gen_live", "rule", "rule_cal", "rule_cal_ema", "lr", "lr_bands", "lr_cal"]
    rec = summ["recognition"]
    ax3 = fig.add_subplot(gs[3, 0])
    for i, s in enumerate(order):
        vals = list(rec[s]["per_speaker_f1"].values())
        ax3.scatter(vals, [i] * len(vals), s=22, color=INK2, alpha=0.55, lw=0, zorder=2)
        ax3.scatter([rec[s]["macro_f1"]], [i], marker="D", s=46, color=BLUE, ec="white", lw=1, zorder=3)
        ax3.text(1.02, i, f"{rec[s]['macro_f1']:.3f}", va="center", fontsize=8, color=INK, clip_on=False)
        worst = min(rec[s]["per_speaker_f1"], key=rec[s]["per_speaker_f1"].get)
        ax3.text(min(vals) - 0.012, i, worst, va="center", ha="right", fontsize=7, color=INK2)
    ax3.set_yticks(range(len(order)), [NAMES[s] for s in order], fontsize=8.5, color=INK)
    ax3.invert_yaxis()
    ax3.set_xlim(0.15, 1.0)
    ax3.set_xlabel("macro F1, S vs SH on labeled segments (dots = 7 speakers, ◆ = pooled; worst speaker named)",
                   fontsize=8, color=INK2)
    _style(ax3)
    ax3.grid(axis="x", color=GRID)
    ax3.grid(axis="y", visible=False)

    fb = summ["feedback"]
    ax4 = fig.add_subplot(gs[3, 1], sharey=ax3)
    live = [s for s in order if s != "gen_offline"]
    ax4.text(4, 0, "offline: not a live result", va="center", fontsize=7.5, color=INK2)
    for s in live:
        i = order.index(s)
        od = fb[s]["onset_delay_ms"]
        if od["median"] is None:
            continue
        ax4.plot([od["median"], od["p90"]], [i, i], color=GRID, lw=3, solid_capstyle="round", zorder=1)
        ax4.scatter([od["median"]], [i], s=46, color=BLUE, ec="white", lw=1, zorder=3)
        ax4.scatter([od["p90"]], [i], s=20, color=INK2, zorder=2)
        ax4.text(od["p90"] + 6, i, f"{od['median']:.0f} / {od['p90']:.0f} ms;  never right {100 * od['never_correct_rate']:.0f}%",
                 va="center", fontsize=7.5, color=INK)
    ax4.tick_params(axis="y", labelleft=False)
    ax4.set_xlim(0, max(fb[s]["onset_delay_ms"]["p90"] or 0 for s in live) * 1.9)
    ax4.set_xlabel("live delay from labeled start to first correct answer, ms (● median, • 90th percentile)",
                   fontsize=8, color=INK2)
    _style(ax4)
    ax4.grid(axis="x", color=GRID)
    ax4.grid(axis="y", visible=False)

    n = rec["_counts"]
    fig.suptitle(f"S vs SH: pretrained phone model vs direct acoustic measurements  —  CMU ARCTIC, {n['speakers']} speakers, "
                 f"{n['clips']} clips, {n['s']} S + {n['sh']} SH segments.  *offline = sees future audio, not achievable live",
                 fontsize=10.5, color=INK, x=0.01, ha="left", y=0.995)
    out = results / "diagnostic.png"
    fig.savefig(out, bbox_inches="tight", facecolor="white")
    plt.close(fig)
    return out
