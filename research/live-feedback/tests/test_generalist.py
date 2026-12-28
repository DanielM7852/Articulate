"""Integration tests against the real KoelLabs model through Articulate's phones package. Skipped without weights."""
import numpy as np
import pytest

from fricatives import config
from tests.synth import band_noise, silence, vowel_like

pytestmark = pytest.mark.model

if not (config.PHONES_MODELS_DIR / config.MODEL_ID.replace("/", "--") / "model.safetensors").exists():
    pytest.skip("KoelLabs weights not available", allow_module_level=True)


@pytest.fixture(scope="module")
def gen():
    from fricatives.generalist import Generalist
    return Generalist()


def test_vocab_has_both_targets(gen):
    d = gen.describe
    assert d["s_tokens"] == ["s", "sʰ"] and d["sh_tokens"] == ["ʃ"] and d["blank_id"] == 0 and d["frame_ms"] == 20


def test_live_silence_sends_no_frames_and_no_phones(gen):
    scores, phones, hops = gen.live(silence(2.0))
    assert len(scores) == 0 and phones == [] and hops == []


def test_live_frames_are_unique_ordered_and_delay_is_bounded(gen):
    x = np.concatenate([vowel_like(0.4), band_noise(3000, 7500, 0.5), vowel_like(0.4), silence(0.3)])
    scores, _, hops = gen.live(x, chunk_ms=50)
    assert len(scores) > 0 and np.all(np.diff(scores.t) > 0)
    assert scores.t[-1] <= len(x) / 16000
    worst_infer = max(hops)
    # every frame is shown after it happened, and no later than one hop (100 ms) + one 20 ms frame + inference,
    # except frames from the very first window (the stream waits for 500 ms before decoding anything)
    assert np.all(scores.delay_ms > 0)
    later = scores.t > 0.5
    assert np.all(scores.delay_ms[later] <= 100 + 20 + worst_infer + 1e-6)
    p = np.stack([scores.s, scores.sh, scores.blank, scores.other])
    assert np.allclose(p.sum(axis=0), 1, atol=1e-4) and (p >= 0).all()


def test_offline_frame_grid(gen):
    x = band_noise(3000, 7500, 1.0)
    scores, _, _ = gen.offline(x)
    assert len(scores) == 49 and scores.t[0] == pytest.approx(0.01) and np.isnan(scores.delay_ms).all()
