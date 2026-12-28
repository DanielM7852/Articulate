import numpy as np
import pytest

import feature_probe as p


def test_region_and_gains(monkeypatch):
    x = np.sin(2 * np.pi * 200 * np.arange(8000) / p.RATE) * 0.2
    monkeypatch.setattr(
        p, "pitch_track", lambda x: (np.arange(100) * 0.005, np.r_[np.zeros(20), np.ones(80) * 200])
    )
    monkeypatch.setattr(p, "resynthesize", lambda x, step: x.copy())
    first, start = p.locate(x)
    assert start == pytest.approx(0.0025 + 0.02 * first)
    y = {(factor, step): samples for factor, step, samples in p.variants(x, start)}
    assert len(y) == 21
    a = round(start * p.RATE)
    for step in p.STEPS:
        gain = 10 ** (3 * step / 20)
        np.testing.assert_allclose(y["global", step], x * gain, atol=1e-7)
        np.testing.assert_allclose(y["local", step][a : a + 1280], x[a : a + 1280] * gain, atol=1e-7)
        np.testing.assert_allclose(y["local", step][: a - 320], x[: a - 320], atol=1e-7)
        np.testing.assert_allclose(y["local", step][a + 1600 :], x[a + 1600 :], atol=1e-7)
        assert p.rms(y["pitch", step]) == pytest.approx(p.rms(x))
    assert np.array_equal(y["local", 0], y["global", 0])


def test_match_preserves_global_and_restores_local_level():
    x = np.random.default_rng(9).normal(size=6400) * 0.05
    a = 1600
    target = p.rms(x[a : a + 1280]) / p.rms(x)
    y = x.copy()
    y[a : a + 1280] *= 1.25
    z = p.match_level(y, a / p.RATE, target)
    assert p.rms(z) == pytest.approx(p.rms(y))
    assert p.rms(z[a : a + 1280]) / p.rms(z) == pytest.approx(target)


def test_axes_use_measurements_and_per_sweep_baseline():
    hz = np.tile(100 * 2.0 ** (p.STEPS * 0.9 / 12), 3)
    db = np.repeat([-30.0, -20.0, -40.0], 7) + np.tile(3 * p.STEPS, 3)
    x = p.axes({"clips": [dict(hz=hz, db=db)]})
    np.testing.assert_allclose(x[0, 0], 0.9 * p.STEPS)
    np.testing.assert_allclose(x[0, 1:], np.tile(p.STEPS * 3, (2, 1)))
