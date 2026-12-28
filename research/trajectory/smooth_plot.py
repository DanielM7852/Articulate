"""Speaker-level changes, computed after averaging the three matched seeds."""

import csv
from pathlib import Path

OUT = Path(__file__).resolve().parents[1] / "Articulate_Progress"
METHODS = (("B", "Masked"), ("C", "Penalty"), ("D", "Both"), ("A-filter", "Filter"))
INK = "#122d43"


def plot():
    with (OUT / "Smoothness-folds.csv").open() as f:
        rows = {(r["held"], r["arm"]): r for r in csv.DictReader(f)}
    voices = [v for v, arm in rows if arm == "A"]
    svg = [
        '<svg xmlns="http://www.w3.org/2000/svg" width="1130" height="630" viewBox="0 0 1130 630" font-family="Arial, sans-serif" role="img" aria-labelledby="title desc">',
        '<title id="title">Cursor steadiness and movement by held-out speaker</title>',
        '<desc id="desc">Each cell compares the means of three seeds with ranking alone. Missing holds have no estimated change.</desc>',
        '<rect width="1130" height="630" rx="15" fill="#f6f8fc"/>',
    ]

    def label(x, y, txt, size=15, bold=False, anchor="start", color=INK):
        svg.append(
            f'<text x="{x}" y="{y}" fill="{color}" font-size="{size}" font-weight="{700 if bold else 400}" text-anchor="{anchor}">{txt}</text>'
        )

    label(26, 39, "Did the cursor steady without losing brief movements?", 26, True)
    label(
        26,
        68,
        "Each cell compares one speaker’s three-seed mean with ranking alone. Values are percentages.",
        17,
    )
    label(26, 128, "Held voice", 16, True)
    label(177, 128, "Holds¹", 15, True, "middle")
    for x, title in ((424, "Hold jitter reduction"), (876, "Peak movement retained")):
        label(x, 109, title, 19, True, "middle")
        for j, (_, name) in enumerate(METHODS):
            label(x + (j - 1.5) * 104, 137, name, 15, False, "middle")
    for i, voice in enumerate(voices):
        y = 170 + 45 * i + (19 if i >= 6 else 0)
        a = rows[voice, "A"]
        count = int(float(a["hold_clips"]))
        label(26, y + 5, voice if i < 6 else "UCLA " + voice, 16, True)
        label(
            177,
            y + 5,
            str(count) + ("/50" if i < 6 else "/72"),
            15,
            True,
            "middle",
            "#99510e" if count < 10 else INK,
        )
        for group, key in enumerate(("jitter", "movement")):
            for j, (arm, _) in enumerate(METHODS):
                x = 424 + 452 * group + (j - 1.5) * 104
                if a[key]:
                    ratio = float(rows[voice, arm][key]) / float(a[key])
                    val = 100 * (1 - ratio if group == 0 else ratio)
                    txt = f"{val:+.1f}" if group == 0 else f"{val:.1f}"
                    passed = val > 0 if group == 0 else val >= 90
                    bg = "#d1eee6" if passed else "#ffe1ce"
                    fg = "#095951" if passed else "#923814"
                else:
                    txt, bg, fg = "—", "#e6eaf1", "#56677b"
                svg.append(f'<rect x="{x - 49}" y="{y - 19}" width="98" height="39" rx="6" fill="{bg}"/>')
                label(x, y + 6, txt, 17, True, "middle", fg)
    label(
        26,
        567,
        "¹ Recordings with eligible holds. The two amber counts are below the minimum of 10. A dash means no estimate.",
        15,
    )
    label(
        26,
        595,
        "Green marks lower jitter or at least 90% movement retained. Neither colour gives an overall verdict.",
        15,
    )
    (OUT / "Smoothness-folds.svg").write_text("\n".join(svg + ["</svg>"]) + "\n")


if __name__ == "__main__":
    plot()
