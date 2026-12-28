import csv
from itertools import product
import json

import pytest

from width_report import export


def make_inputs(root):
    root.mkdir()
    for speaker, inputs, outputs, seed in product(range(6), (32, 64, 1024), (4, 8, 16), range(5)):
        score = 0.2 + speaker * 0.05 + seed * 0.01 + outputs * 0.001
        record = {
            "held": f"speaker-{speaker}",
            "inputs": inputs,
            "outputs": outputs,
            "seed": seed,
            "scores": {"unseen": score, "familiar": score + 0.05, "digits": [score] * 10},
        }
        (root / f"{speaker}-{inputs}-{outputs}-{seed}.json").write_text(json.dumps(record))


def test_complete_sweep_export(tmp_path):
    source, output = tmp_path / "inputs", tmp_path / "output"
    make_inputs(source)
    export(source, output)
    with (output / "Width-runs.csv").open() as f:
        rows = list(csv.DictReader(f))
    assert len(rows) == 270
    assert {row["speaker"] for row in rows} == {f"digits-{i}" for i in range(1, 7)}
    assert float(rows[0]["digit_0"]) == pytest.approx(0.204)
    with (output / "Width-summary.csv").open() as f:
        summary = list(csv.DictReader(f))
    assert len(summary) == 9
    first = summary[0]
    assert (first["inputs"], first["outputs"]) == ("32", "4")
    assert float(first["unseen"]) == pytest.approx(0.349)
    assert float(first["familiar"]) == pytest.approx(0.399)
    assert float(first["worst_speaker"]) == pytest.approx(0.224)
    assert float(first["best_speaker"]) == pytest.approx(0.474)
    assert float(first["seed_min"]) == pytest.approx(0.329)
    assert float(first["seed_max"]) == pytest.approx(0.369)


@pytest.mark.parametrize("problem", ["missing", "duplicate", "extra_speaker", "nan", "invalid", "mismatch"])
def test_bad_sweep_rejected_before_output(tmp_path, problem):
    source, output = tmp_path / "inputs", tmp_path / "output"
    make_inputs(source)
    target = source / "0-32-4-0.json"
    if problem == "missing":
        target.unlink()
    elif problem == "duplicate":
        (source / "duplicate.json").write_text(target.read_text())
    else:
        record = json.loads(target.read_text())
        if problem == "extra_speaker":
            record["held"] = "another"
        elif problem == "nan":
            record["scores"]["unseen"] = float("nan")
        elif problem == "invalid":
            record["scores"]["digits"][3] = 1.1
        elif problem == "mismatch":
            record["scores"]["unseen"] += 0.1
        target.write_text(json.dumps(record))
    with pytest.raises(ValueError):
        export(source, output)
    assert not output.exists()
