"""Offline tests. No network, checkpoint or real speech required."""

import base64
from io import BytesIO

import numpy as np
import soundfile as sf

from speak_replay import RATE, chunks, cues, display_error, render, wav_url


def synthetic(gap_ms, release=True):
    def tone(frequency, ms):
        t = np.arange(RATE * ms // 1000) / RATE
        return np.sin(2 * np.pi * frequency * t)

    return np.concatenate(
        [
            tone(5500, 100),
            np.zeros(RATE * gap_ms // 1000),
            tone(220, 150),
            np.zeros(RATE // 10),
            tone(3500, 40 if release else 10),
        ]
    )


def test_cue_is_independent_of_speed_and_optional_release():
    assert cues(synthetic(60)) == dict(status="gap", sEnd=100, gap=60, vowel=160, k=410)
    assert cues(synthetic(0))["status"] == "continuous"
    assert cues(synthetic(100, False))["k"] is None
    assert cues(synthetic(100, False))["status"] == "gap"
    for unscorable in [np.zeros(1000), np.zeros(RATE), synthetic(230), synthetic(20)]:
        assert cues(unscorable)["status"] == "uncertain"


def test_replay_releases_frames_once_with_bounded_context_and_flushes_tail():
    for n in (1, 4, 5, 11, 30):
        audio = np.zeros(400 + (n - 1) * 320 + 110)
        batches = list(chunks(audio, 400, 320))
        assert [i for start, end, _ in batches for i in range(start, end)] == list(range(n))
        assert len(batches[-1][2]) == len(audio)
        for start, end, prefix in batches:
            assert len(prefix) == min(len(audio), 400 + (end + 3) * 320)
            assert 1 <= end - start <= 4


def test_view_comparison_uses_same_recordings_and_duration():
    ref = np.eye(3)
    slower = np.repeat(ref, 2, axis=0)
    matched = np.repeat(np.arange(3), 2)
    err = display_error(ref, slower, matched)
    assert err["count"] == 3
    assert err["progress"] == [0.0, 0.0, 0.0]
    assert err["time"] == [0.3333, 0.6667, 0.3333]


def test_export_preserves_audio_used_for_cues():
    samples = synthetic(60).astype("float32") * 0.9
    decoded, sr = sf.read(BytesIO(base64.b64decode(wav_url(samples).split(",")[1])))
    assert sr == RATE
    np.testing.assert_allclose(decoded, samples, atol=1 / 32768)
    assert cues(decoded) == cues(samples)


def test_template_embeds_data_once_and_escapes_script_terminators():
    html = render({"test": "</script>"})
    assert "/*REPLAY_DATA*/" not in html
    assert html.count(r'{"test": "\u003c/script>"}') == 1
