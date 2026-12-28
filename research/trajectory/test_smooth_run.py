"""Check calibration fallback, fixed display units and checkpoint fidelity."""

import numpy as np
import pytest
import torch

from smooth_run import projection, display, save_model, ready, restore
from smooth_train import Trainer, Model, predict


def test_frozen_scale_and_checkpoint(tmp_path):
    rng = np.random.default_rng(8)
    z = rng.normal(size=(200, 8))
    prep = projection([z[:100], z[100:]])
    (d,) = display([z], prep)
    np.testing.assert_allclose(d.std(0), np.ones(3))
    (e,) = display([2 * z - prep["center"]], prep)
    np.testing.assert_allclose(e, 2 * d, atol=1e-12)
    with pytest.raises(ValueError):
        projection([z[:, :1] @ np.ones((1, 8))])
    model = Model()
    save_model(tmp_path, "warm", model, {}, 0.1)
    assert ready(tmp_path, "warm")
    args = ([rng.normal(size=(8, 1024)).astype(np.float32)], 0, 1)
    np.testing.assert_array_equal(predict(model, *args)[0], predict(restore(tmp_path, "warm"), *args)[0])
    (tmp_path / "warm.pt").write_bytes(b"bad")
    with pytest.raises(ValueError):
        ready(tmp_path, "warm")


def test_active_calibration_preserves_ranking_batches():
    rng = np.random.default_rng(10)
    clean = [rng.normal(size=(8, 1024)).astype(np.float32) for _ in range(3)]
    clean[1] = clean[0].copy()
    # Distinct, unequal nonzero distances are needed for a nonzero hinge gradient.
    clean.append(rng.normal(size=(8, 1024)).astype(np.float32))

    def sampler(seed, steps):
        for _ in range(steps):
            yield [(0, 1, 2)] if seed == 11 else [(0, 2, 3), (0, 3, 2)]

    masks = [np.ones(8, bool) for _ in clean]
    tr = Trainer(clean, clean, masks, masks, sampler, 11, steps=1)
    torch.manual_seed(42)
    model = Model()
    weights = tr.calibrate(model)
    cal = tr.log["calibration"]
    assert cal["extra_batches"] == 20 and max(cal["original_rank"]) == 0
    assert all(x > 0 for x in weights.values())
    assert tr.batches == [[(0, 1, 2)]] * 2
