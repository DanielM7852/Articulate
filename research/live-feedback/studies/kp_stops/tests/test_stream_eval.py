"""Scoring logic of 05_stream_eval.py: mark grouping, mark-to-stop matching, threshold choice, router commit time."""
import importlib.util
import sys
from pathlib import Path

import numpy as np
import pytest

import kplib as K

_path = Path(__file__).parents[1] / "scripts" / "05_stream_eval.py"
_spec = importlib.util.spec_from_file_location("stream_eval", _path)
S = importlib.util.module_from_spec(_spec)
_spec.loader.exec_module(S)


@pytest.mark.parametrize("theta", [0.2, 0.5, 0.8, 0.97])
def test_fast_marks_equal_kplib_events_clip_by_clip(theta):
    r = np.random.default_rng(3)
    lens = [1, 40, 700, 13, 900]
    ps = []
    for n in lens:
        z = np.repeat(r.standard_normal((n // 4 + 1, 4)) * 3, 4, axis=0)[:n] + r.standard_normal((n, 4))
        ps.append(np.exp(z) / np.exp(z).sum(1, keepdims=True))
    d0 = np.r_[0, np.cumsum(lens)[:-1]]
    m = S.marks(np.concatenate(ps), S.clip_of_rows(np.array(lens)), theta)
    want = [(d0[i] + a, c, d0[i] + b, f) for i, p in enumerate(ps) for a, c, b, f in K.events(p, theta)]
    assert list(zip(m["on"], m["cls"], m["off"], m["flip"])) == want


def test_a_mark_is_not_joined_across_clips():
    p = np.tile([0.9, 0.05, 0.03, 0.02], (6, 1))
    m = S.marks(p, S.clip_of_rows(np.array([3, 3])), 0.5)
    assert list(m["on"]) == [0, 3]


def test_matching_window_is_40ms_before_start_to_100ms_after_end():
    start, end = np.array([1.0, 2.0]), np.array([1.1, 2.1])
    assert list(S.match(np.array([0.96, 2.20]), start, end)) == [0, 1]
    assert list(S.match(np.array([0.95, 2.21]), start, end)) == [-1, -1]


def test_each_stop_takes_its_first_mark_and_a_mark_is_used_once():
    assert list(S.match(np.array([1.0, 1.05]), np.array([1.0]), np.array([1.1]))) == [0]
    # one mark inside both windows: the earlier stop gets it
    assert list(S.match(np.array([1.12]), np.array([1.0, 1.13]), np.array([1.1, 1.2]))) == [0, -1]
    assert list(S.match(np.array([1.00, 1.12]), np.array([1.0, 1.13]), np.array([1.1, 1.2]))) == [0, 1]


def test_theta_is_the_lowest_one_above_which_the_budget_always_holds():
    grid = np.array([0.1, 0.3, 0.5, 0.7, 0.9])
    ff = {0.1: 1.0, 0.3: 9.0, 0.5: 3.0, 0.7: 2.0, 0.9: 0.0}      # 0.1 is low only because marks merge
    assert S.pick_theta(ff.__getitem__, grid, 3.0) == 0.5


def test_theta_when_nothing_meets_the_budget_is_the_top_of_the_grid():
    assert S.pick_theta(lambda t: 10.0, np.array([0.5, 0.9]), 3.0) == 0.9


def test_score_counts_a_third_letter_as_wrong_and_no_answer_as_abstain():
    lab = np.array(["k", "k", "p", "p", "t"])
    ans = np.array(["k", "t", "", "p", "t"])
    r = S.score(lab, ans, "k_vs_p")
    assert r["n"] == 4 and r["coverage"] == 0.75
    assert r["accuracy"] == pytest.approx(2 / 3) and r["wrong_per_100"] == 25.0
    assert r["bal_accuracy"] == pytest.approx((0.5 + 1.0) / 2)


def test_commit_time_matches_the_real_stream_session():
    """Drive Articulate's StreamSession (read only) with a fake recognizer and compare the commit decode."""
    src = K.ROOT.parents[1] / "services" / "phones" / "src"
    if not src.exists():
        pytest.skip("services/phones is missing")
    sys.dont_write_bytecode = True
    sys.path.insert(0, str(src))
    from phones.config import Settings
    from phones.ctc import Phone
    from phones.stream import StreamSession
    for end_ms in (120.0, 200.0, 660.0, 1234.0, 1700.0):
        s = StreamSession(Settings())
        got = None
        for _ in range(100):
            s.push_pcm16((np.ones(800) * 8000).astype("<i2").tobytes())
            out = s.step(lambda w, t0, e=end_ms: [Phone("k", e - 40, e, 1.0)] if s.stream_ms >= e else [])
            if out and out["committed"]:
                got = out["windowEndMs"] / 1000
                break
        assert got == pytest.approx(S.commit_window_end(end_ms / 1000))


def test_latency_parts_add_up_to_the_total():
    p = S.latency_parts(on=np.array([1.13]), start=np.array([1.0]), release=np.array([1.064]), chunk=0.05,
                        compute_s=0.001)
    assert p["total"][0] == pytest.approx(151.0)
    parts = ("to_release", "window_lag", "evidence", "chunk_wait", "compute")
    assert sum(p[k][0] for k in parts) == pytest.approx(151.0)
    assert p["window_lag"][0] == pytest.approx(6.0) and p["evidence"][0] == pytest.approx(60.0)
