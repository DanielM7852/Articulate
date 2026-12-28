"""Causality: a decision at time T may use only samples before T."""
import numpy as np
import kplib as K

SR = 16000


def clip(seed=0, n=2 * SR):
    r = np.random.default_rng(seed)
    return 0.1 * r.standard_normal(n) * np.abs(np.sin(np.arange(n) / 1500))


def test_changing_the_future_changes_nothing_in_the_past():
    x = clip()
    y = x.copy()
    T = 100                                  # decision number 100 = 1.00 s
    y[T * K.HOP:] = 0.5 * np.random.default_rng(9).standard_normal(len(x) - T * K.HOP)
    a, b = K.features(x), K.features(y)
    d = np.arange(12, T + 1)
    assert np.array_equal(K.patches(a["rel"], d), K.patches(b["rel"], d))
    for k in ("level", "ref", "periodicity"):
        assert np.array_equal(a[k][:T + 1], b[k][:T + 1])
    # and the test has teeth: the very next decision does move
    assert not np.array_equal(K.patches(a["rel"], [T + 1]), K.patches(b["rel"], [T + 1]))


def test_streaming_in_any_chunk_size_equals_batch():
    x = clip(1)
    F = K.features(x)
    d = np.arange(1, len(F["level"]))
    want = K.patches(F["rel"], d)
    for chunk in (160, 800, 333):
        s = K.Stream()
        got = [r for i in range(0, len(x), chunk) for r in s.push(x[i:i + chunk])]
        assert [g[0] for g in got] == list(d)
        assert np.allclose(np.stack([g[1] for g in got]), want, atol=1e-3)
        assert np.allclose([g[2] for g in got], F["periodicity"][1:], atol=1e-6)


def test_release_anchored_window_stops_at_the_look_ahead():
    x = clip(2)
    y = x.copy()
    rel, L = 0.8, 0.03
    y[int((rel + L) * SR):] = 0
    assert np.array_equal(K.anchored_patch(x, rel, L), K.anchored_patch(y, rel, L))
    y[int((rel + L) * SR) - 40:] = 0
    assert not np.array_equal(K.anchored_patch(x, rel, L), K.anchored_patch(y, rel, L))


def test_first_commit_cannot_be_revised_by_later_frames():
    p = np.zeros((60, 4)); p[:, 3] = 1
    p[20:26] = [0.9, 0.05, 0.03, 0.02]
    early = K.events(p[:22], 0.8)
    late = K.events(p, 0.8)
    assert early[0][:2] == late[0][:2] == (20, 0)


def test_chunk_arrival_waits_for_the_whole_chunk():
    assert K.arrival(0.110, 0.050) == 0.150
    assert K.arrival(0.150, 0.050) == 0.150
    assert K.arrival(0.110, 0.010) == 0.110
