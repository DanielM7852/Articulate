"""Draw the six figures of the k / p / t study from files already in results/. No audio is read, nothing is trained.
Rerun: .venv/bin/python studies/kp_stops/scripts/10_figures.py      (a few seconds)

Outputs: figures/fig01_look_ahead.png, fig02_latency.png, fig03_coverage_by_speaker.png, fig04_operating_curve.png,
         fig05_voicing_made_vs_expected.png, fig06_SKETCH_stop_display.png

Colors follow the thing, not the figure: blue = first trained mlp, violet = stronger mlp, aqua = router,
orange = simple cue (centroid or periodicity rule). Light mode, static PNG; two runs give identical bytes.
"""
from __future__ import annotations

from pathlib import Path

import matplotlib

matplotlib.use("Agg")
import matplotlib.pyplot as plt  # noqa: E402
import numpy as np  # noqa: E402
import pandas as pd  # noqa: E402
from matplotlib.lines import Line2D  # noqa: E402
from matplotlib.patches import FancyBboxPatch, Patch, Rectangle  # noqa: E402

HERE = Path(__file__).resolve().parents[1]
RES, FIG = HERE / "results", HERE / "figures"

BLUE, ORANGE, AQUA, VIOLET = "#257de0", "#f47230", "#00b894", "#6a4ce2"
INK, INK2, GRID, AXIS = "#191919", "#666666", "#e7e7e7", "#c2c2c2"
DPI = 160

plt.rcParams.update({
    "font.family": "DejaVu Sans", "font.size": 10, "text.color": INK, "axes.labelcolor": INK2,
    "axes.edgecolor": AXIS, "xtick.color": INK2, "ytick.color": INK2, "axes.spines.top": False,
    "axes.spines.right": False, "axes.grid": True, "grid.color": GRID, "grid.linewidth": 0.8,
    "axes.axisbelow": True, "legend.frameon": False, "axes.titlesize": 11, "axes.titlecolor": INK,
    "figure.facecolor": "white", "savefig.facecolor": "white",
})


def read(name: str) -> pd.DataFrame:
    return pd.read_csv(RES / f"{name}.csv")


def canvas(w: float, h: float, title: str, sub: str, note: tuple[str, str]):
    """A figure with a title, one subtitle and the two-line 'how to read this' note, at fixed inch offsets."""
    fig = plt.figure(figsize=(w, h))
    x = 0.15 / w
    fig.text(x, 1 - 0.12 / h, title, fontsize=13, fontweight="bold", va="top")
    fig.text(x, 1 - 0.42 / h, sub, fontsize=9.5, color=INK2, va="top", linespacing=1.4)
    fig.text(x, 0.36 / h, "How to read this: " + note[0], fontsize=9, va="bottom")
    fig.text(x, 0.13 / h, note[1], fontsize=9, va="bottom")
    return fig


def save(fig, name: str):
    FIG.mkdir(exist_ok=True)
    fig.savefig(FIG / name, dpi=DPI, metadata={"Software": None})
    plt.close(fig)
    print("wrote", FIG / name)


def line(color, **kw):
    return Line2D([], [], color=color, **kw)


# ---------------------------------------------------------------- 1 ------------------------------------------------
def fig01():
    C = read("place_curve")
    C = C[C.split == "strict"]
    fig = canvas(11, 5.4, "Stop place gets clearer with more audio after the release",
                 "Balanced accuracy (mean of the per-letter hit rates). Strict split: test speaker and test sentences "
                 "unseen. 7 speakers.\nOnly stops with a detected release; release times are estimated by a detector.",
                 ("further right = the model waited longer before answering. Higher = better. Dashed = guessing.",
                  "Solid line = the median speaker; thin line with hollow dots = the worst speaker at that setting."))
    axes = fig.subplots(1, 3, sharey=True)
    fig.subplots_adjust(left=0.06, right=0.985, top=0.73, bottom=0.25, wspace=0.08)
    for ax, (task, chance) in zip(axes, (("k vs p", 0.5), ("k vs t", 0.5), ("k / p / t", 1 / 3))):
        for model, color in (("MLP mel", BLUE), ("centroid", ORANGE)):
            d = C[(C.task == task) & (C.model == model)].sort_values("look_ms")
            ax.plot(d.look_ms, d["median"], color=color, lw=2.2, marker="o", ms=5)
            ax.plot(d.look_ms, d.worst, color=color, lw=1, marker="o", ms=4.5, mfc="white")
        ax.axhline(chance, color=INK2, lw=1.2, ls=(0, (6, 4)))
        ax.set_title(f"{task}: {int(d.n.iloc[0]):,} stops, chance {chance:.2f}", loc="left", fontsize=10.5)
        ax.set_xticks([5, 10, 20, 30, 40, 60, 80])
        ax.tick_params(axis="x", labelsize=8.5)
        ax.set_xlim(2, 83)
    axes[0].set_ylim(0.2, 1.0)
    axes[0].set_ylabel("balanced accuracy (share, 0 to 1)")
    axes[1].set_xlabel("audio heard after the estimated release (ms)")
    fig.legend(handles=[line(BLUE, lw=2.2, marker="o", label="trained MLP on mel patch, median speaker"),
                        line(BLUE, lw=1, marker="o", mfc="white", label="MLP, worst speaker"),
                        line(ORANGE, lw=2.2, marker="o", label="centroid (one number), median speaker"),
                        line(ORANGE, lw=1, marker="o", mfc="white", label="centroid, worst speaker")],
               loc="upper left", bbox_to_anchor=(0.01, 0.85), ncol=4, fontsize=8.8)
    save(fig, "fig01_look_ahead.png")


# ---------------------------------------------------------------- 2 ------------------------------------------------
def fig02():
    L = read("stream_latency")
    L = L[(L.system == "mlp") & (L.label == "kpt") & (L.part == "total")].set_index("chunk_ms")
    P = read("prompted_latency")
    P = P[(P.release == "causal") & (P.model == "MLP mel") & (P.look_ms == 30) & (P.task == "k_p_t")]
    P = P.set_index("chunk_ms")
    R = read("stream_router_latency")
    R = R[R.label == "kpt"].set_index("definition")
    pub = R.loc["published timing, this study's matching (first decode: best case)"]
    com = R.loc["estimated commit (window end >= phone end + 300 ms) + median inference"]
    st = pd.read_parquet(RES / "stops.parquet")
    st = st[st.cmu.isin(list("kpt"))]
    length = 1000 * st.dur_s.median()
    release = 1000 * (st.release_s - st.start_s).median()

    rows = [(f"Live classifier, 10 ms chunks\nits correct marks, n={L.n[10]:,.0f}", L.median_ms[10], L.p90_ms[10], BLUE),
            (f"Live classifier, 50 ms chunks\nits correct marks, n={L.n[50]:,.0f}", L.median_ms[50], L.p90_ms[50], BLUE),
            (f"Prompted classifier, 30 ms after release,\n10 ms chunks, router-matched n={P.n[10]:,.0f}",
             P.classifier_median_ms[10], P.classifier_p90_ms[10], BLUE),
            (f"Prompted classifier, 30 ms after release,\n50 ms chunks, router-matched n={P.n[50]:,.0f}",
             P.classifier_median_ms[50], P.classifier_p90_ms[50], BLUE),
            (f"Router, provisional (best case)\nn={pub.n:,.0f}", pub.median_ms, pub.p90_ms, AQUA),
            (f"Router, confirmed (ESTIMATED)\nn={com.n:,.0f}", com.median_ms, com.p90_ms, AQUA)]
    fig = canvas(11, 6.0, "Time from the start of the stop to a mark on screen",
                 "k, p and t together. Zero = the labeled start of the stop (the closure). Excludes audio capture and "
                 "screen paint.\nAudio arrives in chunks of 10 or 50 ms; the router decodes every 100 ms.",
                 ("the dot is the typical (median) stop; the bar ends at the 90th percentile (9 in 10 were faster).",
                  "Further left = sooner. Rows cover different sets of stops (n), so compare the gaps only roughly."))
    ax = fig.add_axes((0.29, 0.21, 0.68, 0.58))
    for i, (name, med, p90, color) in enumerate(rows):
        ax.plot([med, p90], [i, i], color=color, lw=3, solid_capstyle="round")
        ax.plot(med, i, "o", ms=10, color=color, mec="white", mew=2)
        ax.plot([p90, p90], [i - 0.17, i + 0.17], color=color, lw=2)
        ax.text(p90 + 8, i, f"{med:.0f} to {p90:.0f} ms", va="center", fontsize=9)
    ax.set_yticks(range(len(rows)), [r[0] for r in rows], fontsize=9, color=INK)
    ax.set_ylim(len(rows) - 0.4, -1.3)
    ax.set_xlim(0, 640)
    ax.grid(axis="y", visible=False)
    for x, text, ha, dx in ((release, f"median release\n{release:.0f} ms", "right", -6),
                            (length, f"median stop ends\n{length:.0f} ms", "left", 6)):
        ax.axvline(x, color=INK2, lw=1.2, ls=(0, (6, 4)))
        ax.text(x + dx, -0.82, text, ha=ha, va="center", fontsize=8.5, color=INK2,
                bbox=dict(facecolor="white", edgecolor="none", pad=1))
    ax.set_xlabel("time after the labeled start of the stop (ms)")
    save(fig, "fig02_latency.png")


# ---------------------------------------------------------------- 3 ------------------------------------------------
SYSTEMS = (("first mlp", BLUE), ("stronger mlp", VIOLET), ("router", AQUA))


def speaker_tables():
    B, F = read("stronger_by_speaker"), read("stronger_ff_by_speaker")
    RB, RF = read("stream_by_speaker"), read("stream_ff_by_speaker")
    pick = lambda T, s: T[(T.system == s)]
    cov = {"first mlp": pick(B, "mlp_05"), "stronger mlp": pick(B, "chosen"), "router": pick(RB, "router")}
    ff = {"first mlp": pick(F, "mlp_05"), "stronger mlp": pick(F, "chosen"), "router": pick(RF, "router")}
    cov = {k: v[v.task == "k_p_t"].set_index("speaker") for k, v in cov.items()}
    return cov, {k: v.set_index("speaker") for k, v in ff.items()}


def fig03():
    cov, ff = speaker_tables()
    speakers = list(cov["router"].index)
    fig = canvas(11, 6.0, "The live classifier marks few stops, and how few depends on who is speaking",
                 "k, p and t. Strict split. Each classifier threshold was set on a different (tuning) speaker, aiming "
                 "at 3 false marks per minute or fewer.\nStronger mlp = the test added after the first results had "
                 "been seen. A mark counts as marked whether its letter is right or wrong.",
                 ("left, longer = more stops got any mark. Right, longer = more marks where there was no k, p or t.",
                  "Right of the dashed line = that speaker is over the false-mark budget set in advance."))
    a, b = fig.subplots(1, 2, sharey=True)
    fig.subplots_adjust(left=0.07, right=0.975, top=0.74, bottom=0.21, wspace=0.08)
    h = 0.26
    y = np.arange(len(speakers))
    for j, (name, color) in enumerate(SYSTEMS):
        yy = y + (j - 1) * h
        v = 100 * cov[name].coverage.loc[speakers]
        w = ff[name].per_min.loc[speakers]
        for ax, vals, fmt in ((a, v, "{:.0f}%"), (b, w, "{:.1f}")):
            ax.barh(yy, vals, h - 0.035, color=color)
            for yi, val in zip(yy, vals):
                ax.annotate(fmt.format(val), (val, yi), xytext=(3, 0), textcoords="offset points", va="center",
                            fontsize=7.8, color=INK2)
    a.set_yticks(y, speakers, color=INK)
    a.invert_yaxis()
    a.set_xlim(0, 108)
    a.set_xlabel("share of k / p / t stops marked (%)")
    a.set_ylabel("test speaker (ARCTIC code)")
    b.set_xlim(0, 15.5)
    b.set_xlabel("false marks per minute of audio outside k / p / t")
    b.axvline(3, color=INK2, lw=1.2, ls=(0, (6, 4)))
    b.text(3.2, -0.62, "budget 3.0", fontsize=8.5, color=INK2, va="center")
    for ax in (a, b):
        ax.grid(axis="y", visible=False)
    a.set_title("Stops marked", loc="left")
    b.set_title("False marks", loc="left")
    fig.legend(handles=[Patch(color=c, label=n) for n, c in SYSTEMS], loc="upper left",
               bbox_to_anchor=(0.01, 0.855), ncol=3, fontsize=9)
    save(fig, "fig03_coverage_by_speaker.png")


# ---------------------------------------------------------------- 4 ------------------------------------------------
def fig04():
    C = read("stronger_curve")
    S = read("stronger_summary")
    S = S[S.task == "k_p_t"].set_index("system")
    Q = read("stream_summary")
    Q = Q[Q.task == "k_p_t"].set_index("system")
    F = read("stronger_false_fires")
    F = F[F.by == "total"].set_index("system").per_min
    RF = read("stream_false_fires")
    RF = RF[RF.by == "total"].set_index("system").per_min
    points = [("first mlp", BLUE, F["mlp_05"], S.loc["mlp_05"]), ("stronger mlp", VIOLET, F["chosen"], S.loc["chosen"]),
              ("router", AQUA, RF["router"], Q.loc["router"])]
    fig = canvas(11, 5.8, "Allowing more false marks buys more coverage and costs accuracy",
                 "COMPUTED AFTER THE FACT ON TEST SPEAKERS. Curves use one threshold for everyone; not a way to choose "
                 "a threshold. k, p and t, all 7 speakers pooled.\nAccuracy = correct share of the stops that got a "
                 "mark. The router has no threshold to sweep, so it is a single point.",
                 ("moving right = a lower threshold = more false marks. Both panels share this axis (log scale).",
                  "Circles lie on the curves. Diamonds = results with the per-speaker thresholds set on tuning speakers."))
    a, b = fig.subplots(1, 2)
    fig.subplots_adjust(left=0.065, right=0.98, top=0.73, bottom=0.23, wspace=0.2)
    for model, color in (("mlp_05", BLUE), ("chosen", VIOLET)):
        d = C[(C.model == model) & (C.false_per_min >= 0.1)].sort_values("false_per_min")
        for ax, col in ((a, "coverage"), (b, "accuracy")):
            ax.plot(d.false_per_min, 100 * d[col], color=color, lw=2)
            ax.plot(d.false_per_min.iloc[::8], 100 * d[col].iloc[::8], "o", color=color, ms=4)
    for name, color, x, r in points:
        for ax, col in ((a, "coverage"), (b, "accuracy")):
            ax.plot(x, 100 * r[col], "D", color=color, ms=8.5, mec=INK, mew=1, zorder=5)
    for ax, col, title in ((a, "coverage", "Coverage"), (b, "accuracy", "Accuracy of the marks")):
        ax.set_xscale("log")
        ax.set_xlim(0.1, 40)
        ax.set_xticks([0.1, 0.3, 1, 3, 10, 30], ["0.1", "0.3", "1", "3", "10", "30"])
        ax.minorticks_off()
        ax.axvline(3, color=INK2, lw=1.2, ls=(0, (6, 4)))
        ax.set_xlabel("false marks per minute (log scale)")
        ax.set_title(title, loc="left")
        r = Q.loc["router"]
        ax.annotate(f"router {100 * r[col]:.1f}%\nat {RF['router']:.1f} per min", (RF["router"], 100 * r[col]),
                    xytext=(0, -12), textcoords="offset points", ha="center", va="top", fontsize=8.5)
    a.set_ylim(0, 108)
    b.set_ylim(70, 102)
    a.set_ylabel("share of k / p / t stops marked (%)")
    b.set_ylabel("correct share of marks (%), from 70")
    a.text(2.8, 104, "budget 3.0", fontsize=8.5, color=INK2, ha="right", va="center")
    fig.legend(handles=[line(c, lw=2, marker="D", mec=INK, label=n) if n != "router" else
                        line(c, lw=0, marker="D", mec=INK, label=n) for n, c in SYSTEMS],
               loc="upper left", bbox_to_anchor=(0.01, 0.85), ncol=3, fontsize=9)
    save(fig, "fig04_operating_curve.png")


# ---------------------------------------------------------------- 5 ------------------------------------------------
WHEN = "40 ms after start, still in closure"


def fig05():
    V = read("voicemodel_made_vs_expected")
    groups = [("b d g", "periodic closure"), ("b d g", "not periodic"), ("p t k", "periodic closure"),
              ("p t k", "not periodic")]
    systems = (("rule", "periodicity rule (at 40 ms)", ORANGE), ("mlp", "trained mlp (at 40 ms)", BLUE),
               ("router", "router (its one answer)", AQUA))
    tables = {who: V[(V.who == who) & (V.when == ("its one answer" if who == "router" else WHEN))]
              .set_index(["letter", "closure_measured"]) for who, _, _ in systems}
    fig = canvas(11, 6.0, "Does a 'voiced' answer describe the sound, or the letter the word calls for?",
                 "Share of stops answered 'voiced'. Letter = the dictionary's b d g or p t k. Measured closure = "
                 "whether this recording was periodic during the closure.\nThe measurement is not a ground truth, and "
                 "the rule shares its periodicity cue and threshold, so the rule agrees with it partly by design.",
                 ("an answer that follows the SOUND is high in groups 1 and 3, low in 2 and 4.",
                  "One that follows the LETTER is high in 1 and 2, low in 3 and 4. Thin line = lowest to highest speaker."))
    ax = fig.add_axes((0.07, 0.27, 0.91, 0.49))
    w = 0.26
    for j, (who, _, color) in enumerate(systems):
        for i, g in enumerate(groups):
            r = tables[who].loc[g]
            x = i + (j - 1) * w
            v, lo, hi = 100 * r.says_voiced, 100 * r.says_voiced_min_spk, 100 * r.says_voiced_max_spk
            ax.bar(x, v, w - 0.02, color=color)
            ax.plot([x, x], [lo, hi], color=INK, lw=1)
            ax.text(x, hi + 1.5, f"{v:.0f}%", ha="center", va="bottom", fontsize=8.8)
    labels = []
    for i, (letter, closure) in enumerate(groups):
        n, nr = tables["rule"].loc[(letter, closure)].n, tables["router"].loc[(letter, closure)].n
        said = "periodic" if closure == "periodic closure" else "not periodic"
        labels.append(f"{i + 1}. letter {letter}\nclosure {said}\nn={n:,.0f} (router {nr:,.0f})")
    ax.set_xticks(range(4), labels, color=INK, fontsize=9)
    for i in (1, 2):                                     # letter and sound disagree here
        ax.axvspan(i - 0.46, i + 0.46, color="#f2f2f2", zorder=0)
    ax.text(1.5, 115, "shaded: letter and measured sound disagree", ha="center", fontsize=8.8, color=INK2)
    ax.set_ylim(0, 121)
    ax.set_yticks(range(0, 101, 20))
    ax.set_ylabel("answered 'voiced' (%)")
    ax.grid(axis="x", visible=False)
    fig.legend(handles=[Patch(color=c, label=n) for _, n, c in systems], loc="upper left",
               bbox_to_anchor=(0.01, 0.855), ncol=3, fontsize=9)
    save(fig, "fig05_voicing_made_vs_expected.png")


# ---------------------------------------------------------------- 6 ------------------------------------------------
def fig06():
    router_ms = read("stream_router_latency")
    router_ms = router_ms[router_ms.label == "kpt"].set_index("definition").median_ms
    com = router_ms["estimated commit (window end >= phone end + 300 ms) + median inference"]
    pub = router_ms["published timing, this study's matching (first decode: best case)"]
    fig = canvas(11, 7.6, "SKETCH: what the verdicts allow on a stop display",
                 "A drawing, not data and not a product. The word is 'key'; times are schematic except the router's. "
                 "Nothing here has been tried with a learner.",
                 ("time runs left to right. Each row is one output; a mark sits where it would first appear.",
                  "Only the trace moves live. Letters arrive after the sound, and '?' replaces a guess."))
    ax = fig.add_axes((0.02, 0.085, 0.96, 0.82))
    ax.set_xlim(-330, 800)
    ax.set_ylim(0, 10)
    ax.axis("off")

    def box(x, y, w, h, text, edge=AXIS, fill="white", size=10, ls="-"):
        ax.add_patch(FancyBboxPatch((x, y), w, h, boxstyle="round,pad=0,rounding_size=0.12", mutation_aspect=0.012,
                                    ec=edge, fc=fill, lw=1.6, ls=ls))
        ax.text(x + w / 2, y + h / 2, text, ha="center", va="center", fontsize=size)

    def label(y, head, body):
        ax.text(-325, y + 0.18, head, fontsize=10, fontweight="bold", va="center")
        ax.text(-325, y - 0.02, body, fontsize=8.5, color=INK2, va="top", linespacing=1.35)

    for x0, x1, text, fill in ((0, 100, "closure", "#efefef"), (100, 180, "release", "#dedede"),
                               (180, 480, "vowel", "#efefef")):
        ax.add_patch(Rectangle((x0, 9.0), x1 - x0 - 3, 0.55, fc=fill, ec="none"))
        ax.text((x0 + x1) / 2, 9.27, text, ha="center", va="center", fontsize=9)
    label(9.27, "What the mouth does", "")
    for x in (0, 200, 400, 600, 800):
        ax.text(x, 9.72, f"{x} ms", ha="center", fontsize=8, color=INK2)
    ax.plot([0, 0], [2.95, 9.0], color=AXIS, lw=1)

    label(7.95, "1. Voice trace, live", "periodicity of the signal, no words on it\ncandidate only: untested as a display")
    t = np.linspace(0, 560, 561)
    v = 0.04 + 0.85 / (1 + np.exp(-(t - 195) / 7)) / (1 + np.exp((t - 480) / 12))
    ax.plot(t, 7.55 + v, color=BLUE, lw=2)
    ax.plot([0, 800], [7.55, 7.55], color=GRID, lw=1)
    ax.text(600, 7.95, "never captioned\n'your voice was on'", fontsize=8.5, color=INK2, va="center")

    label(6.35, "2. Release, information only", "'a burst was heard'; never a score\nnothing is drawn if none is heard")
    ax.plot(150, 6.35, marker="*", ms=20, color=INK2)
    ax.text(172, 6.35, "burst heard (tested only when told where the stop starts;\nfalse rate in free speech not "
                       "measured)", fontsize=8.5, color=INK2, va="center")

    label(4.95, "3. Place, router, afterwards", f"confirmed about {com:.0f} ms after the start\n(estimate; best-case "
                                                f"provisional {pub:.0f} ms)")
    ax.annotate("", (com, 4.95), (0, 4.95), arrowprops=dict(arrowstyle="->", color=AQUA, lw=1.6))
    box(com + 8, 4.5, 70, 0.9, "k", edge=AQUA, size=18)

    label(3.55, "4. Voiced / voiceless, router", "a late label about which stop was heard\nit leans on the expected "
                                                "word's letter")
    ax.annotate("", (com, 3.55), (0, 3.55), arrowprops=dict(arrowstyle="->", color=AQUA, lw=1.6))
    box(com + 8, 3.15, 190, 0.8, "voiceless stop", edge=AQUA)

    ax.plot([-325, 800], [2.7, 2.7], color=AXIS, lw=1)
    label(1.95, "When unsure", "no letter is better than a wrong one\n(no rule for the router was tested)")
    box(0, 1.5, 70, 0.9, "?", edge=INK2, size=18, ls=(0, (4, 3)))
    ax.text(85, 1.95, "unknown: no letter, no voiced / voiceless claim, no penalty", fontsize=9.5, va="center")

    label(0.4, "Left out", "")
    ax.text(0, 0.58, "closure-gap marker (verdict: neither)   |   live place letter   |   any score for a release, "
                     "or for a missing one", fontsize=9, va="center")
    save(fig, "fig06_SKETCH_stop_display.png")


if __name__ == "__main__":
    for f in (fig01, fig02, fig03, fig04, fig05, fig06):
        f()
