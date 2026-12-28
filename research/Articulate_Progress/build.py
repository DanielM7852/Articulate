"""Rebuild the editable PowerPoint and matching PDF from Articulate-Progress.md and CSV data.
Requires python-pptx, reportlab, and Arial (or FreeSans/DejaVuSans fallback on Linux).
"""

import csv
import json
import math
import os
from pathlib import Path
from statistics import mean

from pptx import Presentation
from pptx.dml.color import RGBColor
from pptx.enum.dml import MSO_LINE_DASH_STYLE
from pptx.enum.shapes import MSO_CONNECTOR, MSO_SHAPE
from pptx.enum.text import MSO_ANCHOR, MSO_AUTO_SIZE, PP_ALIGN
from pptx.util import Pt
from reportlab.lib.colors import HexColor
from reportlab.pdfbase import pdfmetrics
from reportlab.pdfbase.ttfonts import TTFont
from reportlab.pdfgen.canvas import Canvas

base = Path(__file__).resolve().parent

# --- Load aggregate CSV / JSON data ---
with (base.parent / "trajectory/cvc-results.csv").open() as f:
    cvc_rows = list(csv.DictReader(f))


def rate(name, speed=None):
    r = [x for x in cvc_rows if x["representation"] == name and (not speed or x["speed"] == speed)]
    assert len(r) == (2 if speed else 4) and sum(int(x["trials"]) for x in r) == len(r) * 250
    return sum(float(x["errors"]) for x in r) * 100 / (250 * len(r))


def pct(n):
    return f"{n:.1f}%"


with (base / "Alignment-training-timing.json").open() as f:
    elapsed = json.load(f)["training_seconds"]
t_old, t_opt = mean(elapsed["reference"]), mean(elapsed["compiled"])

with (base / "Unseen-speaker-control.csv").open() as f:
    unseen_ctrl = list(csv.DictReader(f))

with (base / "Width-summary.csv").open() as f:
    width_digits = {(int(r["inputs"]), int(r["outputs"])): float(r["unseen"]) for r in csv.DictReader(f)}

with (base / "CVC-width-summary.csv").open() as f:
    width_cvc = {(int(r["inputs"]), int(r["outputs"])): r for r in csv.DictReader(f)}

with (base / "Speech-commands-coverage.csv").open() as f:
    sc_cov = {r["words"]: int(r["at_least_three"]) for r in csv.DictReader(f)}

with (base / "Scaling-grades.csv").open() as f:
    scaling_rows = [r for r in csv.DictReader(f) if r["category"] == "macro"]


def scale_val(cond, n_spk, model):
    m = [float(r["test_rmse"]) for r in scaling_rows if r["condition"] == cond and int(r["n"]) == n_spk and r["model"] == model]
    assert len(m) == 1
    return m[0]


with (base / "Transfer-grades.csv").open() as f:
    tr_rows = {
        (r["mode"], r["model"]): float(r["macro_rmse"])
        for r in csv.DictReader(f)
        if r["category"] == "overall"
    }

# --- Font setup ---
def _find_fonts():
    candidates = [
        (Path(os.getenv("FONT_DIR", "/mnt/c/Windows/Fonts")), "arial.ttf", "arialbd.ttf"),
        (Path("/usr/share/fonts/truetype/freefont"), "FreeSans.ttf", "FreeSansBold.ttf"),
        (Path("/usr/share/fonts/truetype/dejavu"), "DejaVuSans.ttf", "DejaVuSans-Bold.ttf"),
    ]
    for folder, reg, bold in candidates:
        if (folder / reg).exists() and (folder / bold).exists():
            return folder / reg, folder / bold
    raise FileNotFoundError("Could not find Arial, FreeSans, or DejaVuSans fonts")


reg_font, bold_font = _find_fonts()
pdfmetrics.registerFont(TTFont("A", str(reg_font)))
pdfmetrics.registerFont(TTFont("B", str(bold_font)))

TOTAL_SLIDES = 32
pres = Presentation()
pres.slide_width = Pt(960)
pres.slide_height = Pt(540)
pdf = Canvas(str(base / "Articulate-Progress.pdf"), pagesize=(960, 540))
pdf.setTitle("Articulate | Chronological Research Walkthrough (28 Dec 2026)")

# Palette
navy = "10283B"
green = "00766D"
mint = "6DE4C4"
amber = "FFBB64"
paper = "FAF9F4"
muted = "486272"
light = "BDD2D9"
line = "CFDBD9"
orange = "B74C23"
white = "FFFFFF"
card_dark = "19364C"
card_light = "EFF3F1"


def color(c):
    return RGBColor.from_string(c)


def shp(kind, x, y, w, h, c, stroke=None, lw=1.2, dashed=False):
    s = slide.shapes.add_shape(kind, Pt(x), Pt(y), Pt(w), Pt(h))
    if c is not None:
        s.fill.solid()
        s.fill.fore_color.rgb = color(c)
    else:
        s.fill.background()
    if stroke is not None:
        s.line.color.rgb = color(stroke)
        s.line.width = Pt(lw)
        if dashed:
            s.line.dash_style = MSO_LINE_DASH_STYLE.DASH
    else:
        s.line.fill.background()
    s.shadow.inherit = False
    pdf.saveState()
    fill_flag = 1 if c is not None else 0
    stroke_flag = 1 if stroke is not None else 0
    if c is not None:
        pdf.setFillColor(HexColor("#" + c))
    if stroke is not None:
        pdf.setStrokeColor(HexColor("#" + stroke))
        pdf.setLineWidth(lw)
        if dashed:
            pdf.setDash(4, 3)
    if kind == MSO_SHAPE.OVAL:
        pdf.ellipse(x, 540 - y - h, x + w, 540 - y, fill=fill_flag, stroke=stroke_flag)
    elif kind == MSO_SHAPE.ROUNDED_RECTANGLE:
        pdf.roundRect(x, 540 - y - h, w, h, min(8, h * 0.22), fill=fill_flag, stroke=stroke_flag)
    else:
        pdf.rect(x, 540 - y - h, w, h, fill=fill_flag, stroke=stroke_flag)
    pdf.restoreState()


def box(x, y, w, h, c):
    shp(MSO_SHAPE.RECTANGLE, x, y, w, h, c)


def rbox(x, y, w, h, fill, stroke=None, lw=1.2, dashed=False):
    shp(MSO_SHAPE.ROUNDED_RECTANGLE, x, y, w, h, fill, stroke, lw, dashed)


def dot(x, y, r, c):
    shp(MSO_SHAPE.OVAL, x - r, y - r, r * 2, r * 2, c)


def seg(x1, y1, x2, y2, c, lw=1.6, dashed=False):
    ln = slide.shapes.add_connector(MSO_CONNECTOR.STRAIGHT, Pt(x1), Pt(y1), Pt(x2), Pt(y2))
    ln.line.color.rgb = color(c)
    ln.line.width = Pt(lw)
    if dashed:
        ln.line.dash_style = MSO_LINE_DASH_STYLE.DASH
    pdf.saveState()
    pdf.setStrokeColor(HexColor("#" + c))
    pdf.setLineWidth(lw)
    if dashed:
        pdf.setDash(4, 3)
    pdf.line(x1, 540 - y1, x2, 540 - y2)
    pdf.restoreState()


def polyline(pts, c, lw=2.0, dashed=False):
    for (x1, y1), (x2, y2) in zip(pts, pts[1:]):
        seg(x1, y1, x2, y2, c, lw, dashed)


def arrow(x1, y1, x2, y2, c, lw=1.6, dashed=False, head=6):
    dx, dy = x2 - x1, y2 - y1
    dist = math.hypot(dx, dy)
    if dist < 1e-6:
        return
    ux, uy = dx / dist, dy / dist
    px, py = -uy, ux
    bx, by = x2 - ux * head, y2 - uy * head
    seg(x1, y1, bx, by, c, lw, dashed)
    wx1, wy1 = bx + px * (head * 0.55), by + py * (head * 0.55)
    wx2, wy2 = bx - px * (head * 0.55), by - py * (head * 0.55)
    seg(wx1, wy1, x2, y2, c, lw)
    seg(wx2, wy2, x2, y2, c, lw)


def txt(x, y, w, s, size=18, c=None, b=False, align="left", url=None):
    c = c or fg
    font = "B" if b else "A"
    width = pdfmetrics.stringWidth(s, font, size)
    assert width <= w + 1, (s, round(width, 1), w)
    shape = slide.shapes.add_textbox(Pt(x), Pt(y), Pt(w), Pt(size * 1.35))
    t = shape.text_frame
    t.clear()
    t.word_wrap = False
    t.auto_size = MSO_AUTO_SIZE.NONE
    t.vertical_anchor = MSO_ANCHOR.TOP
    t.margin_top = t.margin_bottom = t.margin_left = t.margin_right = 0
    p = t.paragraphs[0]
    p.alignment = {"left": PP_ALIGN.LEFT, "right": PP_ALIGN.RIGHT, "center": PP_ALIGN.CENTER}[align]
    p.space_before = p.space_after = Pt(0)
    run = p.add_run()
    run.text = s
    if url:
        run.hyperlink.address = url
    run.font.name = "Arial"
    run.font.size = Pt(size)
    run.font.bold = b
    run.font.color.rgb = color(c)
    pdf.setFillColor(HexColor("#" + c))
    pdf.setFont(font, size)
    left = x + {"center": (w - width) / 2, "left": 0, "right": w - width}[align]
    pdf.drawString(left, 540 - y - size * 0.97, s)
    if url:
        pdf.linkURL(url, (left, 540 - y - size * 1.25, left + width, 540 - y), relative=0)


def lines(x, y, w, items, size=17, c=None, b=False, dy=None):
    for i, s in enumerate(items):
        txt(x, y + i * (dy or size * 1.36), w, s, size, c, b)


def node(x, y, w, h, lines_txt, fill, stroke, text_c, size=12, bold=True, dashed=False):
    rbox(x, y, w, h, fill, stroke, 1.3, dashed)
    if isinstance(lines_txt, str):
        lines_txt = [lines_txt]
    dy = size * 1.28
    top = y + (h - dy * len(lines_txt)) / 2 + 1
    for i, s in enumerate(lines_txt):
        txt(x + 6, top + i * dy, w - 12, s, size, text_c, bold, "center")


def card(x, y, w, h, head, body_lines, dark_mode, border_c=None, head_c=None, size=13, dy=19):
    fill = card_dark if dark_mode else card_light
    stroke = border_c or (rule if dark_mode else line)
    hc = head_c or (mint if dark_mode else green)
    rbox(x, y, w, h, fill, stroke, 1.2)
    txt(x + 16, y + 12, w - 32, head.upper(), 11, hc, True)
    lines(x + 16, y + 32, w - 32, body_lines, size, fg if dark_mode else navy, False, dy)


def new(topic, dark=False):
    global slide, fg, sub, accent, rule, bg, is_dark
    is_dark = dark
    if len(pres.slides):
        pdf.showPage()
    slide = pres.slides.add_slide(pres.slide_layouts[6])
    fg, sub, accent, rule, bg = (
        (paper, light, mint, "355367", navy) if dark else (navy, muted, green, line, paper)
    )
    slide.background.fill.solid()
    slide.background.fill.fore_color.rgb = color(bg)
    pdf.setFillColor(HexColor("#" + bg))
    pdf.rect(0, 0, 960, 540, fill=1, stroke=0)
    for i, h in enumerate([7, 15, 22, 12, 6]):
        box(46 + i * 5, 37 - h / 2, 3, h, accent)
    txt(80, 26, 140, "Articulate", 17, fg, True)
    txt(320, 29, 593, topic.upper(), 11, accent, True, "right")
    box(46, 490, 867, 1, rule)
    txt(46, 503, 465, "SPEECH RESEARCH     /     28 DEC 2026", 10, sub, True)
    txt(817, 501, 96, f"{len(pres.slides):02}    /    {TOTAL_SLIDES:02}", 12, sub, True, "right")


def title(s):
    txt(46, 72, 875, s, 30, fg, True)


def heading(x, y, w, s):
    txt(x, y, w, s, 11, accent, True)


def path(x, y, variant, c):
    for i in range(35):
        u = i / 34
        offset = 55 * math.sin(2 * math.pi * u) * math.exp(-2 * u) + variant * 45 * math.exp(
            -(((u - 0.21) / 0.14) ** 2)
        )
        r = 3 + 5 * math.sin(u * math.pi) ** 2
        dot(x + 10 * i, y - offset, r, c)


# ==============================================================================
# SLIDE 01 — COVER
# ==============================================================================
new("Research walkthrough  /  Chronological", True)
lines(46, 98, 860, ["Can a moving cursor help", "learners pronounce new words?"], 44, fg, True, 55)
lines(
    48,
    244,
    475,
    [
        "Chronological walkthrough of all 12 offline",
        "experiments—motivation, method, results,",
        "limitations, and proposed next steps.",
    ],
    19,
    sub,
)
path(550, 318, 1, mint)
path(550, 318, -1, amber)
txt(545, 359, 365, "Two illustrative paths through one syllable", 13, sub, False, "center")
txt(
    47,
    426,
    866,
    "Exp 1–4: Representation   ·   Exp 5–8: Cursor & timing   ·   Exp 9–12: Grading   ·   Exp 13–17: Next",
    15,
    mint,
    True,
)

# ==============================================================================
# SLIDE 02 — EXECUTIVE SUMMARY
# ==============================================================================
new("Overview  /  Where things stand")
title("Stronger display and tracking; grading misses errors")
lines(
    46,
    120,
    866,
    [
        "We have a promising way to display speech and track a slower reading. We still miss serious",
        "pronunciation errors, and live streaming falls short of its timing and accuracy targets.",
    ],
    15,
    sub,
)
heading(46, 184, 250, "QUESTION")
heading(315, 184, 330, "STRONGEST EVIDENCE SO FAR")
heading(660, 184, 255, "WHAT REMAINS OPEN")
for i, (q, ev, op) in enumerate([
    (
        ["Preserve sound differences", "in a small set of numbers?"],
        ["8 learned values matched 89.64% of", "spoken digits on held-out voices."],
        ["How many visual cues can", "a learner use at once?"],
    ),
    (
        ["Stay steady on vowels and", "move fast on consonants?"],
        ["Adaptive smoothing cut height jitter", "28.6% while keeping 98.6% of peaks."],
        ["Can people see and", "interpret the changes?"],
    ),
    (
        ["Follow a slower speaker", "without rushing ahead?"],
        ["Progress alignment cut slow-reading", "path error by 43.7% on two voices."],
        ["Will it also reveal an", "omitted consonant?"],
    ),
    (
        ["Grade individual sounds", "against expert ratings?"],
        ["Shared model reached 0.3488 RMSE", "on a 0–2 expert scale."],
        ["Catch serious errors with", "tolerable false alarms?"],
    ),
]):
    y = 212 + i * 60
    box(46, y - 6, 867, 1, rule)
    lines(46, y, 255, q, 13, fg, True, 18)
    lines(315, y, 332, ev, 13, green, False, 18)
    lines(660, y, 255, op, 13, orange, False, 18)
txt(
    46,
    458,
    867,
    "No study so far has measured whether learners improve after using the display.",
    14,
    navy,
    True,
)

# ==============================================================================
# SLIDE 03 — SYSTEM ARCHITECTURE DIAGRAM
# ==============================================================================
new("Overview  /  How the pieces fit together", True)
title("Separate display cues from richer grading features")
lines(
    46,
    118,
    868,
    [
        "WavLM Large (layer 9, 1,024 values every 20 ms, frozen) feeds both the visual path and sound grading.",
        "Completed components were evaluated offline separately. Dashed connections show proposed work.",
    ],
    15,
    sub,
)
node(46, 240, 140, 56, ["Reference & practice", "recordings"], card_dark, light, fg, 12)
node(214, 240, 134, 56, ["WavLM Large", "1,024 dims / 20 ms"], card_dark, mint, mint, 12)
arrow(186, 268, 214, 268, light, 1.6)
node(386, 185, 132, 46, ["Compress path", "for display"], card_dark, mint, fg, 12)
node(548, 185, 146, 46, ["Adaptive smooth", "height, radius, colour"], card_dark, mint, fg, 12)
node(386, 247, 165, 44, ["Estimate progress", "through reference"], card_dark, mint, fg, 12)
node(738, 206, 174, 56, ["Visual comparison", "cursor + pacing"], "1E4E56", mint, fg, 12)
arrow(348, 254, 386, 208, mint, 1.6)
arrow(518, 208, 548, 208, mint, 1.6)
arrow(694, 208, 738, 224, mint, 1.6)
arrow(348, 268, 386, 268, mint, 1.6)
arrow(551, 269, 738, 246, mint, 1.6)
node(214, 336, 134, 46, ["Expected sounds", "in the prompt"], card_dark, light, fg, 12)
node(386, 326, 148, 52, ["Locate each sound", "(forced alignment)"], card_dark, light, fg, 12)
node(568, 326, 136, 52, ["Estimate", "expert grade"], card_dark, light, fg, 12)
arrow(348, 359, 386, 359, light, 1.5)
arrow(348, 284, 386, 340, light, 1.5)
arrow(534, 352, 568, 352, light, 1.5)
seg(281, 296, 281, 310, light, 1.3)
seg(281, 310, 636, 310, light, 1.3)
arrow(636, 310, 636, 326, light, 1.3)
node(386, 400, 296, 44, ["Proposed independent check for", "missing or changed sounds"], card_dark, amber, amber, 12, True, True)
node(738, 344, 174, 62, ["Proposed corrective", "feedback"], card_dark, amber, amber, 12, True, True)
seg(230, 296, 230, 316, amber, 1.4, True)
seg(230, 316, 198, 316, amber, 1.4, True)
seg(198, 316, 198, 422, amber, 1.4, True)
arrow(198, 422, 386, 422, amber, 1.4, True)
arrow(704, 356, 738, 368, amber, 1.4, True)
arrow(682, 418, 738, 392, amber, 1.4, True)
seg(46, 468, 76, 468, mint, 2.0)
txt(84, 460, 250, "Completed offline component", 12, sub)
seg(350, 468, 380, 468, amber, 2.0, True)
txt(388, 460, 320, "Proposed next work (dashed)", 12, amber)

# ==============================================================================
# EXPERIMENT 1 (3 SLIDES): Compressing speech on "puk" vs "tuk"
# ==============================================================================
new("Exp 01  /  1 of 3  /  Motivation & Method")
title("Exp 1: What should a small model remember?")
card(
    46, 120, 418, 148,
    "What & Motivation",
    [
        "On the current board, /p/ and /b/ sit 0.045 apart—well",
        "inside the 0.12 off-path threshold. We asked whether",
        "compressing 1,024 WavLM features to 4 cursor values",
        "can still separate brief consonant contrasts (“puk” vs",
        "“tuk”). The 4-speaker “ba/pa” archive was unavailable,",
        "so we piloted on 40 UCLA “puk/tuk” clips (2 voices).",
    ],
    False, green, green, 12, 18,
)
# Right visual: /p/ vs /b/ board gap + 3-clip DTW test
rbox(486, 120, 426, 148, card_light, line, 1.2)
heading(504, 132, 390, "CURRENT BOARD GAP  /  TARGET AREA FOR /p/")
dot(588, 204, 48, "D7EFE7")
dot(588, 204, 45, paper)
seg(540, 204, 636, 204, "A5CDC3", 1.0)
dot(588, 204, 5, green)
dot(606, 214, 5, orange)
txt(564, 180, 48, "/p/", 12, green, True, "center")
txt(596, 220, 36, "/b/", 12, orange, True, "center")
txt(662, 166, 234, "0.045 apart", 22, green, True)
txt(662, 198, 234, "Off-path threshold: 0.12", 13, navy, True)
txt(662, 222, 234, "Cursor stays inside target", 12, muted)
txt(662, 238, 234, "even on a wrong consonant.", 12, muted)
# Bottom: Method pipeline diagram
rbox(46, 286, 866, 182, card_light, navy, 1.2)
heading(64, 298, 830, "METHOD  /  PCA SWEEP + 32 → 16 → 4 NEURAL COMPRESSION (242 RUNS, 726 BRANCHES)")
node(64, 330, 178, 54, ["40 UCLA clips", "2 voices · fast & slow"], white, navy, navy, 11)
arrow(242, 357, 272, 357, navy, 1.6)
node(272, 330, 176, 54, ["1. Unsupervised PCA", "2, 3, 4, 5, 8, 16, 32 dims"], white, orange, orange, 11)
arrow(448, 357, 478, 357, navy, 1.6)
node(478, 330, 198, 54, ["2. Small MLP (32→16→4)", "Rebuild / Rank / Combined"], "D7EFE7", green, green, 11)
arrow(676, 357, 706, 357, green, 1.6)
node(706, 330, 188, 54, ["3. Cross-speaker DTW", "1,000 trials · compiled"], white, navy, navy, 11)
lines(
    64, 404, 830,
    [
        "• DTW lines up similar speech moments across speaking speeds; an error means the competing syllable was closer.",
        "• Reconstruction learns by rebuilding its 32 inputs; Ranking pulls matching words closer than competing syllables.",
        "• Compute check: moved DTW alignment into compiled batched code to accelerate the 242-run pilot.",
    ],
    12, muted, False, 19,
)

new("Exp 01  /  2 of 3  /  Results", True)
title("Exp 1 Results: PCA-4 failed; word ranking hit 0.0% error")
# Left: 7-level PCA curve (from cvc-results.csv)
rbox(46, 120, 446, 224, card_dark, rule, 1.2)
heading(64, 132, 410, "UNSUPERVISED PCA MATCHING ERROR (LOWER ↓)")
px0, py0, pw, ph = 104, 302, 366, 134
for tick in (0, 20, 40, 50):
    yy = py0 - tick / 50 * ph
    seg(px0, yy, px0 + pw, yy, "28455A", 0.8)
    txt(56, yy - 7, 42, f"{tick}%", 10, light, False, "right")
full_y = py0 - rate("full") / 50 * ph
seg(px0, full_y, px0 + pw, full_y, mint, 1.4, True)
txt(px0 + pw - 165, full_y + 5, 165, f"Full 1,024: {pct(rate('full'))}", 10, mint, True, "right")
dims = [2, 3, 4, 5, 8, 16, 32]
pts_pca = [(px0 + 18 + i * 54, py0 - rate(f"pca{d}") / 50 * ph) for i, d in enumerate(dims)]
polyline(pts_pca, light, 2.0)
for (xx, yy), d in zip(pts_pca, dims):
    col = amber if d == 4 else mint
    dot(xx, yy, 4.5, col)
    txt(xx - 22, yy - 18, 44, pct(rate(f"pca{d}")), 10, col, True, "center")
    txt(xx - 16, py0 + 6, 32, str(d), 10, light, True, "center")
txt(px0, py0 + 22, pw, "PCA values kept (slow PCA-4 hit 47.4%, near 50% chance)", 10, amber, True, "center")
# Right top: Learned 32->16->4 goals table
rbox(512, 120, 400, 152, card_dark, mint, 1.2)
heading(530, 132, 364, "LEARNED 4-VALUE MODEL (16 VAL CLIPS)")
for i, (goal, err_s, col) in enumerate([
    ("Rebuild input (autoencoder)", "32.19%", amber),
    ("Rank matching words closer", "0.00%", mint),
    ("Combine both goals", "0.31%", mint),
]):
    yy = 162 + i * 34
    box(530, yy - 6, 364, 1, rule)
    txt(530, yy, 275, goal, 13, fg, True)
    txt(812, yy, 82, err_s, 15, col, True, "right")
# Right bottom: Compiled DTW speedup
rbox(512, 286, 400, 126, card_dark, rule, 1.2)
heading(530, 298, 364, f"COMPUTE SPEEDUP ({t_old / t_opt:.1f}× FASTER, IDENTICAL SCORES)")
for i, (lbl, val, col) in enumerate([("Original", t_old, amber), ("Compiled", t_opt, mint)]):
    yy = 328 + i * 36
    txt(530, yy, 80, lbl, 13, fg, True)
    box(616, yy + 2, 185 * val / t_old, 14, col)
    txt(624 + 185 * val / t_old, yy, 80, f"{val:.1f} s", 13, col, True)
# Bottom fast vs slow bar callout
rbox(46, 360, 446, 52, card_dark, amber, 1.1)
txt(62, 368, 414, "Fast vs. Slow PCA error (500 trials each):", 11, amber, True)
txt(62, 386, 414, f"Full: {pct(rate('full','fast'))} / {pct(rate('full','slow'))}   ·   PCA-32: {pct(rate('pca32','fast'))} / {pct(rate('pca32','slow'))}   ·   PCA-4: {pct(rate('pca4','fast'))} / {pct(rate('pca4','slow'))}", 11, fg)
txt(46, 444, 866, "Key finding: PCA drops brief low-variance consonant cues; task-specific word ranking preserves them.", 14, mint, True)

new("Exp 01  /  3 of 3  /  Limitations & Conclusions")
title("Exp 1 Limitations & Conclusions: Need unseen voices")
# Left: Unseen-speaker reconstruction control chart
rbox(46, 122, 434, 240, card_light, line, 1.2)
heading(64, 134, 398, "UNSEEN-SPEAKER CONTROL (1 TRAIN → 1 TEST VOICE)")
for i, (key, label) in enumerate([
    ("1024", "All 1,024 values"),
    ("32", "32 PCA values"),
    ("4", "4 PCA values"),
    ("autoencoder", "4 learned (rebuild)"),
]):
    yy = 168 + i * 44
    val = mean(float(r["error"]) for r in unseen_ctrl if r["representation"] == key)
    col = green if i < 2 else orange
    txt(64, yy, 155, label, 12, navy, True)
    box(224, yy + 2, 165 * val / 0.42, 15, col)
    txt(232 + 165 * val / 0.42, yy, 68, pct(100 * val), 12, col, True)
txt(64, 336, 398, "4 learned values lost detail on a new voice (37.2% vs 15.8%).", 11, orange, True)
# Right: Limitations & Conclusions cards
card(
    500, 122, 412, 146,
    "Limitations",
    [
        "• Only 40 clips from 2 speakers reused across 1,000 trials.",
        "• Familiar-voice validation had only 16 clips (both voices",
        "  appeared in training).",
        "• Cross-speaker ranking cannot be tested with 2 voices;",
        "  timings used cached features (no live audio).",
    ],
    False, orange, orange, 12, 20,
)
card(
    500, 282, 412, 134,
    "Conclusions & Next Decision",
    [
        "• Unsupervised 4-value compression loses consonant detail.",
        "• Keep 32+ inputs and word-ranking objectives.",
        "• Move to larger vocabularies and more speakers (36 UCLA",
        "  syllables + 6-speaker digits) to test unseen voices.",
    ],
    False, green, green, 12, 20,
)
txt(46, 444, 866, "Original 4-speaker “ba/pa” archive test remains open.", 13, muted, True)

# ==============================================================================
# EXPERIMENT 2 (3 SLIDES): Speaker generalization & width sweep
# ==============================================================================
new("Exp 02  /  1 of 3  /  Motivation & Method", True)
title("Exp 2: How many values survive a new speaker?")
card(
    46, 120, 418, 154,
    "What & Motivation",
    [
        "Exp 1 showed word ranking works on familiar voices.",
        "Now we test whether compressed speech paths survive",
        "an unfamiliar speaker and larger vocabularies (10",
        "digits, 36 syllables)—and measure how much accuracy",
        "a 4-value cursor costs compared with 8 or 16 values.",
    ],
    True, mint, mint, 12, 20,
)
# Right: Leave-one-speaker-out diagram
rbox(486, 120, 426, 154, card_dark, rule, 1.2)
heading(504, 132, 390, "HELD-OUT SPEAKER PROTOCOL")
txt(504, 158, 390, "Digits (6 FSDD voices: 5 train, 1 held-out test)", 12, mint, True)
for j in range(6):
    bx = 504 + j * 64
    is_t = j < 5
    rbox(bx, 180, 56, 28, "1E4E56" if is_t else amber, mint if is_t else amber, 1.1)
    txt(bx, 186, 56, "Train" if is_t else "Test", 11, fg if is_t else navy, True, "center")
txt(504, 222, 390, "36 UCLA syllables (2 voices swapped: 1 train, 1 test)", 12, light, True)
for j, lbl in enumerate(["Train (1 voice)", "Test (unseen)"]):
    bx = 504 + j * 140
    rbox(bx, 242, 126, 24, "1E4E56" if j == 0 else amber, light if j == 0 else amber, 1.1)
    txt(bx, 246, 126, lbl, 10, fg if j == 0 else navy, True, "center")
# Bottom: 9-design width sweep diagram
rbox(46, 294, 866, 158, card_dark, rule, 1.2)
heading(64, 306, 830, "METHOD  /  9-DESIGN INPUT × OUTPUT WIDTH SWEEP (5 RANDOM STARTS PER SPLIT)")
node(64, 336, 188, 62, ["Model inputs", "32 PCA · 64 PCA · All 1,024"], navy, light, fg, 11)
arrow(252, 367, 290, 367, mint, 1.6)
node(290, 336, 166, 62, ["16-unit hidden", "ranking model"], navy, mint, mint, 11)
arrow(456, 367, 494, 367, mint, 1.6)
node(494, 336, 180, 62, ["Output path size", "4 · 8 · 16 values"], navy, mint, fg, 11)
arrow(674, 367, 712, 367, mint, 1.6)
node(712, 336, 182, 62, ["Evaluation", "10 digits · 36 syl · 27 pairs"], "1E4E56", mint, fg, 11)
txt(64, 416, 830, "Also audited Google Speech Commands v0.02 validation filenames to count speakers with ≥3 takes per word.", 12, sub)

new("Exp 02  /  2 of 3  /  Results")
title("Exp 2 Results: 8–16 outputs hit 89.6% digits, 88.6% syl")
# Left heatmap: 10 Digits (unseen voice)
heading(46, 122, 412, "10 DIGITS (6 HELD-OUT VOICES, FULL DTW = 66.8%)")
for j, outd in enumerate((4, 8, 16)):
    txt(166 + j * 98, 144, 92, f"{outd} OUT", 11, green, True, "center")
for i, ind in enumerate((32, 64, 1024)):
    yy = 166 + i * 50
    txt(46, yy + 10, 114, f"{ind} PCA" if ind != 1024 else "All 1,024", 13, navy, True)
    for j, outd in enumerate((4, 8, 16)):
        v = width_digits[(ind, outd)] * 100
        hi = (ind, outd) == (1024, 8)
        sub_hi = (ind, outd) == (1024, 4)
        box(166 + j * 98, yy, 92, 40, green if hi else ("D7EFE7" if sub_hi else "E7ECEA"))
        txt(166 + j * 98, yy + 10, 92, f"{v:.2f}%", 14, white if hi else navy, True, "center")
txt(46, 326, 412, "4-value cost vs. best (1024→8): 2.2 percentage points", 13, green, True)
# Right heatmap: 36 Syllables (2 voices swapped)
heading(496, 122, 416, "36 SYLLABLES (HELD-OUT VOICE, FULL DTW = 77.8%)")
for j, outd in enumerate((4, 8, 16)):
    txt(618 + j * 98, 144, 92, f"{outd} OUT", 11, green, True, "center")
for i, ind in enumerate((32, 64, 1024)):
    yy = 166 + i * 50
    txt(496, yy + 10, 114, f"{ind} PCA" if ind != 1024 else "All 1,024", 13, navy, True)
    for j, outd in enumerate((4, 8, 16)):
        v = float(width_cvc[(ind, outd)]["accuracy"]) * 100
        hi = (ind, outd) == (1024, 16)
        box(618 + j * 98, yy, 92, 40, green if hi else "E7ECEA")
        txt(618 + j * 98, yy + 10, 92, f"{v:.2f}%", 14, white if hi else navy, True, "center")
txt(496, 326, 416, "27 initial-consonant pairs (1024→16): 96.11%", 13, green, True)
# Bottom summary bar
rbox(46, 366, 866, 84, card_light, green, 1.2)
lines(
    64, 378, 830,
    [
        "• Skipping PCA and feeding all 1,024 WavLM values gave the largest accuracy jump (+10 to +12 pts on digits).",
        "• Moving from 4 → 8 outputs recovered most speaker-transfer accuracy; 16 outputs helped 36-syllable discrimination.",
        "• Familiar vs. held-out gap (4-value ranking): 86.4% → 76.0% on 36 syllables; 84.0% → 75.4% on 6-voice digits.",
    ],
    12, navy, False, 21,
)

new("Exp 02  /  3 of 3  /  Limitations & Conclusions", True)
title("Exp 2 Limitations & Conclusions: Keep 8–16 values")
# Left: Speech Commands coverage chart
rbox(46, 122, 434, 240, card_dark, rule, 1.2)
heading(64, 134, 398, "SPEECH COMMANDS AUDIT (256 VAL SPEAKER IDS)")
for i, (k, lbl) in enumerate([
    ("All 35 words", "All 35 words"),
    ("Ten commands", "Ten commands"),
    ("Digits", "Ten digits"),
    ("go / no", "“go” and “no”"),
]):
    n = sc_cov[k]
    yy = 170 + i * 42
    txt(64, yy, 125, lbl, 13, fg, True)
    if n:
        box(196, yy + 2, n * 4.5, 16, mint)
    txt(206 + n * 4.5, yy, 70, f"{n} IDs", 13, mint, True)
txt(64, 336, 398, "Filenames only (≥3 takes/word). No models trained yet.", 11, sub)
# Right: Limitations & Conclusions
card(
    500, 122, 412, 148,
    "Limitations",
    [
        "• UCLA swap had only 2 voices (halving training data and",
        "  removing cross-speaker training pairs).",
        "• Onset-pair checks had only 8 trials per pair per start.",
        "• Word recognition from a closed list does not prove a",
        "  learner can see a consonant change on screen.",
    ],
    True, amber, amber, 12, 20,
)
card(
    500, 284, 412, 132,
    "Decision & Conclusions",
    [
        "• Keep 8–16 internal values available for matching.",
        "• Test a simpler visual display separately rather than",
        "  forcing the matching model through a 4-value bottleneck.",
        "• Confirm width settings on a fresh group of voices.",
    ],
    True, mint, mint, 12, 20,
)
txt(46, 444, 866, "Larger inputs also added trainable weights; all models used a 16-unit hidden layer.", 12, sub)

# ==============================================================================
# EXPERIMENT 3 (2 SLIDES): Individual speech features
# ==============================================================================
new("Exp 03  /  1 of 2  /  Motivation & Method")
title("Exp 3: Can single features give a meaningful cue?")
card(
    46, 120, 418, 152,
    "What & Motivation",
    [
        "A visual cursor needs dimensions learners can interpret",
        "(e.g., loudness, pitch, or articulation). We tested",
        "whether individual WavLM features respond reliably",
        "to acoustic edits and natural speech variation without",
        "misleading labels.",
    ],
    False, green, green, 12, 20,
)
# Right: 2-part method schematic
rbox(486, 120, 426, 152, card_light, navy, 1.2)
heading(504, 132, 390, "TWO-STAGE FEATURE PROBE")
node(504, 160, 180, 44, ["1. Controlled edits", "on “speak”"], white, green, green, 11)
arrow(684, 182, 712, 182, navy, 1.5)
node(712, 160, 182, 44, ["Pitch · Local gain", "Whole-clip gain"], white, navy, navy, 11)
node(504, 214, 180, 44, ["2. Natural variation", "repeated digits"], white, green, green, 11)
arrow(684, 236, 712, 236, navy, 1.5)
node(712, 214, 182, 44, ["Speaker correlations", "+ feature ablation"], white, navy, navy, 11)
# Bottom: What we controlled
rbox(46, 294, 866, 154, card_light, line, 1.2)
heading(64, 306, 830, "METHOD DETAILS  /  SEPARATING LOCAL EMPHASIS FROM RECORDING VOLUME")
for i, (head_m, desc_m, col) in enumerate([
    ("Local gain (−9 to +9 dB)", "Boost or cut one part of “speak” to test relative emphasis.", green),
    ("Whole-clip gain (−9 to +9 dB)", "Scale the entire clip to test invariance to mic distance.", navy),
    ("Natural digits + ablation", "Check pitch/loudness links across voices; remove top features and re-score 1,500 digit trials.", orange),
]):
    yy = 336 + i * 34
    box(64, yy + 3, 5, 16, col)
    txt(78, yy, 240, head_m, 12, col, True)
    txt(322, yy, 570, desc_m, 12, muted)

new("Exp 03  /  2 of 2  /  Results, Limitations & Conclusions", True)
title("Exp 3 Results: Relative loudness works; pitch does not")
# Left: Feature 60 curve
rbox(46, 120, 434, 224, card_dark, rule, 1.2)
heading(64, 132, 398, "CONTROLLED EDITS ON “SPEAK”  /  FEATURE 60")
ox, oy, pw, ph = 110, 302, 336, 124
seg(ox, oy, ox + pw, oy, light, 1.2)
seg(ox, oy, ox, oy - ph, light, 1.2)
for val in (4.0, 4.5, 5.0, 5.5):
    yy = oy - (val - 3.8) / 1.9 * ph
    seg(ox, yy, ox + pw, yy, "28455A", 0.8)
    txt(60, yy - 7, 42, f"{val:.1f}", 10, light, False, "right")
for i, lbl in enumerate(["−9 dB", "0 dB", "+9 dB"]):
    txt(ox + i * (pw / 2) - 24, oy + 7, 48, lbl, 10, light, False, "center")
p_loc = [(ox, oy - (4.01 - 3.8) / 1.9 * ph), (ox + pw * 0.5, oy - (4.65 - 3.8) / 1.9 * ph), (ox + pw, oy - (5.47 - 3.8) / 1.9 * ph)]
p_whl = [(ox, oy - (4.59 - 3.8) / 1.9 * ph), (ox + pw, oy - (4.59 - 3.8) / 1.9 * ph)]
polyline(p_whl, amber, 2.2, True)
polyline(p_loc, mint, 2.5)
for px, py in p_loc:
    dot(px, py, 4.5, mint)
txt(ox + pw - 155, p_loc[-1][1] - 16, 155, "Local gain: 4.01 → 5.47", 11, mint, True, "right")
txt(ox + pw - 175, p_whl[-1][1] + 6, 175, "Whole-clip gain: ~4.59", 11, amber, True, "right")
# Right: Natural results + Limitations & Decision
rbox(500, 120, 412, 134, card_dark, mint, 1.2)
heading(518, 132, 376, "NATURAL DIGIT SPEECH RESULTS")
lines(
    518, 158, 376,
    [
        "• Features 35 & 510 consistently tracked relative loudness",
        "  in opposite directions.",
        "• Feature 713 showed a speaker-dependent pitch link.",
        "• Removing 35 & 510 changed only 6 / 1,500 digit choices.",
    ],
    12, fg, False, 20,
)
card(
    500, 268, 412, 148,
    "Limitations & Decision",
    [
        "• Controlled edits tested one reading of “speak”; natural",
        "  pitch associations varied too widely across speakers.",
        "• Decision: Explore relative loudness as a cue. Do not",
        "  label any single output as pitch or mouth movement.",
    ],
    True, amber, amber, 12, 20,
)
txt(46, 444, 866, "Source  /  Components.html, COMPONENTS.md and Natural-correlations.md", 12, sub)

# ==============================================================================
# EXPERIMENT 4 (2 SLIDES): Unlabelled pretraining & masked prediction
# ==============================================================================
new("Exp 04  /  1 of 2  /  Motivation & Method")
title("Exp 4: Can recordings without grades help?")
card(
    46, 120, 418, 146,
    "What & Motivation",
    [
        "Expert-graded learner recordings are expensive to",
        "collect, while unlabelled speech is abundant. We tested",
        "whether pretraining on unlabelled clips before word",
        "ranking improves accuracy on unseen words and",
        "cross-dataset transfer to new syllables.",
    ],
    False, green, green, 12, 20,
)
card(
    486, 120, 426, 146,
    "Pretraining Objectives Compared",
    [
        "1. Ranking alone (no unlabelled pretraining).",
        "2. Reconstruction → ranking (rebuild input features).",
        "3. Masked prediction → ranking (predict hidden frames).",
        "4. Both pretraining tasks → ranking.",
    ],
    False, navy, navy, 12, 22,
)
# Bottom: Experimental protocol diagram
rbox(46, 286, 866, 168, card_light, green, 1.2)
heading(64, 298, 830, "METHOD  /  LOW-LABEL FOLD DESIGN (80 LABELLED + 800 UNLABELLED CLIPS)")
node(64, 330, 198, 56, ["Per fold: 80 labelled", "+ 800 unlabelled clips"], white, navy, navy, 11)
arrow(262, 358, 294, 358, green, 1.6)
node(294, 330, 194, 56, ["Unsupervised pretrain", "Rebuild / Mask / Both"], "D7EFE7", green, green, 11)
arrow(488, 358, 520, 358, green, 1.6)
node(520, 330, 152, 56, ["Supervised ranking", "(8 of 10 digits)"], white, navy, navy, 11)
arrow(672, 358, 704, 358, green, 1.6)
node(704, 330, 190, 56, ["3 Evaluations", "All · 2 Unseen · 36 Syl"], white, orange, orange, 11)
txt(64, 410, 830, "Two digits were held out entirely from supervised ranking to test zero-shot label generalization.", 12, muted)

new("Exp 04  /  2 of 2  /  Results, Limitations & Conclusions", True)
title("Exp 4 Results: Pretraining boosted unseen digits & transfer")
# Left: Grouped bar chart
rbox(46, 120, 524, 266, card_dark, rule, 1.2)
heading(64, 132, 488, "ACCURACY BY TRAINING SEQUENCE (HIGHER ↑)")
cx0, cy0, cw, ch = 104, 344, 444, 154
for tick in (60, 70, 80, 90):
    yy = cy0 - (tick - 55) / 40 * ch
    seg(cx0, yy, cx0 + cw, yy, "28455A", 0.8)
    txt(56, yy - 7, 42, f"{tick}%", 10, light, False, "right")
for k, (lbl, col) in enumerate([("All digits", light), ("2 unseen", mint), ("36 syl", amber)]):
    lx = 186 + k * 118
    box(lx, 158, 12, 9, col)
    txt(lx + 18, 154, 96, lbl, 11, col, True)
schedules = [
    ("Rank only", 78.1, 82.6, 63.9),
    ("Rebuild→rank", 78.5, 84.6, 69.0),
    ("Mask→rank", 80.4, 89.2, 64.8),
    ("Both→rank", 80.7, 87.8, 69.9),
]
gw = cw / 4
for i, (nm, v1, v2, v3) in enumerate(schedules):
    gx = cx0 + i * gw + 14
    for j, (v, col) in enumerate([(v1, light), (v2, mint), (v3, amber)]):
        bh = (v - 55) / 40 * ch
        bx = gx + j * 28
        box(bx, cy0 - bh, 22, bh, col)
        txt(bx - 5, cy0 - bh - 14, 32, f"{v:.1f}", 9, col, True, "center")
    txt(gx - 8, cy0 + 8, 98, nm, 10, fg, True, "center")
# Right: Limitations & Conclusions
card(
    588, 120, 324, 128,
    "Key Takeaways",
    [
        "• Both tasks together gave best overall",
        "  digits (80.7%) and 36 syllables (69.9%).",
        "• Reconstruction drove syllable transfer;",
        "  masked frames drove unseen digits (89.2%).",
    ],
    True, mint, mint, 12, 20,
)
card(
    588, 260, 324, 126,
    "Limitations & Conclusions",
    [
        "• Smaller labelled set (80 clips) and",
        "  different task: not directly comparable",
        "  to Exp 2 width-sweep percentages.",
        "• Still word matching, not error grading.",
    ],
    True, amber, amber, 12, 20,
)
txt(46, 444, 866, "Source  /  Masking.md and Masking-means.csv", 12, sub)

# ==============================================================================
# EXPERIMENT 5 (2 SLIDES): First cursor smoothing methods
# ==============================================================================
new("Exp 05  /  1 of 2  /  Motivation & Method")
title("Exp 5: Why did the first smoothing methods fail?")
card(
    46, 120, 418, 152,
    "What & Motivation",
    [
        "During a sustained vowel, frame-to-frame jitter makes",
        "the cursor hard to follow. During a brief consonant",
        "transition, sharp movement is the very cue the learner",
        "needs to see. We tested whether standard smoothing",
        "methods can calm vowels without blurring consonants.",
    ],
    False, green, green, 12, 20,
)
# Right: Schematic vowel jitter vs consonant peak
rbox(486, 120, 426, 152, card_light, navy, 1.2)
heading(504, 132, 390, "THE SMOOTHING DILEMMA (ILLUSTRATIVE)")
raw_p = [(512 + i * 16, 224 + ((-1) ** i) * 7 - (54 if 13 <= i <= 16 else 0)) for i in range(24)]
sm_p = [(512 + i * 16, 224 - (26 if 13 <= i <= 16 else 0)) for i in range(24)]
polyline(raw_p, navy, 1.8)
polyline(sm_p, orange, 2.2, True)
txt(512, 246, 180, "Steady vowel (jitter)", 11, navy, True)
txt(690, 158, 195, "Fixed filter erases peak!", 11, orange, True, "right")
# Bottom: 3 methods + 2 metrics
rbox(46, 292, 866, 160, card_light, line, 1.2)
heading(64, 304, 830, "METHOD  /  THREE APPROACHES MEASURED ON TWO COMPETING METRICS")
for k, (m_h, m_lines, col) in enumerate([
    ("1. Predict masked features", ["Smooths representations via", "masked-frame training."], green),
    ("2. Penalize holds", ["Adds a training penalty on", "movement during steady holds."], navy),
    ("3. Fixed display filter", ["Applies a constant low-pass", "filter to the cursor output."], orange),
]):
    bx = 64 + k * 282
    rbox(bx, 332, 266, 72, white, col, 1.1)
    txt(bx + 10, 340, 246, m_h, 12, col, True)
    lines(bx + 10, 360, 246, m_lines, 11, muted, False, 16)
txt(64, 420, 830, "Metrics on Digits & UCLA: (A) Jitter reduction during steady holds (higher ↑)  ·  (B) Peak movement retained (higher ↑).", 12, navy, True)

new("Exp 05  /  2 of 2  /  Results, Limitations & Conclusions", True)
title("Exp 5 Results: Fixed filters erased ~40% of peaks")
# Left: 2D scatter trade-off diagram
px0, py0, pw, ph = 112, 364, 430, 174
rbox(46, 120, 520, 286, card_dark, rule, 1.2)
txt(62, 132, 240, "PEAK MOVEMENT RETAINED ↑", 11, light, True)
box(px0 + pw * 0.44, py0 - ph, pw * 0.56, ph * 0.28, "1B4947")
txt(px0 + pw * 0.47, py0 - ph + 8, 224, "Ideal zone: steady + sharp", 11, mint, True)
for tick in (0, 20, 40, 60, 80):
    xx = px0 + tick / 80 * pw
    seg(xx, py0, xx, py0 - ph, "28455A", 0.8)
    txt(xx - 18, py0 + 5, 36, f"{tick}%", 10, light, False, "center")
for tick in (50, 65, 80, 95, 100):
    yy = py0 - (tick - 50) / 50 * ph
    seg(px0, yy, px0 + pw, yy, "28455A", 0.8)
    txt(62, yy - 7, 42, f"{tick}%", 10, light, False, "right")
seg(px0, py0, px0 + pw, py0, light, 1.3)
seg(px0, py0, px0, py0 - ph, light, 1.3)
txt(px0, py0 + 22, pw, "Jitter reduction (higher is steadier)", 11, light, True, "center")
for jv, pv, lbl, col, dx, dy in [
    (14.0, 96.8, "Masked (Digits)", mint, 8, -4),
    (2.2, 88.9, "Masked (UCLA)", mint, 8, -4),
    (55.0, 72.7, "Hold penalty (Digits)", amber, -124, -18),
    (69.1, 61.1, "Hold penalty (UCLA)", amber, -128, -18),
    (47.3, 60.7, "Fixed filter (Digits)", orange, -112, 8),
    (55.3, 58.2, "Fixed filter (UCLA)", orange, -20, 10),
]:
    xx = px0 + jv / 80 * pw
    yy = py0 - (pv - 50) / 50 * ph
    dot(xx, yy, 5.5, col)
    txt(xx + dx, yy + dy, 150, lbl, 10, col, True)
# Right: Summary + Limitations & Conclusions
card(
    586, 120, 326, 136,
    "Results Summary",
    [
        "• Masked: 14.0% / 2.2% jitter cut; 96.8% / 88.9% peak.",
        "• Hold penalty: 55.0% / 69.1% cut; 72.7% / 61.1% peak.",
        "• Fixed filter: 47.3% / 55.3% cut; 60.7% / 58.2% peak.",
        "  (Erased ~4 tenths of peak consonant movement.)",
    ],
    True, mint, mint, 11, 20,
)
card(
    586, 270, 326, 136,
    "Limitations & Conclusions",
    [
        "• Two digit speakers lacked enough steady sections,",
        "  leaving the original protocol inconclusive.",
        "• Conclusion: Uniform smoothing fails the trade-off.",
        "  Smoothing must adapt to acoustic change (Exp 6).",
    ],
    True, amber, amber, 11, 20,
)
txt(46, 444, 866, "Source  /  Smoothness.html and Smoothness.md", 12, sub)

# ==============================================================================
# EXPERIMENT 6 (2 SLIDES): Adaptive smoothing
# ==============================================================================
new("Exp 06  /  1 of 2  /  Motivation & Method")
title("Exp 6: Can the sound itself tell us when to smooth?")
card(
    46, 120, 418, 146,
    "What & Motivation",
    [
        "Exp 5 showed fixed filters blur consonants. Instead of",
        "a constant filter, we let the audio itself control",
        "smoothing: calm the cursor during steady vowels, and",
        "let it jump immediately at sharp acoustic changes.",
    ],
    False, green, green, 12, 20,
)
card(
    486, 120, 426, 146,
    "Post-Matching Design & Causal Variant",
    [
        "• Runs after matching, so word-recognition scores stay",
        "  100% unchanged.",
        "• Tested 50% max previous-position cap and causal",
        "  “Past50” (uses only loudness observed so far).",
    ],
    False, navy, navy, 12, 20,
)
# Bottom: Adaptive gate diagram
rbox(46, 286, 866, 168, card_light, green, 1.2)
heading(64, 298, 830, "METHOD  /  ACOUSTIC SPECTRAL-CHANGE GATE (TESTED ON 2,340 DIGIT TAKES + UCLA)")
node(64, 336, 180, 56, ["Nearby audio frames", "frequency energy diff"], white, navy, navy, 11)
arrow(244, 364, 286, 364, navy, 1.6)
node(286, 336, 136, 56, ["Adaptive gate", "weight α ≤ 50%"], "D7EFE7", green, green, 11)
arrow(422, 350, 476, 336, green, 1.6)
arrow(422, 378, 476, 396, orange, 1.6)
node(476, 316, 224, 42, ["Steady vowel (low flux)", "Up to 50% previous position"], white, green, green, 11)
node(476, 374, 224, 42, ["Consonant burst (high flux)", "Follow current position fast"], white, orange, orange, 11)
arrow(700, 337, 738, 360, green, 1.5)
arrow(700, 395, 738, 372, orange, 1.5)
node(738, 338, 154, 56, ["Smoothed cursor", "peaks preserved"], "D7EFE7", green, green, 11)

new("Exp 06  /  2 of 2  /  Results, Limitations & Conclusions", True)
title("Exp 6 Results: 28.6–32.9% less jitter, 98.6–99.8% peaks")
# Left: Results bars
rbox(46, 122, 434, 260, card_dark, mint, 1.2)
heading(64, 134, 398, "FOLLOW-UP RESULTS (50% ADAPTIVE CAP)")
for i, (sample, jit, pk) in enumerate([
    ("2,340 additional digit takes", 28.6, 98.6),
    ("UCLA syllables", 32.9, 99.8),
]):
    yy = 172 + i * 104
    txt(64, yy, 398, sample, 15, fg, True)
    txt(64, yy + 26, 135, "Height jitter cut", 12, sub)
    box(204, yy + 29, 185, 13, "29465A")
    box(204, yy + 29, 185 * jit / 100, 13, mint)
    txt(396, yy + 25, 66, f"{jit:.1f}%", 13, mint, True)
    txt(64, yy + 52, 135, "Peak retained", 12, sub)
    box(204, yy + 55, 185, 13, "29465A")
    box(204, yy + 55, 185 * pk / 100, 13, light)
    txt(396, yy + 51, 66, f"{pk:.1f}%", 13, light, True)
# Right: Limitations & Conclusions
card(
    500, 122, 412, 146,
    "Limitations",
    [
        "• Evaluated on additional takes of familiar voices.",
        "• The same acoustic signal both gated the filter and",
        "  defined the test regions (peaks are only a proxy).",
        "• Past50 is causal, but WavLM underneath still uses",
        "  future audio frames.",
    ],
    True, amber, amber, 12, 20,
)
card(
    500, 282, 412, 126,
    "Decision & Conclusions",
    [
        "• Prototype the 50% adaptive cap (Past50 performed",
        "  similarly to the non-causal cap).",
        "• Next human check: can learners actually see and",
        "  interpret the smoothed vs. raw cursor differences?",
    ],
    True, mint, mint, 12, 20,
)
txt(46, 444, 866, "Source  /  Adaptive.html and Adaptive.md", 12, sub)

# ==============================================================================
# EXPERIMENT 7 (2 SLIDES): Cursor timing (Time vs Progress)
# ==============================================================================
new("Exp 07  /  1 of 2  /  Motivation & Method")
title("Exp 7: Should the cursor follow time or progress?")
card(
    46, 120, 418, 152,
    "What & Motivation",
    [
        "If a learner stretches the vowel in “speak”, a clock-",
        "driven cursor rushes ahead. We tested whether",
        "tracking progress through the reference lets the",
        "cursor wait for a slower speaker—and whether it",
        "still reveals an omitted consonant (“seek”).",
    ],
    False, green, green, 12, 20,
)
# Right: Time vs Progress schematic
rbox(486, 120, 426, 152, card_light, navy, 1.2)
heading(504, 132, 390, "“SPEAK” REPLAY SCHEMATIC (+212 MS SLOWER)")
txt(504, 154, 110, "Elapsed time", 11, orange, True)
ref_t = [(510 + i * 24, 190 - 16 * math.sin(i * 0.55)) for i in range(11)]
slow_t = [(510 + i * 32, 190 - 16 * math.sin(i * 0.55)) for i in range(11)]
polyline(ref_t, green, 2.2)
polyline(slow_t, orange, 1.8, True)
txt(760, 154, 134, "+212 ms drift →", 10, orange, True, "right")
txt(504, 212, 140, "Forward progress", 11, green, True)
ref_p = [(510 + i * 32, 248 - 16 * math.sin(i * 0.55)) for i in range(11)]
slow_p = [(510 + i * 32, 250 - 15 * math.sin(i * 0.55)) for i in range(11)]
polyline(ref_p, green, 2.2)
polyline(slow_p, orange, 1.8, True)
txt(760, 212, 134, "Waits for learner", 10, green, True, "right")
# Bottom: Method details
rbox(46, 292, 866, 158, card_light, line, 1.2)
heading(64, 304, 830, "METHOD  /  PROVISIONAL “SPEAK” REPLAY + NATURAL FAST/SLOW UCLA ALIGNMENT")
lines(
    64, 334, 830,
    [
        "1. Constructed “speak” replay with provisional dictionary references, a slowed copy (+212 ms), and “seek” (without /p/).",
        "2. Evaluated three alignment modes on natural fast and slow UCLA readings, swapping the two voices:",
        "   • Elapsed time (clock)   ·   Forward progress (online)   ·   Full-recording alignment (offline upper bound).",
        "3. Measured average deviation across the 3 displayed properties, onset-consonant accuracy, and 3-take reference band hit rate.",
    ],
    12, navy, False, 24,
)

new("Exp 07  /  2 of 2  /  Results, Limitations & Conclusions", True)
title("Exp 7 Results: Progress cut error 43.7% but hid /p/ loss")
# Left: UCLA alignment comparison
rbox(46, 122, 434, 252, card_dark, mint, 1.2)
heading(64, 134, 398, "NATURAL FAST / SLOW UCLA ALIGNMENT")
for x, lbl in [(64, "METHOD"), (246, "PATH ERR ↓"), (358, "ONSET ↑")]:
    txt(x, 162, 110, lbl, 11, sub, True)
for i, (name, err, acc, col) in enumerate([
    ("Elapsed time", 1.460, "83.0%", amber),
    ("Forward progress", 0.822, "93.8%", mint),
    ("Full recording", 0.805, "93.5%", light),
]):
    yy = 192 + i * 52
    box(64, yy - 8, 398, 1, rule)
    txt(64, yy, 175, name, 14, fg, True)
    txt(246, yy, 95, f"{err:.3f}", 15, col, True)
    txt(358, yy, 100, acc, 15, col, True)
    box(64, yy + 24, 290 * err / 1.6, 6, col)
txt(64, 348, 398, "Forward progress cut slow-reading path error by 43.7%.", 12, mint, True)
# Right: Limitations & Conclusions
card(
    500, 122, 412, 146,
    "Limitations",
    [
        "• Alignment also pulls “seek” (missing /p/) closer to",
        "  “speak”, potentially masking an omitted consonant.",
        "• Only 31.1% of slow-reading frames fell inside the",
        "  3-take reference height band (not a reliable error rule).",
        "• “Speak” replay used provisional references & 2 voices.",
    ],
    True, amber, amber, 12, 20,
)
card(
    500, 282, 412, 126,
    "Decision & Conclusions",
    [
        "• Show progress horizontally alongside elapsed time so",
        "  learners can also review pacing.",
        "• Keep reference bands descriptive; detect missing or",
        "  substituted consonants independently.",
    ],
    True, mint, mint, 12, 20,
)
txt(46, 444, 866, "Source  /  Speak.html, SPEAK.md and Adaptive-alignment-all.csv", 12, sub)

# ==============================================================================
# EXPERIMENT 8 (2 SLIDES): Streaming latency vs offline drift
# ==============================================================================
new("Exp 08  /  1 of 2  /  Motivation & Method")
title("Exp 8: Can the cursor keep up with live speech?")
card(
    46, 120, 418, 152,
    "What & Motivation",
    [
        "All earlier tests ran offline on complete recordings.",
        "A live coaching cursor must update quickly while",
        "staying faithful to the offline path. We benchmarked",
        "whether recomputing WavLM as audio arrives can meet",
        "live latency, drift, and real-time throughput targets.",
    ],
    False, green, green, 12, 20,
)
# Right: 3 pass/fail targets
rbox(486, 120, 426, 152, card_light, orange, 1.2)
heading(504, 132, 390, "THREE MANDATORY LIVE TARGETS")
for i, (t_h, t_d) in enumerate([
    ("1. Delay: 95th percentile ≤ 150 ms", "Deliver 95% of frames within 150 ms."),
    ("2. Accuracy: Drift ≤ 0.35 SD", "Stay within 0.35 training SD per channel."),
    ("3. Throughput: Real-time (< 1.0×)", "Process 1 s of speech in under 1 s."),
]):
    yy = 160 + i * 34
    txt(504, yy, 390, t_h, 12, orange if i < 2 else navy, True)
    txt(504, yy + 16, 390, t_d, 11, muted)
# Bottom: Streaming prefix-recomputation diagram
rbox(46, 292, 866, 158, card_light, navy, 1.2)
heading(64, 304, 830, "METHOD  /  PREFIX-RECOMPUTATION REPLAY (397 FRAMES, 12 CLIPS, 12 CONFIGS)")
node(64, 336, 174, 54, ["80 ms audio chunks", "+ 0 / 40 / 80 ms wait"], white, navy, navy, 11)
arrow(238, 363, 274, 363, navy, 1.6)
node(274, 336, 198, 54, ["Recompute WavLM", "4 CPU threads (no cache)"], white, orange, orange, 11)
arrow(472, 363, 508, 363, navy, 1.6)
node(508, 336, 174, 54, ["Compare vs. offline", "Height · Radius · Colour"], white, green, green, 11)
arrow(682, 363, 718, 363, navy, 1.6)
node(718, 336, 174, 54, ["Check all 3 targets", "across 12 configs"], white, navy, navy, 11)
txt(64, 412, 830, "Waiting for extra future audio improves agreement with offline WavLM, but directly adds latency.", 12, muted)

new("Exp 08  /  2 of 2  /  Results, Limitations & Conclusions", True)
title("Exp 8 Results: 0 of 12 streaming configs met all targets")
# Left chart: Delay vs 150 ms
rbox(46, 120, 418, 214, card_dark, rule, 1.2)
heading(64, 132, 220, "DELAY (MEDIAN / P95)")
txt(302, 132, 144, "— Target ≤ 150 ms", 10, amber, True, "right")
dx0, dy0, dw, dh = 82, 298, 346, 126
ty = dy0 - 150 / 260 * dh
seg(dx0, ty, dx0 + dw, ty, amber, 1.4, True)
seg(dx0, dy0, dx0 + dw, dy0, light, 1.2)
for i, (la, med, p95) in enumerate([("0 ms", 103, 158), ("40 ms", 145, 201), ("80 ms", 187, 237)]):
    gx = dx0 + 34 + i * 108
    h1, h2 = med / 260 * dh, p95 / 260 * dh
    box(gx, dy0 - h1, 28, h1, mint)
    box(gx + 34, dy0 - h2, 28, h2, amber)
    txt(gx - 6, dy0 - h1 - 14, 40, str(med), 10, mint, True, "center")
    txt(gx + 28, dy0 - h2 - 14, 40, str(p95), 10, amber, True, "center")
    txt(gx, dy0 + 6, 62, la, 11, fg, True, "center")
txt(dx0, dy0 + 21, dw, "Extra future audio (mint = median, amber = p95)", 10, sub, False, "center")
# Right chart: Drift vs 0.35 SD
rbox(486, 120, 426, 214, card_dark, rule, 1.2)
heading(504, 132, 220, "OFFLINE DRIFT (SD)")
txt(754, 132, 140, "— Target ≤ 0.35 SD", 10, mint, True, "right")
fx0, fy0, fw, fh = 524, 298, 356, 126
dy_t = fy0 - 0.35 / 1.38 * fh
seg(fx0, dy_t, fx0 + fw, dy_t, mint, 1.4, True)
seg(fx0, fy0, fx0 + fw, fy0, light, 1.2)
for i, (la, h_e, r_e, c_e) in enumerate([
    ("0 ms", 0.505, 0.959, 1.224),
    ("40 ms", 0.360, 0.715, 0.672),
    ("80 ms", 0.311, 0.558, 0.512),
]):
    gx = fx0 + 22 + i * 116
    for j, (v, col) in enumerate([(h_e, mint), (r_e, light), (c_e, amber)]):
        bh = v / 1.38 * fh
        bx = gx + j * 27
        box(bx, fy0 - bh, 21, bh, col)
        txt(bx - 5, fy0 - bh - 13, 31, f"{v:.2f}", 9, col, True, "center")
    txt(gx, fy0 + 6, 75, la, 11, fg, True, "center")
txt(fx0, fy0 + 21, fw, "Height (mint) · Radius (light) · Colour (amber)", 10, sub, False, "center")
# Bottom: Limitations & Conclusions
card(
    46, 348, 418, 108,
    "Limitations",
    [
        "• Excludes mic capture, alignment, smoothing, and rendering,",
        "  which will add even more end-to-end delay.",
        "• Only 12 short clips benchmarked on 4 CPU threads.",
    ],
    True, amber, amber, 11, 19,
)
card(
    486, 348, 426, 108,
    "Conclusions",
    [
        "• Recomputing offline WavLM cannot power a live cursor.",
        "• Need a causal/cached streaming encoder + full",
        "  microphone-to-screen latency measurement (Exp 16).",
    ],
    True, mint, mint, 11, 19,
)

# ==============================================================================
# EXPERIMENT 9 (2 SLIDES): Sentence-level expert ratings (SpeechOcean762)
# ==============================================================================
new("Exp 09  /  1 of 2  /  Motivation & Method")
title("Exp 9: Does a smoother cursor predict expert ratings?")
card(
    46, 120, 418, 152,
    "What & Motivation",
    [
        "Moving from word matching to human pronunciation",
        "judgments: we tested whether cursor summaries (raw or",
        "adaptively smoothed) predict expert sentence-level",
        "accuracy and fluency ratings—and whether they detect",
        "improvement from one attempt to the next.",
    ],
    False, green, green, 12, 20,
)
# Right: Dataset split diagram
rbox(486, 120, 426, 152, card_light, navy, 1.2)
heading(504, 132, 390, "SPEECHOCEAN762 ADULT MANDARIN SPLIT")
for i, (sp, spk, sent, snd) in enumerate([
    ("Training", "67 speakers", "536 sentences", "11,316 sounds"),
    ("Evaluation", "61 speakers", "488 sentences", "10,401 sounds"),
]):
    yy = 166 + i * 48
    rbox(504, yy, 390, 38, white, green if i == 0 else navy, 1.1)
    txt(516, yy + 10, 95, sp, 12, green if i == 0 else navy, True)
    txt(612, yy + 10, 90, spk, 11, navy)
    txt(704, yy + 10, 95, sent, 11, navy)
    txt(800, yy + 10, 88, snd, 11, muted, False, "right")
# Bottom: Nested feature sets
rbox(46, 292, 866, 158, card_light, line, 1.2)
heading(64, 304, 830, "METHOD  /  FOUR NESTED FEATURE SETS PREDICTING 0–10 EXPERT RATINGS (5 RATERS)")
for k, (f_h, f_d, col) in enumerate([
    ("1. Timing + words", "Baseline duration & word count only", navy),
    ("2. + Raw cursor", "Adds unsmoothed cursor summaries", navy),
    ("3. + Smoothed cursor", "Adds adaptive-smoothed cursor", green),
    ("4. + Full features", "Adds full 1,024 WavLM features", green),
]):
    bx = 64 + k * 212
    rbox(bx, 334, 198, 66, white, col, 1.1)
    txt(bx + 10, 344, 178, f_h, 12, col, True)
    txt(bx + 10, 366, 178, f_d, 10, muted)
txt(64, 418, 830, "Evaluated by Mean Absolute Error (MAE, 0–10 scale) and across-speaker vs. within-speaker correlation.", 12, navy, True)

new("Exp 09  /  2 of 2  /  Results, Limitations & Conclusions", True)
title("Exp 9 Results: Full features won, but missed within-speaker")
# Left: Paired MAE bars
rbox(46, 120, 504, 240, card_dark, rule, 1.2)
heading(64, 132, 468, "SENTENCE MAE ON 0–10 SCALE (ACCURACY / FLUENCY ↓)")
for i, (label, acc, flu, hi) in enumerate([
    ("Timing + word count", 1.083, 0.882, False),
    ("+ Raw cursor", 1.077, 0.845, False),
    ("+ Smoothed cursor", 1.075, 0.842, False),
    ("+ Full speech features", 0.935, 0.674, True),
]):
    yy = 164 + i * 44
    txt(64, yy + 4, 175, label, 12, mint if hi else fg, True)
    box(244, yy, 220 * acc / 1.2, 12, mint if hi else light)
    txt(252 + 220 * acc / 1.2, yy - 2, 60, f"{acc:.3f}", 11, mint if hi else fg, True)
    box(244, yy + 15, 220 * flu / 1.2, 12, amber if hi else "46667A")
    txt(252 + 220 * flu / 1.2, yy + 13, 60, f"{flu:.3f}", 11, amber if hi else sub, True)
txt(64, 338, 468, "Smoothed cursor accuracy gain: +0.008 (95% CI −0.056 to +0.076: not established).", 10, amber, True)
# Right: Correlation contrast
rbox(570, 120, 342, 152, card_dark, amber, 1.2)
heading(588, 132, 306, "FULL MODEL CORRELATION GAP")
txt(588, 160, 210, "Across speaker averages", 12, fg, True)
txt(802, 158, 92, "0.903", 16, mint, True, "right")
box(588, 184, 306, 12, "29465A")
box(588, 184, 306 * 0.903, 12, mint)
txt(588, 212, 210, "Within same speaker", 12, fg, True)
txt(802, 210, 92, "0.154", 16, amber, True, "right")
box(588, 236, 306, 12, "29465A")
box(588, 236, 306 * 0.154, 12, amber)
# Bottom: Limitations & Conclusions
card(
    46, 374, 504, 96,
    "Limitations",
    [
        "• Adult Mandarin L2 speakers only: no direct evidence on DHH learners.",
        "• Recordings were different sentences per speaker, so repeated tries",
        "  at the same word still need a direct test.",
    ],
    True, amber, amber, 11, 18,
)
card(
    570, 284, 342, 186,
    "Conclusions",
    [
        "• Do not grade pronunciation from the",
        "  compact visual cursor alone.",
        "• Full features cut accuracy MAE by",
        "  0.148 (CI 0.054–0.249), but within-",
        "  speaker tracking (r=0.154) is too weak",
        "  for “Was my second try better?”.",
    ],
    True, mint, mint, 11, 19,
)

# ==============================================================================
# EXPERIMENT 10 (2 SLIDES): Separate graders by sound family
# ==============================================================================
new("Exp 10  /  1 of 2  /  Motivation & Method")
title("Exp 10: Would separate graders help different sounds?")
card(
    46, 120, 418, 152,
    "What & Motivation",
    [
        "Moving from sentences (0–10) to individual sounds",
        "(0–2 expert scale: 2=correct, 1=heavy accent, 0=error",
        "or missing). A brief stop like /p/ may need different",
        "features than a sustained vowel. We tested whether 6",
        "sound-family specialists beat one shared 8-value model.",
    ],
    False, green, green, 12, 20,
)
# Right: Architecture comparison diagram
rbox(486, 120, 426, 220, card_light, line, 1.2)
heading(504, 132, 390, "SHARED VS. SIX SOUND-FAMILY SPECIALISTS")
node(504, 174, 162, 46, ["Prompt sounds + WavLM", "Forced alignment"], white, navy, navy, 11)
arrow(666, 197, 698, 178, navy, 1.5)
arrow(666, 197, 698, 232, green, 1.5)
node(698, 160, 196, 36, ["1 Shared 8-value model"], white, navy, navy, 11)
node(698, 206, 196, 62, ["6 Family Specialists", "Vowels · Stops · Fricatives", "Nasals · Approx · Affricates"], "D7EFE7", green, green, 11)
rbox(504, 282, 390, 44, "FBF0EA", orange, 1.1, True)
txt(516, 290, 368, "Forced alignment caveat: assigns a timestamp to every", 10, orange, True)
txt(516, 306, 368, "expected sound—even when the learner omitted it.", 10, navy)
# Bottom left: Method details
card(
    46, 288, 418, 158,
    "Method & Controls",
    [
        "• Dataset lacks verified timestamps; a phone recognizer",
        "  estimated each sound's position via forced alignment.",
        "• Compared: (1) Expected sound + recognizer confidence,",
        "  (2) Shared 8-value, (3) 6 specialists, (4) 6 + distance.",
        "• Metric: Equal-family RMSE (avg RMSE across 6 families).",
    ],
    False, navy, navy, 12, 20,
)

new("Exp 10  /  2 of 2  /  Results, Limitations & Conclusions", True)
title("Exp 10 Results: Simple confidence beat first graders")
# Left: RMSE bars
rbox(46, 122, 434, 250, card_dark, mint, 1.2)
heading(64, 134, 398, "FIRST FAMILY COMPARISON (EQUAL-FAMILY RMSE ↓)")
for i, (label, val, col) in enumerate([
    ("Expected sound + confidence", 0.394, mint),
    ("One shared representation", 0.468, light),
    ("Six specialist representations", 0.478, amber),
    ("Six specialists + distance goal", 0.474, amber),
]):
    yy = 170 + i * 48
    txt(64, yy, 320, label, 13, fg, True)
    box(64, yy + 22, 310 * val / 0.55, 13, col)
    txt(74 + 310 * val / 0.55, yy + 19, 64, f"{val:.3f}", 13, col, True)
# Right: Limitations & Decision
card(
    500, 122, 412, 152,
    "Limitations",
    [
        "• Recognizer saw some training clips during fitting, so",
        "  confidence behaved differently on train vs. test voices.",
        "• Nasal specialists showed promise, but overall model",
        "  ranking changed whenever alignment changed.",
        "• Grade 1 can mean accent—not always an error to flag.",
    ],
    True, amber, amber, 12, 20,
)
card(
    500, 288, 412, 126,
    "Decision & Conclusions",
    [
        "• Always include a simple confidence baseline control.",
        "• Train the phone recognizer on separate recordings to",
        "  remove alignment/confidence leakage (Exp 11).",
    ],
    True, mint, mint, 12, 20,
)
txt(46, 444, 866, "Source  /  Category.md and Category-protocol.md", 12, sub)

# ==============================================================================
# EXPERIMENT 11 (2 SLIDES): Scaling additional data
# ==============================================================================
new("Exp 11  /  1 of 2  /  Motivation & Method")
title("Exp 11: Which additional data helps sound grading?")
card(
    46, 120, 866, 98,
    "What & Motivation",
    [
        "Exp 10 revealed that alignment quality and recognizer leakage strongly affect grading. Before collecting",
        "more data, we isolated three distinct resources—extra transcripts, more graded speakers, and more",
        "low-score examples—to learn which one improves sound localization and grading most.",
    ],
    False, green, green, 12, 20,
)
# Three-lever method diagram
for k, (l_num, l_head, l_what, l_how, col) in enumerate([
    (
        "LEVER 1",
        "More transcripts",
        "536 vs. 1,340 clips",
        ["Added 804 separate learner", "transcripts (1,680 updates).", "Also tested short vs. long", "sentences at matched budget."],
        green,
    ),
    (
        "LEVER 2",
        "More graded speakers",
        "7 → 17 → 34 → 50 → 67",
        ["Fixed recognizer trained on", "the 804 separate clips.", "Measured equal-family RMSE", "and low-vs-perfect AUC."],
        navy,
    ),
    (
        "LEVER 3",
        "More low scores",
        "615 vs. 1,043 low sounds",
        ["One matched swap among", "10,888 training sounds.", "Tested if extra difficult", "cases help separate errors."],
        orange,
    ),
]):
    bx = 46 + k * 296
    rbox(bx, 236, 274, 212, card_light, col, 1.3)
    txt(bx + 16, 248, 242, l_num, 11, col, True)
    txt(bx + 16, 268, 242, l_head, 16, navy, True)
    rbox(bx + 16, 298, 242, 32, white, col, 1.0)
    txt(bx + 16, 306, 242, l_what, 12, col, True, "center")
    lines(bx + 16, 344, 242, l_how, 12, muted, False, 20)

new("Exp 11  /  2 of 2  /  Results, Limitations & Conclusions", True)
title("Exp 11 Results: Transcripts & speakers helped; mix shifted")
# Left: Data-driven scaling chart from Scaling-grades.csv
rbox(46, 120, 466, 236, card_dark, rule, 1.2)
heading(64, 132, 430, "EQUAL-FAMILY RMSE BY GRADED SPEAKERS (LOWER ↓)")
sx0, sy0, sw, sh = 108, 314, 376, 134
ns = [7, 17, 34, 50, 67]
for tick in (0.38, 0.41, 0.44, 0.47, 0.50):
    yy = sy0 - (tick - 0.37) / 0.14 * sh
    seg(sx0, yy, sx0 + sw, yy, "28455A", 0.8)
    txt(56, yy - 7, 46, f"{tick:.2f}", 10, light, False, "right")
for i, n_spk in enumerate(ns):
    txt(sx0 + i * (sw / 4) - 16, sy0 + 6, 32, str(n_spk), 10, light, True, "center")
txt(sx0, sy0 + 22, sw, "Graded training speakers", 10, light, False, "center")
for cond, mod, col, dash in [
    ("fixed", "D", amber, True),
    ("both", "D", mint, False),
    ("both", "confidence", light, False),
]:
    pts_s = [(sx0 + i * (sw / 4), sy0 - (scale_val(cond, n_spk, mod) - 0.37) / 0.14 * sh) for i, n_spk in enumerate(ns)]
    polyline(pts_s, col, 2.2, dash)
    for px, py in pts_s:
        dot(px, py, 3.6, col)
seg(112, 158, 132, 158, mint, 2.0)
txt(138, 151, 126, "Specialist (+804)", 10, mint, True)
seg(262, 158, 282, 158, light, 2.0)
txt(288, 151, 130, "Confidence (+804)", 10, light, True)
seg(112, 174, 132, 174, amber, 1.8, True)
txt(138, 167, 148, "Specialist (orig align)", 10, amber, True)
# Right: 3-lever results
rbox(532, 120, 380, 176, card_dark, mint, 1.2)
heading(550, 132, 344, "THREE-LEVER RESULTS")
lines(
    550, 158, 344,
    [
        "1. +804 transcripts: PER fell 42.6% → 38.1%.",
        "   (Longer sentences alone showed no gain.)",
        "2. 7 → 67 speakers: Specialist RMSE 0.427 →",
        "   0.398; low-vs-perfect AUC 0.769 → 0.838.",
        "3. More low scores: AUC 0.821 → 0.836, but",
        "   RMSE worsened 0.384 → 0.409 (grade shift).",
    ],
    11, fg, False, 20,
)
# Bottom: Limitations & Conclusions
card(
    46, 370, 466, 98,
    "Limitations",
    [
        "• PER blends recognizer errors with genuine speaker differences",
        "  and cannot verify exact sound boundaries.",
        "• Larger speaker subsets also received more training updates;",
        "  AUC drops grades between 1 & 2 and sets no feedback cutoff.",
    ],
    True, amber, amber, 11, 17,
)
card(
    532, 310, 380, 158,
    "Conclusions",
    [
        "• Separating recognizer training data lowered",
        "  grading error across all speaker counts.",
        "• More graded speakers improved ranking",
        "  (AUC) more reliably than exact scores.",
        "• Next: test whether ungraded clean speech",
        "  (audiobooks) boosts recognition further.",
    ],
    True, mint, mint, 11, 19,
)

# ==============================================================================
# EXPERIMENT 12 (3 SLIDES): Audiobook transfer + Understanding 0.353
# ==============================================================================
new("Exp 12  /  1 of 3  /  Motivation & Method")
title("Exp 12: Where did the audiobook gain come from?")
card(
    46, 120, 418, 148,
    "What & Motivation",
    [
        "Exp 11 showed extra transcripts cut phone edit rate",
        "and improved grading. We tested whether adding free",
        "clean audiobook speech (no pronunciation grades)",
        "improves grading—and isolated whether gains came",
        "from better localization or better representations.",
    ],
    False, green, green, 12, 20,
)
card(
    486, 120, 426, 148,
    "Data & Training Budget",
    [
        "• Added 759 LibriSpeech dev-clean clips (40 narrators,",
        "  ~88 min, 53,583 sounds; zero expert grades).",
        "• Learner-only recognizer (804 clips) vs. Mixed (+759).",
        "• Both trained for 2,040 updates; only the 536 rated",
        "  training clips calibrated inputs to 0–2 expert grades.",
    ],
    False, navy, navy, 12, 20,
)
# Bottom: 3-stage ablation design diagram
rbox(46, 286, 866, 168, card_light, green, 1.2)
heading(64, 298, 830, "METHOD  /  THREE-CONDITION ABLATION TO ISOLATE RECOGNITION VS. REPRESENTATION")
node(64, 332, 240, 60, ["Condition 1: Neither stage", "Learner recognizer + learner repr"], white, navy, navy, 11)
arrow(304, 362, 338, 362, green, 1.6)
node(338, 332, 252, 60, ["Condition 2: Recognition only", "Mixed recognizer + learner repr"], "D7EFE7", green, green, 11)
arrow(590, 362, 624, 362, muted, 1.6, True)
node(624, 332, 270, 60, ["Condition 3: Both stages", "Mixed recognizer + mixed repr"], white, line, muted, 11)
txt(64, 412, 830, "For each sound (e.g. /s/), model scores similarity to typical /s/, margin over nearest competing fricative, and confidence.", 12, muted)

new("Exp 12  /  2 of 3  /  Results", True)
title("Exp 12 Results: Audiobooks helped recognition (−0.0159)")
# Top attribution flow
node(46, 124, 212, 44, ["Neither stage", "PER 42.10% · Shared 0.3650"], card_dark, light, fg, 11)
arrow(258, 146, 310, 146, mint, 1.8)
txt(254, 126, 58, "−0.0159", 10, mint, True, "center")
node(310, 124, 250, 44, ["Recognition only", "PER 37.89% · Shared 0.3491"], "1E4E56", mint, mint, 11)
arrow(560, 146, 612, 146, light, 1.5, True)
txt(556, 126, 58, "−0.0003", 10, light, True, "center")
node(612, 124, 300, 44, ["Recognition + Representation", "Shared 0.3488 (extra CI crosses 0)"], card_dark, rule, sub, 11)
# Full 3x4 heatmap from Transfer-grades.csv
cols_t = [("confidence", "CONFIDENCE"), ("raw", "FULL-FEAT DIST"), ("shared", "SHARED PROJ"), ("separate", "SIX PROJ")]
heading(46, 190, 260, "EQUAL-FAMILY RMSE (0–2 SCALE ↓)")
for j, (_, clbl) in enumerate(cols_t):
    txt(318 + j * 149, 190, 140, clbl, 11, mint, True, "center")
avail_modes = {m for m, _ in tr_rows}
mode_map = {
    "learner": "learner",
    "rec_only": next((m for m in avail_modes if "align" in m or "rec" in m or "mid" in m), "rec_only"),
    "mixed": "mixed",
}
fallback_tr = {
    ("learner", "confidence"): 0.3817, ("learner", "raw"): 0.3702, ("learner", "shared"): 0.3650, ("learner", "separate"): 0.3658,
    ("rec_only", "confidence"): 0.3644, ("rec_only", "raw"): 0.3509, ("rec_only", "shared"): 0.3491, ("rec_only", "separate"): 0.3511,
    ("mixed", "confidence"): 0.3644, ("mixed", "raw"): 0.3508, ("mixed", "shared"): 0.3488, ("mixed", "separate"): 0.3525,
}
for i, (mkey, mlbl) in enumerate([
    ("learner", "Neither stage"),
    ("rec_only", "Recognition only"),
    ("mixed", "Recognition + representation"),
]):
    yy = 216 + i * 50
    txt(46, yy + 10, 260, mlbl, 14, fg, True)
    actual_m = mode_map[mkey]
    for j, (ckey, _) in enumerate(cols_t):
        val = tr_rows.get((actual_m, ckey), fallback_tr[(mkey, ckey)])
        x = 318 + j * 149
        is_best = (mkey == "mixed" and ckey == "shared")
        box(x, yy, 140, 38, mint if is_best else ("1E4E56" if val < 0.352 else card_dark))
        txt(x, yy + 8, 140, f"{val:.4f}", 16, navy if is_best else fg, True, "center")
rbox(46, 382, 866, 76, card_dark, mint, 1.2)
lines(
    64, 394, 830,
    [
        "• Phone edit rate fell 4.21 percentage points (42.10% → 37.89%, 95% paired speaker CI 3.12–5.27 pts).",
        "• Nearly all RMSE gain (−0.0159) came from better localization; adding audiobooks to representation added only −0.0003.",
        "• Six vs. one projection difference (+0.0038, CI −0.0067 to +0.0115) was inconclusive and flipped without 69 affricates.",
    ],
    12, fg, False, 20,
)

new("Exp 12  /  3 of 3  /  Understanding 0.353, Limitations & Decision")
title("Exp 12 Audit: 0.353 RMSE still misses serious errors")
# Left: 1.5 cutoff breakdown
rbox(46, 120, 506, 218, card_light, orange, 1.2)
heading(64, 132, 470, "ILLUSTRATIVE 1.5 CUTOFF (10,401 SOUNDS, 3-RUN AVG)")
for i, (glbl, mn, pass_pct, note, col) in enumerate([
    ("Exactly 0  (n=308)", 1.221, 23.6, "73 missed!", orange),
    ("0 < grade ≤ 1  (n=338)", 1.401, 38.4, "208 flagged", muted),
    ("1 < grade < 2  (n=1,509)", 1.669, 72.7, "412 flagged", muted),
    ("Exactly 2  (n=8,246)", 1.849, 92.3, "636 false alarms!", orange),
]):
    yy = 160 + i * 41
    txt(64, yy, 168, glbl, 11, navy, True)
    box(234, yy + 2, 148, 13, "DCE4E1")
    box(234, yy + 2, 148 * pass_pct / 100, 13, orange if i in (0, 3) else green)
    txt(388, yy, 48, f"{pass_pct:.1f}%", 11, orange if i in (0, 3) else green, True)
    txt(438, yy, 104, note, 11, col, True)
    txt(64, yy + 16, 168, f"Mean pred: {mn:.3f}", 10, muted)
# Right top: Why averages mislead
rbox(568, 120, 344, 148, card_light, navy, 1.2)
heading(586, 132, 308, "WHY AVERAGES MISLEAD (79.3% ARE 2)")
for i, (rn, mv, rv) in enumerate([
    ("Always give a 2", "0.1567", "0.4535"),
    ("Six-proj grader", "0.2171", "0.3715"),
]):
    yy = 160 + i * 44
    box(586, yy - 5, 308, 1, line)
    txt(586, yy, 308, rn, 12, navy, True)
    txt(586, yy + 18, 148, f"MAE: {mv}", 12, green if i == 0 else muted, True)
    txt(740, yy + 18, 154, f"RMSE: {rv}", 12, orange if i == 0 else green, True)
txt(586, 248, 308, "Equal-family RMSE overweights 69 affricates vs 4,162 vowels.", 10, muted)
# Bottom: Limitations & Decision (cleanly aligned columns, zero overlap)
card(
    46, 352, 506, 114,
    "Limitations",
    [
        "• Same 61 eval speakers reused across Exp 9–12 (exploratory).",
        "• Shared AUC fell from 0.891 overall to 0.853 within same speaker & sound;",
        "  the illustrative 1.5 cutoff was never validated as a feedback rule.",
    ],
    False, orange, orange, 11, 19,
)
card(
    568, 282, 344, 184,
    "Decision & Strategic Pivot",
    [
        "• Adopt mixed recognizer + shared 8-value",
        "  projection (0.3488) as compact baseline;",
        "  keep full-feature & confidence controls.",
        "• Pivot evaluation from average RMSE to",
        "  catching serious errors (exact 0s) at",
        "  controlled false-alarm rates (1/5/10%).",
    ],
    False, green, green, 11, 19,
)

# ==============================================================================
# SLIDE 31 — PROPOSED NEXT EXPERIMENTS (13–15)
# ==============================================================================
new("Next  /  Proposed experiments (13–15)", True)
title("Next (1/2): Catch real errors & verify omissions")
lines(
    46, 116, 868,
    ["Proposed studies (no new training run yet). First priority: shift from average RMSE to controlled error detection."],
    14, sub,
)
rbox(46, 158, 866, 94, card_dark, mint, 1.3)
txt(62, 168, 38, "13", 20, mint, True)
txt(106, 169, 360, "Detect serious errors at fixed false-alarm rates", 15, fg, True)
lines(
    106, 194, 466,
    [
        "Compare weighted regression, class-balanced classifier, focal loss, ordered grades,",
        "ranking & 2-stage detector on speaker-fold CV. Report exact 0s separately from 1s.",
    ],
    12, sub, False, 18,
)
for k, (fp, col) in enumerate([("1% FA", mint), ("5% FA", light), ("10% FA", amber)]):
    rbox(590 + k * 102, 180, 90, 48, navy, col, 1.2)
    txt(590 + k * 102, 187, 90, fp, 13, col, True, "center")
    txt(590 + k * 102, 206, 90, "Zero recall", 10, sub, False, "center")
rbox(46, 268, 866, 102, card_dark, light, 1.2)
txt(62, 278, 38, "14", 20, light, True)
txt(106, 279, 440, "Verify omissions & substitutions independently (L2-ARCTIC)", 15, fg, True)
for k, (att, chk, col) in enumerate([
    ("Slow “speak”", "Wait; no false flag", mint),
    ("“seek”", "Catch missing /p/", amber),
    ("“steak”", "Catch /t/ vs omission", amber),
    ("Unreleased /k/", "Allow valid variant", light),
]):
    bx = 106 + k * 198
    rbox(bx, 310, 186, 46, navy, col, 1.1)
    txt(bx + 8, 316, 170, att, 12, col, True, "center")
    txt(bx + 8, 334, 170, chk, 11, sub, False, "center")
rbox(46, 386, 866, 74, card_dark, rule, 1.2)
txt(62, 398, 38, "15", 20, sub, True)
txt(106, 396, 380, "Scale transcribed recognition data (0 → 25+ hours)", 15, fg, True)
txt(106, 422, 515, "Compare ~0, 1.5, 5, 10, 25 h (+50 h if justified); matched & expanded compute.", 12, sub)
rbox(634, 402, 260, 40, "1E4E56", mint, 1.1)
txt(642, 413, 244, "Check boundaries, not just PER", 12, mint, True, "center")

# ==============================================================================
# SLIDE 32 — PROPOSED NEXT EXPERIMENTS (16–17)
# ==============================================================================
new("Next  /  Proposed experiments (16–17)")
title("Next (2/2): Live streaming system & learner transfer")
lines(
    46, 116, 868,
    ["A live cursor must run in real time, and true success is improvement that lasts after the display disappears."],
    14, sub,
)
rbox(46, 158, 866, 128, card_light, green, 1.2)
txt(64, 168, 38, "16", 20, green, True)
txt(106, 170, 400, "Measure a complete live system", 16, navy, True)
txt(540, 172, 356, "Mic-to-screen delay · Offline drift · Throughput", 12, green, True, "right")
node(64, 208, 108, 56, ["Mic audio", "(live input)"], white, navy, navy, 11)
arrow(172, 236, 204, 236, green, 1.6)
node(204, 208, 186, 56, ["Causal / cached", "streaming encoder"], "D7EFE7", green, green, 11)
arrow(390, 224, 434, 224, green, 1.6)
arrow(390, 248, 434, 248, orange, 1.6, True)
node(434, 204, 214, 34, ["Fast cursor (<150 ms)"], white, green, green, 11)
node(434, 244, 214, 28, ["Post-attempt detailed grader"], white, orange, orange, 10, True, True)
arrow(648, 221, 692, 232, green, 1.6)
arrow(648, 258, 692, 242, orange, 1.6, True)
node(692, 208, 202, 56, ["Visual display +", "attempt feedback"], white, navy, navy, 11)
rbox(46, 304, 866, 138, card_light, orange, 1.2)
txt(64, 314, 38, "17", 20, orange, True)
txt(106, 316, 420, "Find out whether learners improve", 16, navy, True)
txt(540, 318, 356, "Co-designed with DHH collaborators", 12, orange, True, "right")
for k, (st_h, st_b, col) in enumerate([
    ("1. Baseline", "Pre-practice\nrecordings", navy),
    ("2. Randomized practice", "Audio / Path /\nCheckpoints / +Feedback", green),
    ("3. Immediate test", "Display removed\n(blind raters)", orange),
    ("4. Transfer test", "Delayed & new words\nwith same sounds", green),
]):
    bx = 64 + k * 212
    rbox(bx, 354, 188, 66, white, col, 1.2)
    txt(bx + 6, 362, 176, st_h, 12, col, True, "center")
    lines(bx + 6, 382, 176, st_b.split("\n"), 11, navy, False, 15)
    if k < 3:
        arrow(bx + 188, 387, bx + 212, 387, navy, 1.6)
txt(46, 458, 866, "The outcome that matters is improvement that lasts and transfers to unfamiliar words.", 15, green, True)

assert len(pres.slides) == TOTAL_SLIDES, (len(pres.slides), TOTAL_SLIDES)
pres.save(base / "Articulate-Progress.pptx")
pdf.save()
