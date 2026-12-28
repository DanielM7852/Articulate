"""Export balanced scores and verify held-out speaker and recording IDs."""

import csv
import json
from pathlib import Path
from statistics import mean

BASE = Path(__file__).resolve().parent
DATA = BASE.parents[1] / ".data/trajectory"
NAMES = {
    "1024": "Full 1024",
    "32": "PCA 32",
    "4": "PCA 4",
    "reconstruction": "Reconstruction",
    "ranking": "Ranking",
    "combined": "Combined",
}


def read(path):
    return json.loads((DATA / path).read_text())


def audited_rows(corpus):
    digits = corpus == "digits"
    manifest = (
        read("digits/manifest.json")["rows"] if digits else read("cvc/manifest.json")
    )
    lookup = {r["id"]: r for r in manifest}
    speakers = sorted({r["speaker"] for r in manifest})
    assert len(speakers) == (6 if digits else 2)
    all_queries = set()
    for i, held in enumerate(speakers):
        fold = read(f"speaker-folds/{corpus}/{held}.json")
        assert fold["held"] == held
        train = [lookup[k] for k in fold["train"]]
        test = [lookup[k] for k in fold["evaluation"]]
        assert len({r["sha256"] for r in train + test}) == len(train) + len(test)
        assert {r["speaker"] for r in train} == set(speakers) - {held}
        assert len(train) == (250 if digits else 216)
        assert len(test) == (350 if digits else 144)
        if digits:
            assert {r["take"] for r in train} == set(range(5, 10))
            assert all(r["take"] == 10 for r in test[:50])
            assert all(r["take"] < 5 for r in test[50:])
            assert all(r["speaker"] != held for r in test[:300])
            assert all(r["speaker"] == held for r in test[300:])
        else:
            assert fold["evaluation"] == read("many/split.json")["validation"]
        queries = {r["id"] for r in test if r["speaker"] == held}
        assert len(queries) == (50 if digits else 72) and queries.isdisjoint(
            all_queries
        )
        all_queries.update(queries)
        assert set(fold["scores"]) == set(NAMES)
        for key, label in NAMES.items():
            records = fold["scores"][key]
            assert len(records) == (1 if key.isdigit() else 5)
            for seed, r in enumerate(records):
                row = {
                    "corpus": corpus,
                    "speaker": f"{corpus}-{i + 1}",
                    "method": label,
                    "seed": "" if key.isdigit() else seed,
                    "held_out_accuracy": r["unseen" if digits else "accuracy"],
                    "familiar_accuracy": r.get("familiar", ""),
                    "pair_accuracy": "" if digits else 1 - r["pair_error"],
                }
                if digits:
                    assert (
                        len(r["digits"]) == 10
                        and abs(mean(r["digits"]) - r["unseen"]) < 1e-9
                    )
                else:
                    assert (
                        len(r["pairs"]) == 27
                        and abs(mean(r["pairs"].values()) - r["pair_error"]) < 1e-9
                    )
                for j in range(10):
                    row[f"digit_{j}"] = r["digits"][j] if digits else ""
                assert all(v == "" or 0 <= v <= 1 for v in list(row.values())[4:])
                yield row
    assert len(all_queries) == (300 if digits else 144)


def main():
    runs = list(audited_rows("cvc")) + list(audited_rows("digits"))
    assert len(runs) == 144
    with (BASE / "Speaker-runs.csv").open("w", newline="") as f:
        w = csv.DictWriter(f, fieldnames=list(runs[0]))
        w.writeheader()
        w.writerows(runs)
    with (BASE / "36-syllables.csv").open() as f:
        original = list(csv.DictReader(f))
    with (BASE / "Speaker-accuracy.csv").open("w", newline="") as f:
        writer = csv.writer(f)
        writer.writerow(
            [
                "method",
                "original_cvc",
                "heldout_cvc",
                "heldout_cvc_pairs",
                "familiar_digits",
                "heldout_digits",
            ]
        )
        for method in NAMES.values():
            c = [x for x in runs if x["corpus"] == "cvc" and x["method"] == method]
            d = [x for x in runs if x["corpus"] == "digits" and x["method"] == method]
            writer.writerow(
                [
                    method,
                    mean(
                        float(r["top1_accuracy"])
                        for r in original
                        if r["representation"] == method
                    ),
                    mean(x["held_out_accuracy"] for x in c),
                    mean(x["pair_accuracy"] for x in c),
                    mean(x["familiar_accuracy"] for x in d),
                    mean(x["held_out_accuracy"] for x in d),
                ]
            )


if __name__ == "__main__":
    main()
