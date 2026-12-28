import numpy as np
import pytest
import abx


def data(values, repeats=1):
    rows, feats = [], {}
    for speaker, (a, b) in values.items():
        for label, value in [("a", a), ("b", b)]:
            for i in range(repeats):
                key = f"{speaker}{label}{i}"
                rows.append(dict(id=key, speaker=speaker, consonant=label, vowel="v"))
                feats[key] = np.array([[value, value * 2], [value, value * 2]])
    return rows, feats


def test_dtw_paths():
    assert abx.dtw([[0], [0]], [[1]]) == 1
    assert abx.dtw([[0], [1]], [[0], [1]]) == 0
    with pytest.raises(ValueError):
        abx.dtw([], [[1]])


def test_count_correct_and_ties():
    r, f = data({"s1": (0, 2), "s2": (0, 2), "s3": (0, 2)}, 2)
    out = abx.evaluate(r, f, (1,))
    assert len(out) == 6
    assert all(x["trials"] == 32 and x["errors"] == 0 for x in out)
    r, f = data({"s1": (0, 0), "s2": (0, 0)})
    assert all(x["error_rate"] == 0.5 for x in abx.evaluate(r, f, ()))


def test_opposite_labels_and_training_only(monkeypatch):
    r, f = data({"s1": (0, 2), "s2": (2, 0)})
    assert all(x["error_rate"] == 1 for x in abx.evaluate(r, f, ()))
    original = abx.PCA.fit
    seen = []

    def fit(self, x):
        seen.append(x.copy())
        return original(self, x)

    monkeypatch.setattr(abx.PCA, "fit", fit)
    abx.evaluate(r, f, (1,))
    assert len(seen) == 2 and all(len(x) == 4 for x in seen)


def test_invalid():
    r, f = data({"s1": (0, 2), "s2": (0, 2)})
    with pytest.raises(ValueError):
        abx.evaluate(r + [r[0]], f)
    with pytest.raises(ValueError):
        abx.evaluate(r, {}, ())
    with pytest.raises(ValueError):
        abx.evaluate(r, f, (3,))
