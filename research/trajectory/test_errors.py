import numpy as np
from errors import design, threshold, metric, paired_interval, fit_predict


def test_threshold_respects_ties_and_training_budget():
    y = np.array([2]*10 + [0])
    s = np.array([0, 0, 1, 2, 3, 4, 5, 6, 7, 8, -1])
    t = threshold(s, y, .1)
    assert (s[y == 2] < t).sum() <= 1
    assert metric(s, y, t)["zero_recall"] == 1


def test_design_and_paired_bootstrap():
    p = np.array([0, 1, 2, 3])
    x = design(p, np.full(4, .5), np.ones((4, 2)))
    assert x.shape == (4, 164)
    y = np.array([0, 2, 0, 2])
    scores = np.array([-1, 1, 0, 1])
    assert paired_interval(scores, scores, y, np.array([1, 1, 2, 2]), .5, .5) == [0, 0]


def test_all_methods_run_and_are_finite():
    rng = np.random.default_rng(7)
    x = rng.normal(size=(120, 5))
    y = np.tile([0., .5, 1., 1.5, 2., 2.], 20)
    for method in ("ridge", "weighted_ridge", "balanced", "focal", "ordinal", "ranking", "acceptable", "two_stage"):
        pred = fit_predict(method, x, y, x[:4])
        assert pred.shape == (4,)
        assert np.isfinite(pred).all()


def test_transfer_control_matches_original_calibration():
    from transfer_grade import calibrate
    rng = np.random.default_rng(70)
    p = rng.integers(39, size=100)
    c, d, y = rng.random(100), rng.random((100, 2)), 2 * rng.random(100)
    train = np.arange(100) < 75
    x = design(p, c, d)
    expected = calibrate(p, c, y, train, extra=d)
    np.testing.assert_allclose(fit_predict("transfer_raw", x[train], y[train], x[~train]), expected)
