"""Prepare a fixed, balanced subset of FSDD v1.0.10 for local speaker folds."""

import hashlib
import io
from pathlib import Path
import re
import wave
import zipfile

import numpy as np
from scipy.signal import resample_poly

from pilot import DATA, extract, sha256, write

DIGEST = "c680098f5d2355ba7cc4bd8b0ca9e0a24c00ebe3b4c552208889a4d28d4fbc2b"


def prepare(root):
    source = root / "fsdd-1.0.10.zip"
    if sha256(source) != DIGEST:
        raise ValueError("Expected the pinned FSDD v1.0.10 archive")
    rows, audio, seen, keys = [], {}, set(), set()
    with zipfile.ZipFile(source) as archive:
        for path in sorted(archive.namelist()):
            if not path.endswith(".wav"):
                continue
            digit, speaker, take = re.fullmatch(r"(\d)_([a-z]+)_(\d+)\.wav", Path(path).name).groups()
            key = (speaker, int(digit), int(take))
            if key in keys or not 0 <= key[2] < 50:
                raise ValueError("Invalid take")
            keys.add(key)
            if key[2] > 10:
                continue
            with wave.open(io.BytesIO(archive.read(path))) as wav:
                if wav.getparams()[:3] != (1, 2, 8000):
                    raise ValueError("Expected 8 kHz mono PCM16")
                raw = wav.readframes(wav.getnframes())
                if len(raw) != wav.getnframes() * 2:
                    raise ValueError("Truncated audio")
            x = np.frombuffer(raw, "<i2").astype(np.float32) / 32768
            samples = resample_poly(x, 2, 1).astype("<f4")
            digest = hashlib.sha256(samples.tobytes()).hexdigest()
            if digest in seen or len(samples) < 400 or not np.any(samples):
                raise ValueError("Missing or duplicate speech")
            seen.add(digest)
            name = Path(path).stem
            rows.append(dict(id=name, speaker=speaker, digit=key[1], take=key[2], sha256=digest))
            audio[name] = samples
    if len({k[0] for k in keys}) != 6 or len(keys) != 3000 or len(rows) != 660:
        raise ValueError("Incomplete FSDD inventory")
    out = root / "digits"
    _, model = extract(rows, audio, root / "model", out / "frames")
    write(out / "manifest.json", dict(archive_sha256=DIGEST, rows=rows, model=model))
    print("Cached", len(rows), "recordings from six speakers")


if __name__ == "__main__":
    prepare(DATA)
