from itertools import product
import json

import pytest

from pilot import write
import width_sweep
from speaker_folds import fold_inputs


def test_uses_only_unseen_cvc_queries_and_familiar_training(tmp_path, monkeypatch):
    import speaker_folds

    monkeypatch.setattr(speaker_folds, "DATA", tmp_path)
    rows = [
        dict(speaker=s, speed=v, prompt=p, repetition=t, id=f"{s}-{v}-{p}-{t}", samples_sha256=i)
        for i, (s, v, p, t) in enumerate(
            product(("female", "male"), ("fast", "slow"), ("puk", "tuk"), range(1, 5))
        )
    ]
    labels, train, test = speaker_folds.split(rows)
    write(tmp_path / "cvc/manifest.json", rows)
    write(
        tmp_path / "many/split.json", dict(train=[r["id"] for r in train], validation=[r["id"] for r in test])
    )
    for i, held in enumerate(("female", "male")):
        _, _, fit, evaluate, sample, score = fold_inputs("cvc", held)
        assert {r["speaker"] for r in fit} == ({"female", "male"} - {held})
        assert score.keywords["query_speakers"] == (i,)
        assert sample.keywords["prompts"] == labels
        assert all(r["repetition"] < 4 for r in fit)
        assert all(r["repetition"] == 4 for r in evaluate)
    bad = json.loads((tmp_path / "many/split.json").read_text())
    bad["validation"].reverse()
    write(tmp_path / "many/split.json", bad)
    with pytest.raises(ValueError, match="Mismatch"):
        fold_inputs("cvc", "male")


def test_width_sweep_rejects_wrong_recordings(tmp_path, monkeypatch):
    monkeypatch.setattr(width_sweep, "DATA", tmp_path)
    fake = (tmp_path, {}, [{"id": "wrong"}], [], None, None)
    monkeypatch.setattr(width_sweep, "fold_inputs", lambda *args: fake)
    write(tmp_path / "speaker-folds/cvc/male.json", dict(held="male", train=["expected"], evaluation=[]))
    with pytest.raises(ValueError, match="Fold differs"):
        width_sweep.one_fold("male", "cvc")
