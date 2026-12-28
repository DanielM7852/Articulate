"""Show paired, seed-averaged differences by training fold."""

import csv
from pathlib import Path
from statistics import mean

ROOT = Path(__file__).resolve().parent
LABELS = {
    "long": "Longer ranking",
    "B": "B   Reconstruction",
    "C": "C   Reconstruction continued",
    "D": "D   Masking",
    "E": "E   Masking continued",
    "F": "F   Combined pretraining",
}


def plot():
    with (ROOT / "Masking-runs.csv").open() as f:
        rows = [r for r in csv.DictReader(f) if r["pool_size"] == "800"]
    speakers = sorted({r["held"] for r in rows})
    svg = [
        (
            '<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 1100 432" width="1100" height="432" '
            'font-family="Arial, sans-serif" fill="#1d3147" role="img" aria-labelledby="title desc">'
        ),
        '<title id="title">Change from ranking alone in percentage points</title>',
        (
            '<desc id="desc">Each circle is one training fold averaged over three seeds. '
            "Diamonds are the average across the six folds.</desc>"
        ),
        '<rect width="1100" height="432" fill="#f8fafc" rx="12"/>',
        '<text x="24" y="35" font-size="23" font-weight="bold">Change from ranking alone</text>',
        (
            '<text x="24" y="62" font-size="16">Percentage points  ·  800 extra clips  ·  '
            "Each circle represents a training fold. Diamonds mark the mean.</text>"
        ),
    ]
    for i, label in enumerate(LABELS.values()):
        svg.append(f'<text x="24" y="{140 + i * 44}" font-size="17">{label}</text>')
    for center, key, title, color in [
        (440, "ten_way", "10 digits", "#23629c"),
        (840, "cvc", "36 syllables", "#007665"),
    ]:
        svg.append(
            f'<text x="{center}" y="101" text-anchor="middle" font-weight="bold" font-size="19">{title}</text>'
        )
        for tick in (-15, -10, -5, 0, 5, 10, 15):
            x = center + tick * 10
            line = "#748295" if tick == 0 else "#dce3ea"
            svg.append(f'<path d="M{x},112v267" stroke="{line}"/>')
            svg.append(
                f'<text x="{x}" y="405" text-anchor="middle" font-size="15">{format(tick, "+d") if tick else 0}</text>'
            )

        def score(arm, held, key=key):
            values = [float(r[key]) for r in rows if r["arm"] == arm and r["held"] == held]
            if len(values) != 3:
                raise ValueError("Incomplete fold")
            return mean(values)

        for i, arm in enumerate(LABELS):
            y = 134 + i * 44
            ds = [100 * (score(arm, s) - score("A", s)) for s in speakers]
            if len(ds) != 6 or max(map(abs, ds)) > 15:
                raise ValueError("Check fold count or extend the plot")
            lo, hi, avg = [center + v * 10 for v in (min(ds), max(ds), mean(ds))]
            svg.append(f'<path d="M{lo},{y}H{hi}" stroke="{color}" opacity=".4" stroke-width="2"/>')
            for s, v in zip(speakers, ds, strict=True):
                svg.append(
                    f'<circle cx="{center + v * 10}" cy="{y}" r="5" fill="{color}" opacity=".62">'
                    f"<title>Held out {s} ({v:+.1f} points)</title></circle>"
                )
            svg.append(
                f'<path d="M{avg},{y - 9}l9,9 -9,9 -9,-9Z" fill="#18324c" stroke="white" stroke-width="1.6"/>'
            )
            svg.append(
                f'<text x="{center + 211}" y="{y + 6}" text-anchor="end" font-weight="bold" font-size="17" fill="{color}">{mean(ds):+.1f}</text>'
            )
    (ROOT / "Masking-folds.svg").write_text("\n".join(svg + ["</svg>"]) + "\n")


if __name__ == "__main__":
    plot()
