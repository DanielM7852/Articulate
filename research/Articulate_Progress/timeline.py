"""Local diagnostic for the first three example clips. Requires the pilot cache and reportlab."""

import json
from pathlib import Path

import numpy as np
from reportlab.lib.colors import HexColor
from reportlab.pdfgen.canvas import Canvas
from sklearn.decomposition import PCA

base = Path(__file__).resolve().parent
root = base.parents[1] / ".data/trajectory"
res = json.loads((root / "cvc/results.json").read_text())
manifest = json.loads((root / "cvc/manifest.json").read_text())
clips = {}
for row in manifest:
    if row["id"] in res["ids"] and row["speaker"] == "female" and row["speed"] == "fast":
        file = root / "frames" / res["model"]["cache_key"] / (row["sha256"] + ".npz")
        with np.load(file) as frame:
            clips[row["id"]] = (frame["seconds"] * 1000, frame["frames"].astype(float))
train = np.concatenate([pair[1] for pair in clips.values()])
scale = train.std(axis=0)
scale[scale == 0] = 1


def normalize(x):
    return (x - train.mean(axis=0)) / scale


model = PCA(n_components=4, svd_solver="randomized", random_state=0).fit(normalize(train))
output = Canvas(str(base / "Example-paths.pdf"), pagesize=(960, 580))


def label(x, y, s, size=15, c="#10283B", bold=False):
    output.setFillColor(HexColor(c))
    output.setFont("Helvetica-Bold" if bold else "Helvetica", size)
    output.drawString(x, 580 - y, s)


label(46, 44, "ARTICULATE    /    LOCAL DIAGNOSTIC", 12, "#00766D", True)
label(46, 93, "Three recordings on the same clock", 30, bold=True)
label(
    46,
    128,
    "One speaker, fast speech. Each line shows the first of the four compressed values over time.",
    16,
)
cases = [("puk", 1, "#00766D"), ("puk", 2, "#3355AD"), ("tuk", 1, "#B74C23")]
curves = []
for i, (name, rep, color) in enumerate(cases):
    times, features = clips[f"female-{name}-fast-{rep}"]
    curves.append((times, model.transform(normalize(features))[:, 0], color))
    label(85 + 245 * i, 175, f"{name}  /  take {rep}", 16, color, True)
max_t = 100 * np.ceil(max(max(t) for t, _, _ in curves) / 100)
limit = 5 * np.ceil(max(abs(v).max() for _, v, _ in curves) / 5)


def x(t):
    return 85 + 810 * t / max_t


def y(v):
    return 581 - 326 + 105 * v / limit


for val in [-limit, 0, limit]:
    output.setStrokeColor(HexColor("#CDDBDE"))
    output.line(85, y(val), 895, y(val))
    label(45, 585 - y(val), f"{val:.0f}", 12)
for t in np.arange(0, max_t + 1, 100):
    label(x(t) - 6, 462, f"{t:.0f}", 12)
for i, (times, values, color) in enumerate(curves):
    output.setLineWidth(2.4)
    output.setStrokeColor(HexColor(color))
    output.setDash([6, 3] if i == 1 else [])
    output.lines([(x(a), y(b), x(c), y(d)) for a, b, c, d in zip(times, values, times[1:], values[1:])])
label(340, 492, "Milliseconds from the start of each file", 14, bold=True)
label(
    46,
    530,
    "The vertical scale is a model coordinate in arbitrary units. The lines use the original timing, without alignment.",
    13,
)
label(
    46,
    552,
    "This view illustrates variation between recordings. The matching test uses every coordinate and aligns the sequences.",
    13,
)
output.save()
