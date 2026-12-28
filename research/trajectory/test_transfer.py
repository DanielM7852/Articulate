import numpy as np
from transfer_frames import phones, select
from transfer_grade import calibrate, distances


def test_transcript_and_inventory():
    assert phones("A Z", {"a": ["AE"], "z": ["Z"]}) is not None
    assert phones("A B", {"a": ["AE"]}) is None
    rows = [[str(i), str(i % 2), i, [0]] for i in range(50)]
    assert select(rows) == select(rows[::-1])
    assert len(select(rows)) == 40


def test_rivals_exclude_other_families():
    x = np.eye(39)
    u = np.array([0, 15])
    q = x[u] + 2 * x[[15, 0]]
    sims = distances(x, np.arange(39), q, u)
    np.testing.assert_allclose(sims, 1 / np.sqrt(5))
    assert distances(x, np.arange(39), x[[1]], np.array([0]))[0, 1] == -1


def test_calibration_does_not_use_test_grades_or_other_test_rows():
    rng = np.random.default_rng(11)
    p = np.arange(390) % 39
    y = rng.uniform(0, 2, len(p))
    c = rng.random(len(p))
    train = np.arange(len(p)) < 300
    x = rng.normal(size=(len(p), 2))
    for linear, extra in [(True, None), (False, None), (False, x)]:
        ref = calibrate(p, c, y, train, linear, extra)
        y2 = y.copy()
        y2[~train] = -10
        c2 = c.copy()
        c2[-1] = 0
        assert np.all((ref >= 0) & (ref <= 2))
        np.testing.assert_allclose(ref[:-1], calibrate(p, c2, y2, train, linear, extra)[:-1])
