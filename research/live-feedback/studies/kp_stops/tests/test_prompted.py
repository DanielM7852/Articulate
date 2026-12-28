"""Logic of the two follow-up tests: 07_stream_stronger.py (stronger training) and 09_prompted.py (prompted case)."""
import importlib.util
from pathlib import Path

import numpy as np
import pandas as pd
import pytest

import kplib as K
import nets


def load(name, file):
    spec = importlib.util.spec_from_file_location(name, Path(__file__).parents[1] / "scripts" / file)
    m = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(m)
    return m


B = load("stronger", "07_stream_stronger.py")


def noise(seed=0, n=2 * K.SR):
    r = np.random.default_rng(seed)
    return 0.1 * r.standard_normal(n) * np.abs(np.sin(np.arange(n) / 1500))


# ---------------------------------------------------------------- 07 ----------------------------------------------
def padded(rel):
    return np.concatenate([rel, np.full((1, K.NMEL), K.PAD, np.float32)])


def test_patch_rows_at_120ms_equal_kplib_patches():
    rel = K.features(noise())["rel"]
    d = np.arange(0, 150)
    rows = B.patch_rows(0, d, 24, len(rel))
    assert np.array_equal(padded(rel)[rows].reshape(len(d), -1), K.patches(rel, d))


def test_streaming_200ms_context_equals_batch():
    x = noise(1)
    rel = K.features(x)["rel"]
    s = B.stream(40)
    got = [r for i in range(0, len(x), 800) for r in s.push(x[i:i + 800])]
    d = np.array([g[0] for g in got])
    want = padded(rel)[B.patch_rows(0, d, 40, len(rel))].reshape(len(d), -1)
    assert np.allclose(np.stack([g[1] for g in got]), want, atol=1e-3)


def test_lazy_trainer_matches_nets_train():
    r = np.random.default_rng(0)
    R = r.standard_normal((900, K.NMEL)).astype(np.float32)
    rows, rv = r.integers(0, 900, (3000, 3)), r.integers(0, 900, (500, 3))
    y = (R[rows[:, -1], 0] > 0).astype(np.int64) + (R[rows[:, 0], 1] > 0.5)
    yv = (R[rv[:, -1], 0] > 0).astype(np.int64) + (R[rv[:, 0], 1] > 0.5)
    kw = dict(hidden=8, seed=3, epochs=3, batch=256, lr=2e-3, patience=2)
    a, ea = nets.train(R[rows].reshape(3000, -1), y, R[rv].reshape(500, -1), yv, 3, balance=False, **kw)
    b, eb = B.train_lazy(R, rows, y, rv, yv, 3, **kw)
    assert ea == eb
    for (w1, b1), (w2, b2) in zip(a.layers, b.layers):
        assert np.allclose(w1, w2, atol=2e-3) and np.allclose(b1, b2, atol=2e-3)


def test_clip_labels_equal_the_ones_03_built():
    e03 = load("stream_train", "03_stream_train.py")
    if not (K.CACHE / "clips.parquet").exists():
        pytest.skip("no cache")
    clips = pd.read_parquet(K.CACHE / "clips.parquet")
    y, hard = e03.labels(clips)
    seg = pd.read_parquet(K.BUCKETS / "results" / "segments.parquet")
    groups = dict(list(seg.groupby("clip_id")))
    for r in clips.iloc[::97].itertuples():
        g = groups[r.clip_id]
        yy, hh = B.clip_labels(list(zip(g.start_s, g.end_s, g.cmu)), r.nd)
        assert np.array_equal(yy, y[r.d0:r.d0 + r.nd]) and np.array_equal(hh, hard[r.d0:r.d0 + r.nd])


def test_variant_choice_is_the_best_tuning_coverage_and_ties_go_to_the_simpler():
    assert B.choose({"a": 0.2, "b": 0.3, "c": 0.25}) == "b"
    assert B.choose({"a": 0.3, "b": 0.3, "c": 0.1}) == "a"


def test_added_training_clips_obey_the_text_fold_rule():
    clips = [f"{s}_arctic_a{i:04d}" for s in K.SPEAKERS for i in range(1, 60)]
    f = K.speaker_folds()[0]
    for q in range(K.N_TEXT):
        tr, tu, te = K.split_clips(clips, f, q)
        utt = lambda L: {K.split_clip(c)[1] for c in L}
        assert tr and not utt(tr) & (utt(te) | utt(tu))


# ---------------------------------------------------------------- 09 ----------------------------------------------
P = load("prompted", "09_prompted.py")


def two_bursts():
    """Quiet 'closure', a moderate hiss burst at 0.50 s, silence, then a much louder one at 0.60 s."""
    r = np.random.default_rng(4)
    x = 1e-4 * r.standard_normal(K.SR)
    hiss = np.diff(r.standard_normal(K.SR + 1))
    x[8000:8300] += 0.01 * hiss[8000:8300]
    x[9600:10200] += 0.3 * hiss[9600:10200]
    return x


def test_causal_release_takes_the_first_rise_not_the_largest():
    x = two_bursts()
    assert K.find_release(x, 0.42, 0.68) == pytest.approx(0.60, abs=0.004)
    rel, seen = P.causal_release(x, 0.42, 0.68)
    assert rel == pytest.approx(0.50, abs=0.004)
    assert rel < seen <= 0.53


def test_causal_release_uses_nothing_after_the_moment_of_detection():
    x = two_bursts()
    rel, seen = P.causal_release(x, 0.42, 0.68)
    y = x.copy()
    y[int(round(seen * K.SR)):] = np.random.default_rng(8).standard_normal(len(x) - int(round(seen * K.SR)))
    assert P.causal_release(y, 0.42, 0.68) == (rel, seen)


def test_causal_release_is_none_without_a_burst():
    assert P.causal_release(1e-4 * np.random.default_rng(0).standard_normal(K.SR), 0.4, 0.6) == (None, None)


def test_margin_is_over_the_task_letters_only():
    z = np.array([[2.0, 5.0, 0.0]])
    letter, m = P.answer_and_margin(z, "k_vs_t")
    p = np.exp(2) / (np.exp(2) + 1)
    assert letter[0] == "k" and m[0] == pytest.approx(2 * p - 1)
    assert P.answer_and_margin(z, "k_p_t")[0][0] == "p"


def test_cutoff_gives_the_most_answers_that_still_meet_the_target():
    margin = np.array([0.9, 0.8, 0.7, 0.6, 0.5])
    ok = np.array([True, True, False, True, False])
    assert P.cutoff(margin, ok, 0.75) == 0.6
    assert P.cutoff(margin, ok, 0.95) == 0.8
    assert P.cutoff(margin, ~ok & (margin > 0.85), 0.95) == np.inf


def test_cutoff_does_not_split_tied_margins():
    assert P.cutoff(np.array([0.9, 0.5, 0.5]), np.array([True, True, False]), 0.95) == 0.9


def test_tuning_scores_never_come_from_a_model_that_saw_the_test_speaker():
    spk = np.repeat(np.array(K.SPEAKERS), 8)
    txt = np.tile(np.arange(4), 14)
    for f in K.speaker_folds():
        for q in range(4):
            tr, tu, te = P.fold_rows(spk, txt, f, q)
            assert f.test not in spk[tr] and f.tune not in spk[tr] and q not in txt[tr]
            assert set(spk[tu]) == {f.tune} and set(spk[te]) == {f.test}
