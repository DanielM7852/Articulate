import numpy as np
import pytest

import natural_correlations as natural
from correlation_matching import compare, match


def test_observations_lock_to_cached_centers_and_skip_unvoiced(monkeypatch):
    t = np.arange(40) * 0.005
    hz = np.where((t >= 0.02) & (t <= 0.16), 128.0, 0.0)
    monkeypatch.setattr(natural, "pitch_track", lambda x: (t, hz))
    x = np.full(3200, 0.25)
    frames = np.arange(9)[:, None]
    sec = (np.arange(9) * 320 + 199.5) / 16000
    a, y, window, z = natural.observations(x, sec, frames)
    np.testing.assert_array_equal(y[:, 0], np.arange(1, 8))
    np.testing.assert_array_equal(a, np.tile([84, 0], (7, 1)))
    np.testing.assert_allclose(window, [[84, 0]])
    assert z.item() == pytest.approx(3.5)
    hz[:] = 0
    assert "fewer" in natural.observations(x, sec, frames)


def test_match_candidate_order_and_tie_credit():
    refs = np.tile(np.arange(10), 5)
    queries = np.repeat(np.arange(10), 5)
    paths = np.r_[refs, queries][:, None]
    full = match(paths, [1] * 100)
    np.testing.assert_array_equal(full.argmin(-1), np.broadcast_to(np.arange(10)[:, None, None], (10, 5, 5)))
    result = compare(full, np.zeros_like(full))
    assert result["full"] == 1 and result["changed"] == 250
    assert result["masked"] == pytest.approx(0.1)


def test_joint_null_controls_across_correlated_columns():
    from correlation_stats import exact_signflip

    # Each column favours a different speaker sign pattern.
    r = np.array([[1, 1], [1, 1], [1, -1]], float)
    raw, adj = exact_signflip(r)
    assert raw[0] == 0.25
    assert adj[0] == 0.5
    assert adj[1] == 1
