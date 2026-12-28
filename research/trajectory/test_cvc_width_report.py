import csv
from itertools import product
import json

import pytest

from cvc_width_report import export


def make_inputs(root):
    root.mkdir()
    for speaker, inputs, outputs, seed in product(("female", "male"), (32, 64, 1024), (4, 8, 16), range(5)):
        accuracy = 0.4 + (speaker == "male") * 0.1 + seed * 0.01 + outputs * 0.001
        error = 0.3 + seed * 0.01
        record = {
            "held": speaker,
            "inputs": inputs,
            "outputs": outputs,
            "seed": seed,
            "scores": {
                "accuracy": accuracy,
                "fast": accuracy + 0.1,
                "slow": accuracy - 0.1,
                "pair_error": error,
                "pairs": {f"pair-{i}": error for i in range(27)},
            },
        }
        (root / f"{speaker}-{inputs}-{outputs}-{seed}.json").write_text(json.dumps(record))


def test_complete_sweep_export(tmp_path):
    source, output = tmp_path / "input", tmp_path / "output"
    make_inputs(source)
    export(source, output)
    with (output / "CVC-width-runs.csv").open() as file:
        runs = list(csv.DictReader(file))
    with (output / "CVC-width-summary.csv").open() as file:
        summary = list(csv.DictReader(file))
    with (output / "CVC-width-pairs.csv").open() as file:
        pairs = list(csv.DictReader(file))
    assert len(runs) == 90
    assert len(summary) == 9
    assert len(pairs) == 243
    assert float(summary[0]["accuracy"]) == pytest.approx(0.474)
    assert float(summary[0]["female"]) == pytest.approx(0.424)
    assert float(summary[0]["male"]) == pytest.approx(0.524)
    assert float(summary[0]["pair_accuracy"]) == pytest.approx(0.68)
    assert float(summary[0]["seed_min"]) == pytest.approx(0.454)
    assert float(summary[0]["seed_max"]) == pytest.approx(0.494)
    assert float(pairs[0]["accuracy"]) == pytest.approx(0.68)


@pytest.mark.parametrize(
    "problem",
    [
        "missing",
        "duplicate",
        "extra_speaker",
        "nan",
        "invalid",
        "speed",
        "pair_mean",
        "pair_label",
        "pair_count",
        "bool",
    ],
)
def test_bad_sweep_rejected_before_output(tmp_path, problem):
    source, output = tmp_path / "input", tmp_path / "output"
    make_inputs(source)
    target = source / "female-32-4-0.json"
    if problem == "missing":
        target.unlink()
    elif problem == "duplicate":
        (source / "duplicate.json").write_text(target.read_text())
    else:
        record = json.loads(target.read_text())
        if problem == "extra_speaker":
            record["held"] = "unknown"
        elif problem == "nan":
            record["scores"]["accuracy"] = float("nan")
        elif problem == "invalid":
            record["scores"]["pairs"]["pair-3"] = 1.1
        elif problem == "speed":
            record["scores"]["fast"] += 0.1
        elif problem == "pair_mean":
            record["scores"]["pair_error"] += 0.1
        elif problem == "pair_label":
            record["scores"]["pairs"]["other"] = record["scores"]["pairs"].pop("pair-0")
        elif problem == "pair_count":
            record["scores"]["pairs"].pop("pair-0")
        elif problem == "bool":
            record["inputs"] = True
        target.write_text(json.dumps(record))
    with pytest.raises(ValueError):
        export(source, output)
    assert not output.exists()
