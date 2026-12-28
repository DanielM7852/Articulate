from itertools import product

import numpy as np
import pytest

from many_score import evaluate
from speaker_folds import digit_batches, digit_split, within_voice


def test_speaker_rotation_and_query_roles():
    rows = [dict(speaker=s, digit=d, take=t) for s, d, t in product(range(6), range(10), range(11))]
    for held in range(6):
        training, test = digit_split(rows[::-1], held)
        assert len(training) == 250 and len(test) == 350
        assert all(r["speaker"] != held for r in training + test[:300])
        assert all(r["speaker"] == held for r in test[300:])
        assert {r["take"] for r in training} == set(range(5, 10))
        assert {r["take"] for r in test[:50]} == {10}
        assert {r["take"] for r in test[50:]} == set(range(5))
        assert [r["digit"] for r in test[:50]] == list(range(10)) * 5
        assert [r["digit"] for r in test[50:]] == [i for i in range(10) for _ in range(5)] * 6
        for batch in digit_batches(42, 10):
            assert len(batch) == 16
            for triple in batch:
                x, a, b = (training[i] for i in triple)
                assert x["speaker"] != a["speaker"] == b["speaker"]
                assert x["digit"] == a["digit"] != b["digit"]
    with pytest.raises(ValueError):
        digit_split(rows[:-1], 0)


def test_one_voice_training():
    prompts = ["ban", "lan", "puk", "tuk", "tup"]
    for batch in within_voice(3, 12, prompts):
        assert len(batch) == 16
        for idx, (x, a, b) in enumerate(batch):
            assert x != a and x // 3 == a // 3 != b // 3
            assert x // 15 == a // 15 == b // 15 == idx // 8
            if idx % 2:
                assert prompts[(x // 3) % 5][1:] == prompts[(b // 3) % 5][1:]


def test_scoring_only_the_held_out_query_direction():
    # Speaker 0 says the two syllables at 0 and 10, speaker 1 at 0 and 2.
    paths = [np.array([[v]], dtype=float) for v in (0, 10, 0, 10, 0, 2, 0, 2)]
    first = evaluate(paths, ["ban", "lan"], query_speakers=(0,))
    second = evaluate(paths, ["ban", "lan"], query_speakers=(1,))
    assert first["accuracy"] == 1 and first["pair_error"] == 0
    assert second["accuracy"] == second["pair_error"] == 0.5
