"""Closure-gap and voicing rules (scripts/06_gap_voicing.py): the pieces that could be quietly wrong."""
import importlib.util
from pathlib import Path

import numpy as np
import pytest

import kplib as K

_p = Path(__file__).resolve().parents[1] / "scripts" / "06_gap_voicing.py"
_s = importlib.util.spec_from_file_location("gap_voicing", _p)
G = importlib.util.module_from_spec(_s)
_s.loader.exec_module(G)


def test_gap_fires_on_the_nth_quiet_hop_once():
    drop = np.array([0, 30, 30, 30, 30, 0, 0, 0, 0], float)
    fire, state = G.gap_fires(drop, np.array([0]), D=20, n=3)
    assert list(fire) == [3]
    assert list(np.where(state)[0]) == [3, 4, 5, 6]      # on until the 3rd loud hop


def test_short_blip_does_not_rearm_but_three_loud_hops_do():
    drop = np.array([30, 30, 0, 0, 30, 30, 0, 0, 0, 30, 30], float)
    fire, _ = G.gap_fires(drop, np.array([0]), D=20, n=2)
    assert list(fire) == [1, 10]


def test_each_clip_starts_fresh():
    drop = np.array([30, 30, 30, 30], float)
    fire, _ = G.gap_fires(drop, np.array([0, 2]), D=20, n=2)
    assert list(fire) == [1, 3]
    fire, _ = G.gap_fires(drop, np.array([0, 2]), D=20, n=3)
    assert list(fire) == []                             # a run does not carry across clips


def test_gap_fires_are_causal():
    r = np.random.default_rng(0)
    a = r.uniform(0, 40, 500)
    b = a.copy()
    b[300:] = r.uniform(0, 40, 200)
    fa, sa = G.gap_fires(a, np.array([0]), 20, 2)
    fb, sb = G.gap_fires(b, np.array([0]), 20, 2)
    assert np.array_equal(fa[fa < 300], fb[fb < 300]) and np.array_equal(sa[:300], sb[:300])


def test_match_takes_the_first_fire_from_40ms_before_start_to_the_end():
    fire_t = np.array([0.95, 1.02, 1.05])
    assert G.first_fire(fire_t, 1.00, 1.10) == pytest.approx(1.02)
    assert G.first_fire(fire_t, 0.98, 1.10) == pytest.approx(0.95)
    assert np.isnan(G.first_fire(fire_t, 2.0, 2.1))


def test_decision_at_uses_only_audio_before_the_requested_time():
    assert G.decision_at(np.array([1.000, 1.0049]), 0.020).tolist() == [102, 102]
    assert (G.decision_at(np.array([0.66825]), 0.030) * K.HOP / K.SR <= 0.69825).all()


def test_best_threshold_separates():
    x = np.array([0.1, 0.2, 0.3, 0.7, 0.8, 0.9])
    voiced = np.array([0, 0, 0, 1, 1, 1], bool)
    th = G.fit_threshold(x, voiced)
    assert 0.3 < th <= 0.7


def test_commit_time_is_first_decode_300ms_past_the_phone_end():
    assert G.commit_window_end(np.array([0.10]))[0] == pytest.approx(0.5)     # first decode at 500 ms
    assert G.commit_window_end(np.array([1.00]))[0] == pytest.approx(1.3)
    assert G.commit_window_end(np.array([1.02]))[0] == pytest.approx(1.4)


def test_voice_leaks_at_most_one_window_after_it_stops():
    t = np.arange(16000) / 16000
    x = 0.2 * np.sin(2 * np.pi * 150 * t)
    x[8000:] = 1e-4 * np.random.default_rng(0).standard_normal(8000)
    per = K.features(x)["periodicity"]
    assert per[50] > 0.9 and (per[53:] < 0.6).all()
