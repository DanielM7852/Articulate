"""Self-recording labeler and glide metric, on synthetic takes (software test only)."""
import numpy as np
import pytest
import soundfile as sf

from fricatives import acoustic as ac
from fricatives import metrics as M
from fricatives import selfrec
from tests.synth import SR, band_noise, silence, vowel_like

S_BAND, SH_BAND = (5000, 7800), (2200, 4000)


def glide(a, b, dur=3.0):
    """Crossfade from band a to band b: the hiss energy moves steadily from one region to the other."""
    na, nb = band_noise(*a, dur, seed=5), band_noise(*b, dur, seed=6)
    w = np.linspace(0, 1, len(na), dtype=np.float32)
    return np.sqrt(1 - w) * na + np.sqrt(w) * nb


def pad(x, before=0.5, after=0.5):
    floor = band_noise(100, 7000, before + after + len(x) / SR, level=1e-4, seed=9)
    out = floor.copy()
    i = int(before * SR)
    out[i : i + len(x)] += x
    return out


def make_takes(folder):
    items = {
        "sustained_s": pad(band_noise(*S_BAND, 2.0)), "sustained_sh": pad(band_noise(*SH_BAND, 2.0)),
        "glide_s_sh": pad(glide(S_BAND, SH_BAND)), "glide_sh_s": pad(glide(SH_BAND, S_BAND)),
        "word_sip": pad(np.concatenate([band_noise(*S_BAND, 0.2), vowel_like(0.3)])),
        "word_ship": pad(np.concatenate([band_noise(*SH_BAND, 0.2), vowel_like(0.3)])),
        "vowel_ah": pad(vowel_like(1.0)), "silence": silence(2.0), "noise": pad(band_noise(200, 7000, 1.0, seed=4)),
    }
    for take in ("1", "2"):
        for k, x in items.items():
            sf.write(folder / f"me_t{take}_{k}.wav", x, SR)


@pytest.fixture(scope="module")
def rows(tmp_path_factory):
    d = tmp_path_factory.mktemp("self")
    make_takes(d)
    (d / "badname.wav").write_bytes(b"")  # ignored with a message, not a crash
    return selfrec.label_dir(d)


def test_labels_come_from_the_prompt_and_boundaries_from_the_audio(rows):
    by = {(r.clip_id, r.label): r for r in rows}
    s = by[("me_t1_sustained_s", "s")]
    assert s.start_s == pytest.approx(0.5, abs=0.04) and s.end_s == pytest.approx(2.5, abs=0.04)
    w = by[("me_t1_word_ship", "sh")]
    assert w.start_s == pytest.approx(0.5, abs=0.04) and w.end_s == pytest.approx(0.7, abs=0.04)
    assert ("me_t1_word_ship", "vowel") in by
    assert {r.take for r in rows} == {"1", "2"} and all(r.source == "self" for r in rows)
    assert ("me_t2_silence", "silence") in by and ("me_t2_noise", "noise") in by


def test_glide_direction_on_the_acoustic_trace(rows):
    for item, want in (("glide_s_sh", 1), ("glide_sh_s", -1)):
        r = next(r for r in rows if r.clip_id == f"me_t1_{item}")
        x, _ = selfrec.load_wav(r.wav_path)
        f = ac.extract(x)
        m = (f["t"] >= r.start_s) & (f["t"] <= r.end_s)
        pos = ac.Anchors(6200, 3200).position(f["centroid"][m])
        g = M.glide_direction(f["t"][m], pos)
        assert np.sign(g["delta"]) == want and abs(g["rho"]) > 0.8
