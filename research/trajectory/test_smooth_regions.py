import numpy as np
import pytest

from smooth_regions import acoustic, ema, measure, regions, thresholds


def mask(n, *, stable=True, voiced=True, events=()):
    ev = np.zeros(n, dtype=bool)
    ev[list(events)] = True
    return dict(stable=np.full(n, stable), voiced=np.full(n, voiced), event=ev)


def test_acoustic_alignment_silence_and_sine_voicing():
    assert len(acoustic(np.zeros(400 + 320 * 7))["change"]) == 8
    quiet = acoustic(np.zeros(400 + 320 * 7))
    assert not quiet["active"].any() and not quiet["voiced"].any()
    assert np.isnan(quiet["change"]).all()
    t = np.arange(400 + 320 * 9) / 16000
    tone = acoustic(np.sin(2 * np.pi * 200 * t))
    assert tone["active"].all() and tone["voiced"].all()
    assert np.nanmax(tone["change"]) < 1e-8
    with pytest.raises(ValueError):
        acoustic(np.zeros(399))
    with pytest.raises(ValueError):
        thresholds([quiet])


def test_training_quantiles_and_region_rules():
    values = np.array([np.nan, 0.1, 0.2, 0.3, 0.4, 0.5, 0.6, 0.7, 0.8, 0.9])
    obs = dict(change=values, active=np.ones(10, bool), voiced=np.ones(10, bool))
    assert thresholds([obs]) == pytest.approx((0.42, 0.82))
    n = 37
    changes = np.full(n, 0.1)
    changes[0] = np.nan
    changes[12], changes[16], changes[28] = 0.9, 0.8, 1.0
    obs = dict(change=changes, active=np.ones(n, bool), voiced=np.ones(n, bool))
    result = regions(obs, (0.2, 0.7))
    assert np.flatnonzero(result["event"]).tolist() == [12, 28]
    assert not result["stable"][10:19].any()
    assert all(
        len(run) >= 5
        for run in np.split(
            np.flatnonzero(result["stable"]), np.where(np.diff(np.flatnonzero(result["stable"])) > 1)[0] + 1
        )
    )
    assert np.diff(np.flatnonzero(result["event"])).min() > 8


def test_constant_ramp_noise_step_and_filter():
    n = 20
    raw = np.zeros((n, 8))
    constant = np.zeros((n, 3))
    regions1 = mask(n, events=[10])
    zero = measure([raw], [constant], [regions1])
    assert zero["hold_frames"] == n - 2 and zero["jitter"] == 0
    assert zero["latent_jitter"] == zero["whole_jitter"] == 0
    assert zero["movement"] == zero["height_range"] == 0
    assert zero["voiced_jitter"] == 0 and zero["unvoiced_jitter"] is None
    ramp = np.repeat(np.arange(n)[:, None], 3, axis=1).astype(float)
    assert measure([raw], [ramp], [regions1])["jitter"] == 0
    noise = constant.copy()
    noise[:, 0] = (-1.0) ** np.arange(n)
    assert measure([raw], [noise], [regions1])["jitter"] > 0
    step = constant.copy()
    step[10:] = 1
    metric = measure([raw], [step], [regions1])
    assert metric["movement"] == pytest.approx(np.sqrt(3))
    assert metric["delay_ms"] == 0
    filtered = ema(step)
    assert filtered[9, 0] == 0 and filtered[10, 0] == 0.5 and filtered[11, 0] == 0.75


def test_pool_voicing_sparse_clips_and_reject_padding():
    n = 10
    raw = np.zeros((n, 8))
    display = np.zeros((n, 3))
    display[:, 0] = (-1) ** np.arange(n)
    voiced = mask(n, voiced=True)
    unvoiced = mask(n, voiced=False)
    result = measure([raw, raw], [display, display], [voiced, unvoiced])
    assert result["hold_clips"] == 2 and result["hold_frames"] == 16
    assert result["voiced_jitter"] == result["unvoiced_jitter"] == 4
    sparse = measure([raw], [display], [mask(n, stable=False)])
    assert sparse["hold_clips"] == sparse["hold_frames"] == sparse["events"] == 0
    assert sparse["jitter"] is None and sparse["movement"] is None and sparse["delay_ms"] is None
    assert measure([], [], [])["height_range"] is None
    with pytest.raises(ValueError, match="Mask lengths"):
        measure([raw], [display], [mask(n + 1)])
    with pytest.raises(ValueError):
        measure([raw], [display[:-1]], [voiced])


def test_suppressed_peak_still_dominates_its_local_neighborhood():
    signal = np.zeros(18)
    signal[[1, 7, 10]] = [1, 0.9, 0.8]
    obs = dict(change=signal, active=np.ones(18, bool), voiced=np.ones(18, bool))
    flags = regions(obs, (0.2, 0.7))
    assert np.flatnonzero(flags["event"]).tolist() == [1]
    assert not flags["stable"][8:13].any()
