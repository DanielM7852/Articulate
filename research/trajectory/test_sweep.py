import numpy as np
import torch

from abx import dtw
from make_split import project
from sweep import jobs, score, train, triplets


def test_preprocessing_only_fits_training_clips():
    rng = np.random.default_rng(42)
    clips = [rng.normal(size=(4, 6)) for _ in range(5)]
    before = project(clips, 3, [4])
    clips[-1] *= 100
    after = project(clips, 3, [4])
    for d in before:
        np.testing.assert_allclose(before[d][:12], after[d][:12])
        assert not np.allclose(before[d][-4:], after[d][-4:])


def test_training_triplets_balance_and_speaker_roles():
    for batch in triplets(7, 10):
        assert sorted(x // 3 for x, _, _ in batch) == sorted(list(range(8)) * 2)
        for x, same, other in batch:
            assert x // 12 != same // 12 == other // 12
            assert x // 6 % 2 == same // 6 % 2 == other // 6 % 2
            assert x // 3 % 2 == same // 3 % 2 != other // 3 % 2
            assert all(0 <= idx < 24 for idx in (x, same, other))


def test_score_roles_ties_and_reference():
    paths = [np.full((1 + i % 3, 4), i // 2 % 2) for i in range(16)]
    assert score(paths) == dict(trials=64, error=0, fast=0, slow=0)
    for i in (8, 9, 10, 11):
        paths[i] = 1 - paths[i]
    assert score(paths) == dict(trials=64, error=0.5, fast=1, slow=0)
    assert score([paths[0]] * 16)["error"] == 0.5
    rng = np.random.default_rng(9)
    noisy = [rng.normal(size=(len(p), 4)).astype(np.float32) for p in paths]
    assert score(noisy) == score(noisy, dtw)


def test_grid_and_training_smoke():
    configs = list(jobs([32, 64, 1024], [0]))
    assert len(set(configs)) == len(configs) == 66
    x = torch.randn(80, 32)
    config = (32, (11,), True, True, 42)
    scores = train(config, x, [2] * 40, 2)
    assert set(scores) == {"reconstruction", "ranking", "combined"}
    assert all(0 <= value["error"] <= 1 for value in scores.values())
    assert scores == train(config, x, [2] * 40, 2)


def test_held_out_speaker_trials():
    from speaker_control import evaluate

    ref = [np.full((2, 4), i // 5) for i in range(10)]
    assert evaluate(ref, ref) == 0
    assert evaluate(ref, ref[::-1]) == 1
    assert evaluate(ref, [np.full((2, 4), 0.5)] * 10) == 0.5


def test_validation_diagnostics():
    from baseline_diagnostics import measure

    z = torch.tensor([i // 2 % 2 for i in range(16)], dtype=torch.float32)[:, None].repeat(1, 4)
    scores = measure(z, z, z, [1] * 16, 1)
    assert scores["ranking_loss"] == scores["normalized_mse"] == scores["violation_rate"] == 0
    assert scores["min_latent_sd"] == 0.5
    flat = measure(z * 0, z * 0, z, [1] * 16, 1)
    assert flat["violation_rate"] == 1
    assert flat["min_latent_sd"] == 0
    assert flat["normalized_mse"] == 0.5


def test_gradient_norm_overflow_does_not_hide_bad_gradients():
    import pytest
    from sweep import clip_gradients

    model = torch.nn.Linear(2, 1, bias=False)
    model.weight.grad = torch.tensor([[3e25, 4e25]])
    assert not torch.isfinite(model.weight.grad.norm())
    clip_gradients(model)
    torch.testing.assert_close(model.weight.grad, torch.tensor([[0.6, 0.8]]))
    model.weight.grad[0, 0] = torch.inf
    with pytest.raises(FloatingPointError):
        clip_gradients(model)


def test_ranking_only_branch_preserves_results_and_width():
    import pytest

    x = torch.randn(80, 32)
    config = (32, (16,), False, False, 2)
    expected = train(config, x, [2] * 40, 3)["ranking"]
    assert train(config, x, [2] * 40, 3, ranking_only=True) == {"ranking": expected}
    for width in (4, 8, 16):
        actual = train(
            config,
            x,
            [2] * 40,
            3,
            latent_dim=width,
            ranking_only=True,
            evaluate=lambda clips: {v.shape[1] for v in clips},
        )
        assert actual == {"ranking": {width}}
    with pytest.raises(ValueError, match="width"):
        train(config, x, [2] * 40, 1, latent_dim=0)
