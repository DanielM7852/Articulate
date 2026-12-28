"""Prepare paired clean and pre-context-masked FSDD layer-9 sequences offline."""

import hashlib
import io
import json
from pathlib import Path
import wave
import zipfile

import numpy as np
from scipy.signal import resample_poly
import torch

from digit_audio import DIGEST
from pilot import Assets, DATA, RATE, LAYER, sha256

ROOT = DATA / "masking"
PAIRS = ROOT / "pairs.npz"


def spans(length, rng):
    """One fixed target per utterance, one context guard on either side if available."""
    size = min(length - 2, int(rng.choice([2, 4, 8])))
    if length < 5:
        raise ValueError("Utterance too short to mask")
    start = int(rng.integers(0, length - size + 1))
    # Keep at least two visible frames even after adding both guards.
    # Trim after sampling to preserve the draws for every other utterance.
    size = min(size, length - 4)
    target = np.zeros(length, bool)
    target[start : start + size] = True
    guard = target.copy()
    guard[max(0, start - 1) : start + size + 1] = True
    return target, guard


def read_audio(manifest, checks):
    archive = DATA / "fsdd-1.0.10.zip"
    if sha256(archive) != DIGEST or manifest["archive_sha256"] != DIGEST:
        raise ValueError("Wrong FSDD version")
    seen = {r["sha256"] for r in manifest["rows"]}
    audio = {}
    with zipfile.ZipFile(archive) as z:
        for name in sorted(z.namelist()):
            if not name.endswith(".wav"):
                continue
            key = Path(name).stem
            digit, _, take = key.split("_")
            if key not in checks and not (1 <= int(digit) <= 8 and 11 <= int(take) <= 30):
                continue
            with wave.open(io.BytesIO(z.read(name))) as wav:
                if wav.getparams()[:3] != (1, 2, 8000):
                    raise ValueError("Unexpected FSDD format")
                x = np.frombuffer(wav.readframes(wav.getnframes()), "<i2").astype(np.float32) / 32768
            y = resample_poly(x, 2, 1).astype("<f4")
            digest = hashlib.sha256(y.tobytes()).hexdigest()
            if key not in checks and digest in seen:
                raise ValueError(f"Audio overlap {key}")
            seen.add(digest)
            audio[key] = y
    if len(audio) != 960 + len(checks):
        raise ValueError("Incomplete unlabeled inventory")
    return audio


@torch.inference_mode()
def prepare():
    from transformers import Wav2Vec2FeatureExtractor, WavLMModel

    root = DATA / "digits"
    manifest = json.loads((root / "manifest.json").read_text())
    checks = {r["id"]: r for r in manifest["rows"][::110]}
    audio = read_audio(manifest, checks)
    assets = Assets(DATA / "model")
    assets.check_model("wavlm")
    path = assets.wavlm_directory()
    processor = Wav2Vec2FeatureExtractor.from_pretrained(path, local_files_only=True)
    model = WavLMModel.from_pretrained(path, local_files_only=True).eval()
    if not (model.config.do_stable_layer_norm and model.config.apply_spec_augment):
        raise ValueError("Expected stable WavLM with time masking")
    model.encoder.layers = model.encoder.layers[:LAYER]
    model.encoder.layer_norm = torch.nn.Identity()
    rng = np.random.default_rng(481)
    names = sorted(set(audio) - set(checks), key=lambda k: (len(audio[k]), k))
    clean, corrupt, targets = [], [], []
    batches = [list(checks)] + [names[i : i + 24] for i in range(0, len(names), 24)]
    error = 0.0
    for i, keys in enumerate(batches):
        inputs = processor(
            [audio[k] for k in keys] * 2,
            sampling_rate=RATE,
            padding=True,
            return_tensors="pt",
            return_attention_mask=True,
        )
        lengths = [(len(audio[k]) - 400) // 320 + 1 for k in keys]
        flags = torch.zeros((2 * len(keys), max(lengths)), dtype=torch.bool)
        for j, length in enumerate(lengths):
            target, guard = spans(length, rng)
            flags[j + len(keys), :length] = torch.from_numpy(guard)
            if i:
                targets.append(target)
        result = model(**inputs, mask_time_indices=flags).last_hidden_state.numpy()
        for j, (key, n) in enumerate(zip(keys, lengths, strict=True)):
            a, b = result[j, :n], result[j + len(keys), :n]
            if np.array_equal(a, b) or not np.isfinite(result[j + len(keys)]).all():
                raise ValueError("Mask failed")
            if i:
                clean.append(a.copy())
                corrupt.append(b.copy())
            else:
                cache = root / "frames" / manifest["model"]["cache_key"]
                with np.load(cache / (checks[key]["sha256"] + ".npz")) as data:
                    error = max(error, float(np.max(np.abs(a - data["frames"]))))
                    np.testing.assert_allclose(a, data["frames"], atol=5e-4, rtol=1e-4)
        if i % 5 == 0:
            print(i, "batches", len(clean), "pairs, validation max abs error", error, flush=True)
    ROOT.mkdir(exist_ok=True)
    tmp = PAIRS.with_suffix(".tmp.npz")
    np.savez(
        tmp,
        ids=names,
        lengths=list(map(len, clean)),
        clean=np.concatenate(clean),
        corrupt=np.concatenate(corrupt),
        mask=np.concatenate(targets),
        error=error,
        cache_key=manifest["model"]["cache_key"],
    )
    tmp.replace(PAIRS)


if __name__ == "__main__":
    prepare()
