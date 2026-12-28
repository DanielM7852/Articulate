import numpy as np
import pytest

from digit_score import evaluate


def test_exact_matches_and_ties():
    references = [np.full((1, 2), digit) for _ in range(5) for digit in range(10)]
    queries = [np.full((1 + take % 2, 2), digit) for _ in range(6) for digit in range(10) for take in range(5)]
    result = evaluate(references + queries)
    assert result == dict(unseen=1.0, familiar=1.0, digits=[1.0] * 10)
    ties = evaluate([np.zeros((1, 1)) for _ in range(350)])
    assert ties["unseen"] == pytest.approx(0.1)
    assert ties["familiar"] == pytest.approx(0.1)
    assert ties["digits"] == pytest.approx([0.1] * 10)


def test_speaker_exclusion_and_role_separation():
    # Each training speaker has an offset, so its own reference would always
    # give a correct answer. The independent scalar calculation excludes it.
    references = [np.array([[digit + 2 * speaker]], dtype=float) for speaker in range(5) for digit in range(10)]
    queries = [
        np.array([[digit + 2 * speaker if speaker < 5 else digit]], dtype=float)
        for speaker in range(6) for digit in range(10) for _ in range(5)
    ]
    expected = np.zeros((6, 10, 5, 5))
    for speaker in range(6):
        for digit in range(10):
            query = digit + 2 * speaker if speaker < 5 else digit
            for ref in range(5):
                distances = np.abs(np.arange(10) + 2 * ref - query)
                tied = distances == distances.min()
                expected[speaker, digit, :, ref] = tied[digit] / tied.sum()
    result = evaluate(references + queries)
    familiar = [expected[s, :, :, ref].mean() for s in range(5) for ref in range(5) if s != ref]
    assert result["familiar"] == pytest.approx(np.mean(familiar))
    assert result["familiar"] < 1
    assert result["unseen"] == pytest.approx(expected[5].mean())
    assert result["digits"] == pytest.approx(expected[5].mean(axis=(1, 2)))


@pytest.mark.parametrize("bad", [
    [],
    [np.ones((1, 2))] * 349 + [np.ones((1, 3))],
    [np.ones((1, 2))] * 349 + [np.ones((0, 2))],
    [np.ones((1, 2))] * 349 + [np.array([[np.nan, 0]])],
    [np.ones((1, 2))] * 349 + [np.array([[1j, 0]])],
])
def test_rejects_invalid_input(bad):
    with pytest.raises(ValueError):
        evaluate(bad)
