"""Extract paired clean and pre-context masked WavLM frames for labeled takes."""

import argparse
import hashlib
import io
import json
from pathlib import Path
import resource
import time
import wave
import zipfile

import numpy as np
from scipy.signal import resample_poly
import torch

from digit_audio import DIGEST
from many_words import split
from pilot import Assets, DATA, LAYER, RATE, decode, sha256

ROOT = DATA / "smoothness"
CVC_DIGEST = "f6b0cb147bf353018c1b3a5c7ddde572da386794d77b281a02b36408e93a3304"


def spans(length, rng):
    """Draw target of two or four frames and guard with two visible frames left."""
    choices = {}
    for size in (2, 4):
        positions = []
        for start in range(length - size + 1):
            left, right = max(0, start - 1), min(length, start + size + 1)
            if length - (right - left) >= 2:
                positions.append(start)
        if positions:
            choices[size] = positions
    if not choices:
        raise ValueError(f"Cannot mask {length} frames with two visible frames")
    size = int(rng.choice(sorted(choices)))
    start = int(rng.choice(choices[size]))
    target = np.zeros(length, dtype=bool)
    target[start : start + size] = True
    guard = target.copy()
    guard[max(0, start - 1) : min(length, start + size + 1)] = True
    return target, guard


def inventory():
    """Load exact selected clips and verify each archive and audio hash."""
    digits = json.loads((DATA / "digits/manifest.json").read_text())
    cvc = json.loads((DATA / "cvc/manifest.json").read_text())
    _, train, val = split(cvc)
    digit_archive = DATA / "fsdd-1.0.10.zip"
    cvc_archive = DATA / "ucla-cvc.zip"
    if sha256(digit_archive) != DIGEST or digits["archive_sha256"] != DIGEST:
        raise ValueError("Unexpected digit archive")
    if sha256(cvc_archive) != CVC_DIGEST:
        raise ValueError("Unexpected CVC archive")
    digit_rows = digits["rows"]
    rows = digit_rows + train + val
    if len(digit_rows) != 660 or len(train) != 432 or len(val) != 144:
        raise ValueError("Unexpected inventory sizes")
    if len({r["id"] for r in rows}) != len(rows):
        raise ValueError("Duplicate recording ID")
    audio = {}
    with zipfile.ZipFile(digit_archive) as archive:
        names = {Path(p).stem: p for p in archive.namelist() if p.endswith(".wav")}
        for row in digit_rows:
            with wave.open(io.BytesIO(archive.read(names[row["id"]]))) as wav:
                if wav.getparams()[:3] != (1, 2, 8000):
                    raise ValueError("Unexpected digit WAV format")
                raw = wav.readframes(wav.getnframes())
                if len(raw) != 2 * wav.getnframes():
                    raise ValueError("Truncated digit WAV")
            x = np.frombuffer(raw, "<i2").astype(np.float32) / 32768
            audio[row["id"]] = resample_poly(x, 2, 1).astype("<f4")
    with zipfile.ZipFile(cvc_archive) as archive:
        for row in train + val:
            payload = archive.read(row["path"])
            if hashlib.sha256(payload).hexdigest() != row["sha256"]:
                raise ValueError(f"CVC payload hash mismatch: {row['id']}")
            audio[row["id"]] = decode(payload, "cvc").astype("<f4")
    seen = set()
    for row in rows:
        samples = audio[row["id"]]
        digest = hashlib.sha256(samples.tobytes()).hexdigest()
        expected = row.get("samples_sha256", row["sha256"])
        if digest != expected or digest in seen or not np.isfinite(samples).all():
            raise ValueError(f"Audio mismatch or duplicate: {row['id']}")
        seen.add(digest)
    train_ids = {r["id"] for r in train} | {r["id"] for r in digit_rows if 5 <= r["take"] <= 9}
    return rows, audio, train_ids, digits["model"]["cache_key"]


@torch.inference_mode()
def prepare(output, force=False, batch_size=12):
    from transformers import Wav2Vec2FeatureExtractor, WavLMModel

    if output.exists() and not force:
        raise FileExistsError(f"Refusing to replace {output}; pass --force explicitly")
    started = time.monotonic()
    rows, audio, train_ids, cache_key = inventory()
    assets = Assets(DATA / "model")
    assets.check_model("wavlm")
    path = assets.wavlm_directory()
    processor = Wav2Vec2FeatureExtractor.from_pretrained(path, local_files_only=True)
    model = WavLMModel.from_pretrained(path, local_files_only=True).eval()
    if not (model.config.do_stable_layer_norm and model.config.apply_spec_augment):
        raise ValueError("Expected stable WavLM with time masking")
    model.encoder.layers = model.encoder.layers[:LAYER]
    model.encoder.layer_norm = torch.nn.Identity()
    rngs = [np.random.default_rng(481), np.random.default_rng(482)]
    ordered = sorted(rows, key=lambda r: (len(audio[r["id"]]), r["id"]))
    streams = {key: [] for key in ("clean", "corrupt1", "corrupt2", "mask1", "mask2")}
    lengths, audio_lengths, audio_arrays = [], [], []
    max_error = max_relative = 0.0
    strict_misses = 0
    exceptions = 0
    for start in range(0, len(ordered), batch_size):
        batch = ordered[start : start + batch_size]
        samples = [audio[r["id"]] for r in batch]
        counts = [(len(x) - 400) // 320 + 1 for x in samples]
        inputs = processor(
            samples, sampling_rate=RATE, padding=True, return_tensors="pt", return_attention_mask=True
        )
        clean = model(**inputs).last_hidden_state.numpy()
        targets, flags = [], []
        for rng in rngs:
            target_batch = []
            flag_batch = torch.zeros((len(batch), max(counts)), dtype=torch.bool)
            for i, (row, n) in enumerate(zip(batch, counts, strict=True)):
                if row["id"] in train_ids:
                    target, guard = spans(n, rng)
                    exceptions += int(target.sum() != 4 and n < 7)
                    flag_batch[i, :n] = torch.from_numpy(guard)
                else:
                    target = np.zeros(n, bool)
                target_batch.append(target)
            targets.append(target_batch)
            flags.append(flag_batch)
        corrupted = [model(**inputs, mask_time_indices=flag).last_hidden_state.numpy() for flag in flags]
        for i, (row, n, x) in enumerate(zip(batch, counts, samples, strict=True)):
            cache_root = DATA / ("digits/frames" if "digit" in row else "frames") / cache_key
            with np.load(cache_root / (row["sha256"] + ".npz"), allow_pickle=False) as entry:
                existing = entry["frames"]
                if existing.shape != (n, 1024):
                    raise ValueError(f"Cached frame shape mismatch: {row['id']}")
                err = float(np.max(np.abs(clean[i, :n] - existing)))
                max_error = max(max_error, err)
                # Different CPU kernels and batch sizes can perturb individual
                # near-zero coordinates. Check every 1024-vector at its own scale.
                strict_misses += int(not np.allclose(clean[i, :n], existing, atol=5e-4, rtol=1e-4))
                delta = np.linalg.norm(clean[i, :n] - existing, axis=1)
                relative = float(np.max(delta / np.maximum(np.linalg.norm(existing, axis=1), 1e-8)))
                if not np.isfinite(relative) or relative > 1e-3:
                    raise ValueError(f"Relative frame mismatch {row['id']}: {relative}")
                max_relative = max(max_relative, relative)
            if not all(np.isfinite(array[i, :n]).all() for array in [clean, *corrupted]):
                raise ValueError(f"Nonfinite features: {row['id']}")
            if row["id"] in train_ids and any(
                np.array_equal(clean[i, :n], array[i, :n]) for array in corrupted
            ):
                raise ValueError(f"Mask failed: {row['id']}")
            lengths.append(n)
            audio_lengths.append(len(x))
            audio_arrays.append(x)
            streams["clean"].append(clean[i, :n].copy())
            for j in range(2):
                streams[f"corrupt{j + 1}"].append(corrupted[j][i, :n].copy())
                streams[f"mask{j + 1}"].append(targets[j][i])
        print(
            f"Extracted {min(start + batch_size, len(ordered))}/{len(ordered)}, max clean error {max_error:.6g}",
            flush=True,
        )
    output.parent.mkdir(parents=True, exist_ok=True)
    temp = output.with_name(output.name + ".tmp.npz")
    np.savez(
        temp,
        ids=[r["id"] for r in ordered],
        lengths=lengths,
        audio_lengths=audio_lengths,
        audio=np.concatenate(audio_arrays),
        **{k: np.concatenate(v) for k, v in streams.items()},
        cache_key=cache_key,
        clean_max_error=max_error,
    )
    temp.replace(output)
    print(
        json.dumps(
            dict(
                output=str(output),
                sha256=sha256(output),
                digit_archive=DIGEST,
                cvc_archive=CVC_DIGEST,
                cache_key=cache_key,
                clean_max_error=max_error,
                max_frame_relative=max_relative,
                strict_misses=strict_misses,
                short_draws=exceptions,
                seconds=time.monotonic() - started,
                peak_rss_kib=resource.getrusage(resource.RUSAGE_SELF).ru_maxrss,
            )
        ),
        flush=True,
    )


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--output", type=Path, default=ROOT / "pairs.npz")
    parser.add_argument("--batch-size", type=int, default=12)
    parser.add_argument("--force", action="store_true")
    args = parser.parse_args()
    if args.batch_size < 1:
        parser.error("--batch-size must be positive")
    prepare(args.output, args.force, args.batch_size)


if __name__ == "__main__":
    main()
