from itertools import product

import pytest

from many_words import batches, split


def test_balanced_split_and_batches():
    prompts = ["bis", "his", "puk", "tuk", "tup"]
    rows = [
        dict(speaker=s, speed=v, prompt=p, repetition=r, samples_sha256=f"{s}-{v}-{p}-{r}")
        for s, v, p, r in product(("female", "male"), ("fast", "slow"), prompts, range(1, 6))
    ]
    labels, training, validation = split(rows[::-1])
    assert labels == prompts
    assert len(training) == 60 and len(validation) == 20
    assert {r["repetition"] for r in training} == {1, 2, 3}
    assert {r["repetition"] for r in validation} == {4}
    assert [r["prompt"] for r in validation] == prompts * 4
    for batch in batches(0, 20, labels):
        assert len(batch) == 16
        for i, (a, b, c) in enumerate(batch):
            x, same, other = (training[k] for k in (a, b, c))
            assert x["speaker"] != same["speaker"] == other["speaker"]
            assert x["speed"] == same["speed"] == other["speed"]
            assert x["prompt"] == same["prompt"] != other["prompt"]
            if i % 2:
                assert x["prompt"][1:] == other["prompt"][1:]
    with pytest.raises(ValueError, match="four takes"):
        split(rows[2:])
    rows[3]["samples_sha256"] = rows[0]["samples_sha256"]
    with pytest.raises(ValueError, match="Duplicate"):
        split(rows)
