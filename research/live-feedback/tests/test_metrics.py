import numpy as np
import pytest

from fricatives import metrics as m


def test_confusion_and_macro_f1_count_none_as_a_miss():
    true = ["s", "s", "sh", "sh"]
    pred = ["s", "none", "sh", "s"]
    c = m.confusion(true, pred)
    assert c["s"] == {"s": 1, "sh": 0, "none": 1} and c["sh"] == {"s": 1, "sh": 1, "none": 0}
    # s: P=1/2 R=1/2 F=.5 ; sh: P=1 R=1/2 F=2/3
    assert m.macro_f1(true, pred) == pytest.approx((0.5 + 2 / 3) / 2)
    assert m.macro_f1(["s", "sh"], ["s", "sh"]) == 1.0


def test_jitter_ignores_gaps_and_flip_rate_ignores_undecided():
    assert m.jitter(np.array([0.5, 0.5, 0.5, np.nan, 0.5])) == 0.0
    assert m.jitter(np.array([0.0, 1.0, 0.0, 1.0])) == pytest.approx(np.std([1, -1, 1]))
    assert m.flip_rate(np.array(["s", "s", "", "sh", "s"])) == pytest.approx(1 / 2)


def test_glide_direction_sign_and_size():
    t = np.linspace(0, 1, 50)
    up = m.glide_direction(t, t.copy())
    down = m.glide_direction(t, 1 - t)
    assert up["rho"] == pytest.approx(1) and up["delta"] > 0.7
    assert down["rho"] == pytest.approx(-1) and down["delta"] < -0.7
    assert np.isnan(m.glide_direction(t, np.full(50, np.nan))["rho"])


def test_onset_delay_needs_a_held_correct_answer():
    ta = np.array([0.10, 0.11, 0.12, 0.13, 0.14])
    d = np.array(["sh", "s", "sh", "s", "s"])
    assert m.onset_delay(ta, d, "s", start_s=0.10, hold=2) == pytest.approx(0.04)
    assert np.isnan(m.onset_delay(ta, d, "sh", start_s=0.10, hold=2))


def test_runs_debounce():
    mask = np.array([1, 0, 1, 1, 1, 0, 1, 1], bool)
    assert m.runs(mask, 3) == [(2, 5)]
    assert m.runs(mask, 2) == [(2, 5), (6, 8)]
