"""Export matched fold summaries. No imputation of missing speaker measurements."""

import csv
import json
from pathlib import Path
from statistics import mean

from adaptive_align import write_csv
from adaptive_eval import ARMS
from adaptive_run import OUT, SEEDS, study, folder_for

REPORT = Path(__file__).resolve().parents[1] / "Articulate_Progress"
PANELS = ("digits", "extra", "cvc")


def read(path):
    with path.open() as f:
        return list(csv.DictReader(f))


def group(rows, keys):
    groups = {}
    for r in rows:
        groups.setdefault(tuple(r[k] for k in keys), []).append(r)
    result = []
    for labels, batch in groups.items():
        fields = dict(zip(keys, labels, strict=True))
        for k in rows[0]:
            if k in ("arm", "panel", "seed", "held"):
                continue
            values = [r[k] for r in batch if r[k] is not None]
            fields[k] = mean(values) if values else None
        result.append(fields)
    return result


def relative(records):
    for r in records:
        a = next(
            x
            for x in records
            if x["arm"] == "A" and x["panel"] == r["panel"] and x.get("held") == r.get("held")
        )
        for k in ("events", "hold_frames", "hold_clips", "clips"):
            if r[k] != a[k]:
                raise ValueError("Measurements do not use identical regions")
        for k in ("jitter", "radius_jitter", "colour_jitter"):
            r[k + "_reduction"] = 1 - r[k] / a[k] if a[k] else None
        r["peak_kept"] = r["movement"] / a["movement"]
        r["range_kept"] = r["height_range"] / a["height_range"]
        r["timing_delta_ms"] = r["delay_ms"] - a["delay_ms"]
        for k in ("accuracy", "onset"):
            r[k + "_pp"] = 100 * (r[k] - a[k]) if a[k] is not None else None


def summarize():
    runs = []
    for fold in study():
        for seed in SEEDS:
            _, folder = folder_for(fold, seed)
            rows = json.loads((folder / "metrics.json").read_text())
            expected = {
                (p, a)
                for a in ARMS
                for p in (("digits", "extra") if fold["corpus"] == "digits" else ("cvc",))
            }
            if len(rows) != len(expected) or {(r["panel"], r["arm"]) for r in rows} != expected:
                raise ValueError("Incomplete paired run")
            if any(r["held"] != fold["held"] or r["seed"] != seed for r in rows):
                raise ValueError("Unpaired run")
            runs.extend(rows)
    folds = group(runs, ("panel", "held", "arm"))
    totals = group(folds, ("panel", "arm"))
    relative(folds)
    relative(totals)
    for r in totals:
        members = [x for x in folds if x["panel"] == r["panel"] and x["arm"] == r["arm"]]
        r["measurable"] = sum(x["jitter"] is not None for x in members)
        r["adequate"] = sum(x["hold_clips"] >= 10 and x["events"] >= 10 for x in members)
        r["improved"] = sum((x["jitter_reduction"] or 0) > 0 for x in members)
        r["total_events"] = sum(x["events"] for x in members)
        r["total_hold_clips"] = sum(x["hold_clips"] for x in members)
        r["total_clips"] = sum(x["clips"] for x in members)
        r["min_peak_kept"] = min(x["peak_kept"] for x in members)
        r["min_range_kept"] = min(x["range_kept"] for x in members)
    for name, rows in (("runs", runs), ("folds", folds), ("means", totals)):
        write_csv(REPORT / f"Adaptive-{name}.csv", rows)
    for arm in ARMS:
        print(
            arm,
            *[
                f"{x['jitter_reduction'] * 100:.1f}% ({x['improved']}/{x['measurable']}) peak {x['peak_kept'] * 100:.1f}% min {x['min_peak_kept'] * 100:.1f}%"
                for x in totals
                if x["arm"] == arm
            ],
        )
    return totals


if __name__ == "__main__":
    summarize()
    write_csv(REPORT / "Adaptive-alignment.csv", read(OUT / "alignment_summary.csv"))
    comparisons = []
    for label in ("summary", "G50", "Past50", "G70", "P2.5"):
        comparisons.extend(
            dict(arm="A" if label == "summary" else label, **r) for r in read(OUT / f"alignment_{label}.csv")
        )
    write_csv(REPORT / "Adaptive-alignment-all.csv", comparisons)
    prefix = [r for n in (1, 4) for r in read(OUT / f"stream-{n}-gate/stream_summary.csv")]
    if len(prefix) != 12 or any(int(r["frames"]) != 397 or int(r["clips"]) != 12 for r in prefix):
        raise ValueError("Incomplete timing panel")
    write_csv(REPORT / "Adaptive-prefix.csv", prefix)
    write_csv(REPORT / "Adaptive-prefix-gate.csv", [r for r in prefix if r["threads"] == "4"])
    write_csv(REPORT / "Adaptive-expert.csv", read(OUT / "expert.csv"))
