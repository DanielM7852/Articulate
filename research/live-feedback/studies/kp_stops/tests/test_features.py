"""Feature extraction: known signals must give known answers."""
import numpy as np
import kplib as K

SR = 16000


def tone(f, dur=0.5, amp=0.1):
    return amp * np.sin(2 * np.pi * f * np.arange(int(SR * dur)) / SR)


def test_a_tone_lights_up_the_mel_band_that_contains_it():
    for f in (500, 1500, 4000):
        M = K.mel_db(tone(f))
        lo, hi = K.MEL_EDGES[M[50].argmax()], K.MEL_EDGES[M[50].argmax() + 2]
        assert lo <= f <= hi


def test_gain_change_does_not_change_the_patch():
    # A microphone turned up 12 dB must not change what the classifier sees.
    rng = np.random.default_rng(0)
    x = 0.05 * rng.standard_normal(SR) * (1 + np.sin(np.arange(SR) / 900))
    a, b = K.features(x), K.features(4 * x)
    P, Q = K.patches(a["rel"], [60, 90]), K.patches(b["rel"], [60, 90])
    assert np.allclose(P, Q, atol=0.02)


def synthetic_stop(release_s=0.30, burst_hz=(1000, 7000)):
    """vowel-like buzz 0-0.2 s, silence, noise burst at release_s, buzz again 40 ms later."""
    rng = np.random.default_rng(1)
    x = 1e-4 * rng.standard_normal(int(0.6 * SR))
    t = np.arange(len(x)) / SR
    buzz = 0.1 * sum(np.sin(2 * np.pi * 120 * h * t) / h for h in range(1, 6))
    x += buzz * ((t < 0.2) | (t > release_s + 0.04))
    b = (t >= release_s) & (t < release_s + 0.03)
    x[b] += 0.05 * rng.standard_normal(b.sum())
    return x


def test_release_time_is_found_within_5_ms_on_a_known_burst():
    for r in (0.26, 0.30, 0.337):
        got = K.find_release(synthetic_stop(r), 0.2, r + 0.05)
        assert got is not None and abs(got - r) <= 0.005


def test_no_release_is_reported_when_the_closure_is_silent():
    x = synthetic_stop(0.30)
    x[int(0.2 * SR):] = 1e-4 * np.random.default_rng(2).standard_normal(len(x) - int(0.2 * SR))
    assert K.find_release(x, 0.2, 0.35) is None


def test_periodicity_separates_buzz_from_noise():
    F = K.features(np.concatenate([tone(120, 0.4), 0.05 * np.random.default_rng(3).standard_normal(6400)]))
    per = F["periodicity"]
    assert np.median(per[10:30]) > 0.9 and np.median(per[50:70]) < 0.5
