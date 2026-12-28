import numpy as np
import pytest

from fricatives import acoustic as ac
from tests.synth import SR, band_noise, silence, vowel_like


def test_frame_timing_is_trailing_25ms_every_10ms():
    f = ac.extract(silence(0.1))
    assert f["t"][0] == pytest.approx(0.025)
    assert np.allclose(np.diff(f["t"]), 0.010)
    assert f["t"][-1] <= 0.1 + 1e-9
    assert len(ac.extract(silence(0.02))["t"]) == 0  # shorter than one window: no frames, no crash


def test_centroid_tracks_where_the_hiss_energy_is():
    hi = ac.extract(band_noise(5000, 7800, 0.3))
    lo = ac.extract(band_noise(2200, 3800, 0.3))
    assert 5500 < np.median(hi["centroid"]) < 7200
    assert 2500 < np.median(lo["centroid"]) < 3700
    assert np.median(hi["hf_frac"]) > 0.9 > 0.1 > np.median(lo["hf_frac"])


def test_silence_and_vowels_are_unknown_hiss_is_known():
    g = ac.Gate()
    for x, want in [(silence(0.2), False), (vowel_like(0.2), False), (band_noise(3000, 7000, 0.2), True)]:
        f = ac.extract(x)
        known = g.known(f["level_db"], f["fric_frac"])
        assert known.all() == want and known.any() == want


def test_silence_has_finite_features():
    f = ac.extract(silence(0.2))
    for k in ac.FEATURES:
        assert np.isfinite(f[k]).all(), k


def test_no_lookahead_changing_future_audio_leaves_past_frames_unchanged():
    a = band_noise(3000, 7000, 0.5, seed=1)
    b = a.copy()
    b[int(0.3 * SR):] = band_noise(1000, 2000, 0.2, seed=2)
    fa, fb = ac.extract(a), ac.extract(b)
    past = fa["t"] <= 0.3
    for k in ac.FEATURES:
        assert np.array_equal(fa[k][past], fb[k][past]), k
    assert not np.allclose(fa["centroid"][~past], fb["centroid"][~past])


@pytest.mark.parametrize("chunk", [1, 37, 160, 800, 4096])
def test_streaming_equals_batch_for_any_chunk_size(chunk):
    x = band_noise(2000, 7000, 0.4, seed=3)
    batch = ac.extract(x)
    st = ac.AcousticStream()
    parts = [st.push(x[i : i + chunk]) for i in range(0, len(x), chunk)]
    stream = {k: np.concatenate([p[k] for p in parts]) for k in batch}
    for k in batch:
        assert np.allclose(stream[k], batch[k]), k


def test_position_maps_anchors_to_0_and_1_and_clips():
    a = ac.Anchors(c_s=6000, c_sh=4000)
    assert np.allclose(a.position(np.array([6000, 4000, 5000, 9000, 1000])), [0, 1, 0.5, 0, 1])


def test_ema_restarts_after_unknown_and_is_causal():
    v = np.array([0.0, 1.0, 1.0, 5.0, 0.0, 0.0])
    ok = np.array([True, True, True, False, True, True])
    y = ac.ema(v, ok, alpha=0.5)
    assert np.allclose(y[:3], [0.0, 0.5, 0.75]) and np.isnan(y[3]) and np.allclose(y[4:], [0.0, 0.0])
