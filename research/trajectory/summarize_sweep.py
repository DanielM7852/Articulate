"""Export completed runs, preserving which machine produced each observation."""

import argparse
import csv
import hashlib
import json
from pathlib import Path
from statistics import mean

from sweep import jobs

OBJECTIVES = ("reconstruction", "ranking", "combined")


def collect(root):
    sources = {
        dim: hashlib.sha256((root / name).read_bytes()).hexdigest()
        for dim, name in [(32, "pilot.npz"), (64, "pilot.npz"), (1024, "direct.npz")]
    }
    history = root / "norm-retries.json"
    retries = set(json.loads(history.read_text())) if history.exists() else set()
    rows = {}
    for host, folder in (("nrp", "nrp/results"), ("laptop", "prelim")):
        for file in sorted((root / folder).glob("*.json")):
            run = json.loads(file.read_text())
            d, widths, gate, decay, seed = run["config"]
            key = (d, tuple(widths), gate, decay, seed)
            if key in rows or run["source"] != sources[d] or run["steps"] != 500:
                raise ValueError(f"Duplicate run, wrong input or wrong training budget in {file}")
            row = dict(
                inputs=d,
                hidden="x".join(map(str, widths)),
                activation="SwiGLU" if gate else "GELU",
                initial_norm_overflow=file.stem in retries,
                optimizer="AdamW" if decay else "Adam",
                seed=seed,
                host=host,
                seconds=round(run["seconds"], 3),
                peak_kib=run["peak_kib"],
                torch=run["torch_version"],
                features_sha256=run["source"],
            )
            for obj in OBJECTIVES:
                score = run["results"][obj]
                if score["trials"] != 64 or score["error"] != (score["fast"] + score["slow"]) / 2:
                    raise ValueError(f"Invalid trial count or error in {file}")
                for stat in ("error", "fast", "slow"):
                    if not 0 <= score[stat] <= 1:
                        raise ValueError(f"Invalid error rate in {file}")
                    row[f"{obj}_{stat}"] = score[stat]
            rows[key] = row
    return rows


def report(rows, out):
    expected = set(jobs([32, 64], range(5))) | set(jobs([1024], [0]))
    if rows.keys() != expected:
        raise ValueError(f"Missing {len(expected - rows.keys())} runs, extra {len(rows.keys() - expected)}")
    with out.open("w", newline="") as f:
        w = csv.DictWriter(f, fieldnames=list(next(iter(rows.values()))))
        w.writeheader()
        w.writerows(rows[k] for k in sorted(rows))
    # Match the report by comparing widths only where no fp32 overflow occurred.
    excluded = {key[1:3] for key, row in rows.items() if row["initial_norm_overflow"]}
    for dims, seeds in [([32, 64, 1024], [0]), ([32, 64], range(5))]:
        for d in dims:
            subset = [
                rows[k] for k in jobs([d], seeds) if not (1024 in dims and k[1:3] in excluded)
            ]
            print(
                d,
                len(subset),
                {obj: round(100 * mean(r[obj + "_error"] for r in subset), 3) for obj in OBJECTIVES},
            )


if __name__ == "__main__":
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument("root", type=Path)
    p.add_argument("csv", type=Path)
    args = p.parse_args()
    report(collect(args.root), args.csv)
