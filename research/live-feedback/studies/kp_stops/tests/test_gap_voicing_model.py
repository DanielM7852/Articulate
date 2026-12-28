"""Trained closure and voicing models (scripts/08_gap_voicing_model.py): targets, inputs, thresholds."""
import importlib.util
from pathlib import Path

import numpy as np
import pandas as pd

import kplib as K

_p = Path(__file__).resolve().parents[1] / "scripts" / "08_gap_voicing_model.py"
_s = importlib.util.spec_from_file_location("gv_model", _p)
M = importlib.util.module_from_spec(_s)
_s.loader.exec_module(M)


def segs():
    return pd.DataFrame({"cmu": ["aa", "t", "iy", "pau", "k"], "bucket": ["vowel", "stop", "vowel", "silence", "stop"],
                         "start_s": [0.0, 0.20, 0.30, 0.50, 0.60], "end_s": [0.20, 0.30, 0.50, 0.60, 0.70],
                         "release_s": [np.nan, 0.26, np.nan, np.nan, np.nan]})


def test_closure_targets():
    y = M.closure_labels(segs(), 80)
    assert y[21] == 1 and y[26] == 1          # 10 ms after the start up to the estimated release
    assert y[20] == -1 and y[27] == -1        # the edge, and the rest of the stop
    assert y[10] == 0 and y[40] == 0          # vowels
    assert y[18] == -1 and y[32] == -1        # within 20 ms of a stop edge
    assert y[55] == -1                        # pauses are left out
    assert y[61] == 1 and y[65] == 1 and y[66] == -1      # no release: first half of the label


def test_voicing_targets_cover_the_whole_stop_only():
    y = M.voice_labels(segs().assign(cmu=["aa", "d", "iy", "pau", "k"]), 80)
    assert (y[21:31] == 1).all() and (y[61:71] == 0).all() and y[20] == -1 and y[40] == -1


def test_inputs_hold_only_the_past():
    r = np.random.default_rng(0)
    rel, per = r.standard_normal((200, K.NMEL)).astype(np.float32), r.uniform(0, 1, 100).astype(np.float32)
    X = M.inputs(rel, per, np.array([3, 50]))
    assert X.shape == (2, K.NMEL * K.NCTX + 12)
    assert np.array_equal(X[1, -12:], per[39:51])
    assert np.array_equal(X[0, -12:], np.r_[np.zeros(8), per[0:4]].astype(np.float32))
    rel2, per2 = rel.copy(), per.copy()
    rel2[101:], per2[51:] = 9, 9
    assert np.array_equal(M.inputs(rel2, per2, np.array([50])), X[1:])


def test_measured_closure_voicing_is_a_majority_of_closure_decisions():
    per = np.r_[np.zeros(20), np.full(10, 0.9), np.zeros(10)]
    assert M.closure_periodic(per, 0.17, 0.30, 0.75)
    assert not M.closure_periodic(per, 0.30, 0.40, 0.75)
    assert M.closure_periodic(per, 0.20, 0.215, 0.75) is None    # closure too short to measure
