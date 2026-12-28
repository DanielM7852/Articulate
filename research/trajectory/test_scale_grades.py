import csv

import numpy as np
import pytest
import torch

import scale_grades as sg


def test_nested_speaker_subsets_are_reproducible_and_disjoint():
    speaker = np.repeat([f"s{i:02}" for i in range(70)], 2)
    train = np.repeat([True] * 67 + [False] * 3, 2)
    selections = sg.speaker_subsets(speaker, train, 11)
    for n, mask in selections.items():
        assert len(np.unique(speaker[mask])) == n
        assert not (mask & ~train).any()
        np.testing.assert_array_equal(mask, sg.speaker_subsets(speaker, train, 11)[n])
    for earlier, later in zip(sg.SIZES, sg.SIZES[1:]):
        assert np.all(selections[earlier] <= selections[later])
    train[-1] = True
    with pytest.raises(ValueError, match="overlap"):
        sg.speaker_subsets(speaker, train, 11)


def test_confidence_control_excludes_test_scores_and_handles_unseen_phone():
    phone = torch.tensor([0, 0, 1, 0, 2])
    confidence = torch.tensor([0.1, 0.2, 0.3, 0.4, 0.5])
    y = torch.tensor([1.0, 1.5, 0.5, 0.0, 2.0])
    train = torch.tensor([True, True, True, False, False])
    original = sg.control(phone, confidence, y, train)
    changed = y.clone()
    changed[~train] = 100
    torch.testing.assert_close(original, sg.control(phone, confidence, changed, train))
    assert original[-1].item() == pytest.approx(y[train].mean().item())
    assert ((original >= 0) & (original <= 2)).all()


def test_metric_aggregation_and_empty_cells():
    phones = np.array([0, 15, 0, 15, 15])
    y = np.array([0.0, 2.0, 2.0, 0.0, 2.0])
    predictions = np.array([1.0, 1.0, 1.0, 1.0, 2.0])
    train = np.array([True, True, False, False, False])
    rows = sg.metrics(y, phones, train, ~train, predictions, 11, 2, "A")
    by_name = {r["category"]: r for r in rows}
    assert by_name["vowel"]["train_low"] == 1
    assert by_name["overall"]["test_rmse"] == pytest.approx((2 / 3) ** 0.5)
    assert by_name["overall"]["auc"] == 0.75
    assert np.isnan(by_name["nasal"]["train_rmse"])
    assert np.isnan(by_name["vowel"]["auc"])
    assert np.isnan(by_name["macro"]["test_rmse"])
    assert by_name["macro"]["test_count"] == 3


def test_runner_fits_only_selected_speakers_and_reports_counts(tmp_path, monkeypatch):
    rng = np.random.default_rng(4)
    speaker = np.array([f"s{i:02}" for i in range(69)])
    x = rng.normal(size=(69, 5, 1024)).astype(np.float32)
    data = dict(
        x=x,
        p=np.arange(69) % 39,
        y=np.arange(69) % 3,
        train=np.array([True] * 67 + [False] * 2),
        confidence=np.zeros(69, dtype=np.float32),
        speaker=speaker,
    )
    path, output = tmp_path / "input.npz", tmp_path / "results.csv"
    np.savez(path, **data)
    calls = []

    def fake_fit(kind, seed, inputs, p, y, train, proxy):
        calls.append((kind, seed, train.clone(), inputs.clone()))
        return torch.ones(len(y)), torch.zeros(len(y), 8)

    monkeypatch.setattr(sg, "fit", fake_fit)
    sg.run(path, output, full_only=True)
    with output.open() as fp:
        rows = list(csv.DictReader(fp))
    assert len(rows) == 3 * 3 * 8
    assert all(r["n"] == "67" for r in rows)
    assert all(
        r["train_count"] == "67" and r["test_count"] == "2" for r in rows if r["category"] == "overall"
    )
    assert len(calls) == 6
    for _, _, mask, inputs in calls:
        assert mask.sum() == 67
        assert not mask[-2:].any()
        original = torch.tensor(x)
        ref = original[mask].flatten(0, 1)
        expected = ((original - ref.mean(0)) / ref.std(0).clamp_min(1e-5))[:, 1:4].mean(1)
        torch.testing.assert_close(inputs[:, :-1], expected)
