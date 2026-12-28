import io
import wave
from zipfile import ZipFile
import numpy as np
import pytest

from pilot import decode, inventory, select
from abx import evaluate


def test_signed_big_endian():
    np.testing.assert_allclose(
        decode(bytes.fromhex("8000 ffff 0000 7fff"), "cv"), np.array([-32768, -1, 0, 32767]) / 32768
    )
    for bad in (b"", b"x", b"RIFF"):
        with pytest.raises(ValueError):
            decode(bad, "cv")


def test_raw_names_duplicates_and_bad_files(tmp_path):
    for i, cv in enumerate(("sha", "SHa", "tha", "THa", "Vee", "Zoo"), 1):
        directory = tmp_path / cv
        directory.mkdir()
        (directory / f"{cv}.1.peg").write_bytes(bytes([0, i]) * 400)
    (tmp_path / "sha/sha.2.peg").write_bytes(bytes([0, 1]) * 400)
    (tmp_path / "bad").write_bytes(b"bad")
    rows, _, issues = inventory(tmp_path, "cv")
    assert len(issues) == 2
    assert {r["consonant"] for r in rows} == {"sh", "SH", "TH", "th", "V", "Z"}
    with pytest.raises(ValueError, match="Incomplete"):
        select(rows, "cv", "")


def test_cvc_archive_is_separate_and_balanced(tmp_path):
    source = tmp_path / "test.zip"
    with ZipFile(source, "w") as archive:
        for i in range(24):
            stream = io.BytesIO()
            with wave.open(stream, "wb") as w:
                w.setparams((1, 2, 16000, 0, "NONE", ""))
                w.writeframes(bytes([i + 1, 0]) * 400)
            spk = ["female", "male"][i // 12]
            prompt = ["puk", "tuk"][i // 6 % 2]
            archive.writestr(f"data/{spk}/{prompt}/slow/repno_{i % 6 + 1}.wav", stream.getvalue())
    with pytest.raises(ValueError, match="unpacked"):
        inventory(source, "cv")
    rows, audio, issues = inventory(source, "cvc")
    assert not issues and len(rows) == 24
    assert audio["female-puk-slow-1"][0] == 1 / 32768
    selected = select(rows, "cvc", "slow")
    assert len(selected) == 20 and max(r["repetition"] for r in selected) == 5
    with pytest.raises(ValueError):
        select(rows, "cvc", "fast")


def test_cv_four_folds_from_bytes(tmp_path):
    for i, speaker in enumerate(["peg", "jb", "bh", "bps"]):
        for j, prompt in enumerate(["ba", "pa"]):
            (tmp_path / prompt).mkdir(exist_ok=True)
            for rep in range(8):
                sample = 1 + rep + 8 * i + 100 * j
                (tmp_path / prompt / f"{prompt}.{rep + 1}.{speaker}").write_bytes(bytes([0, sample]) * 400)
    rows, audio, issues = inventory(tmp_path, "cv")
    assert not issues
    features = {k: a[:16].reshape(4, 4) for k, a in audio.items()}
    result = evaluate(select(rows, "cv", ""), features)
    assert len(result) == 8
    assert all(x["trials"] == 3072 and x["errors"] == 0 for x in result)


def test_duplicate_audio_with_different_headers(tmp_path):
    source = tmp_path / "duplicates.zip"
    buf = io.BytesIO()
    with wave.open(buf, "wb") as w:
        w.setparams((1, 2, 16000, 0, "NONE", ""))
        w.writeframes(b"\x01\x00" * 400)
    original = buf.getvalue()
    # Add a valid RIFF metadata chunk, with the same underlying audio.
    modified = (
        b"RIFF"
        + (len(original) + 4).to_bytes(4, "little")
        + original[8:12]
        + b"JUNK\x04\x00\x00\x00note"
        + original[12:]
    )
    with ZipFile(source, "w") as z:
        z.writestr("data/female/puk/slow/repno_1.wav", original)
        z.writestr("data/male/tuk/slow/repno_1.wav", modified)
    rows, _, issues = inventory(source, "cvc")
    assert len(rows) == 1 and len(issues) == 1 and "Duplicate ID or decoded audio" in issues[0][1]
