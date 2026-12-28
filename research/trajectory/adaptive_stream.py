"""Offline CPU prefix replay; run `python adaptive_stream.py` with local caches.

Writes adaptive/stream.csv (one row per frame/configuration) and
adaptive/stream_summary.csv (pooled frames per configuration). Times are ms;
RTF is total measured compute divided by audio duration per clip. This is a
single-server simulation, not a real-time microphone benchmark; alignment and
its delay are excluded. Whole clip is the frozen reference, not a causal method.
"""

import argparse
import csv
import hashlib
import json
import time
from itertools import product

import numpy as np
import torch

from many_words import split
from pilot import Assets, DATA, LAYER, RATE
from smooth_data import ROOT, inventory
from smooth_run import display, ready, restore, unpack
from smooth_train import predict
from speak_replay import load_audio


def batches(length, width, hop, batch, lookahead):
    """Yield frame range and available sample count, flushing at clip end."""
    n = 1 + (length - width) // hop
    if n <= 0 or batch <= 0 or lookahead < 0:
        raise ValueError("Invalid geometry or configuration")
    for start in range(0, n, batch):
        end = min(start + batch, n)
        stop = length if end == n else min(length, (end - 1 + lookahead) * hop + width)
        if stop == length:
            yield start, n, length
            return
        yield start, end, stop


def queue(ready_ms, previous_ms, compute_ms):
    return max(ready_ms, previous_ms) + compute_ms


def simulate(samples, width, hop, batch, lookahead, encode, project, whole, target, clock=time.monotonic):
    rows, previous, total = [], 0.0, 0.0
    n = len(whole)
    for start, end, stop in batches(len(samples), width, hop, batch, lookahead):
        t = clock()
        features = encode(samples[:stop])
        wav_ms = (clock() - t) * 1000
        t = clock()
        coords = project(features)
        head_ms = (clock() - t) * 1000
        if len(features) != 1 + (stop - width) // hop or len(coords) != len(features):
            raise ValueError("Unexpected prefix frame count")
        if stop == len(samples):
            np.testing.assert_allclose(features, whole, rtol=1e-4, atol=1e-4)
        ready_ms = stop * 1000 / RATE
        total += wav_ms + head_ms
        previous = queue(ready_ms, previous, wav_ms + head_ms)
        for i in range(start, end):
            a, b = features[i], whole[i]
            denom = np.linalg.norm(a) * np.linalg.norm(b)
            if denom == 0:
                raise ValueError("Zero feature norm")
            center = (i * hop + (width - 1) / 2) * 1000 / RATE
            row = dict(
                frame=i,
                prefix_samples=stop,
                buffer_ms=ready_ms - center,
                wavlm_ms=wav_ms,
                head_ms=head_ms,
                latency_ms=previous - center,
                cosine=float(a @ b / denom),
            )
            row.update({f"mae_{j}": float(abs(coords[i, j] - target[i, j])) for j in range(3)})
            row.update({f"coord_{j}": float(coords[i, j]) for j in range(3)})
            rows.append(row)
    if len(rows) != n:
        raise ValueError("Incomplete flush")
    return rows, total / (len(samples) * 1000 / RATE)


def summarize(rows):
    result = dict(frames=len(rows), clips=len({r["clip"] for r in rows}))
    for field in ("buffer_ms", "wavlm_ms", "head_ms", "latency_ms"):
        result.update({f"{field}_p{p}": float(np.percentile([r[field] for r in rows], p)) for p in (50, 95)})
    for field in ("cosine", "mae_0", "mae_1", "mae_2"):
        result[field + "_mean"] = float(np.mean([r[field] for r in rows]))
    by_clip = {r["clip"]: r["rtf"] for r in rows}
    result["rtf_mean"] = float(np.mean(list(by_clip.values())))
    result["rtf_p95"] = float(np.percentile(list(by_clip.values()), 95))
    return result


def write_csv(path, rows):
    tmp = path.with_suffix(".tmp")
    with tmp.open("w", newline="") as f:
        writer = csv.DictWriter(f, fieldnames=list(rows[0]))
        writer.writeheader()
        writer.writerows(rows)
    tmp.replace(path)


def main():
    from transformers import Wav2Vec2FeatureExtractor, WavLMModel

    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--threads", type=int, default=1)
    parser.add_argument("--gate", action="store_true")
    args = parser.parse_args()
    from adaptive_eval import past_observation, weights, apply_filter
    from adaptive_run import study

    tau = next(f["thresholds"][0] for f in study() if f["held"] == "female")
    torch.set_num_threads(args.threads)
    audio = {"speak-" + k: v for k, v in load_audio().items()}
    rows, cvc_audio, _, _ = inventory()
    _, _, val = split(json.loads((DATA / "cvc/manifest.json").read_text()))
    selected = [r for r in val if r["speaker"] == "female" and r["prompt"] in ("puk", "tuk", "kal", "tal")]
    if len(selected) != 8 or len({(r["speed"], r["prompt"]) for r in selected}) != 8:
        raise ValueError("Unexpected CVC selection")
    audio.update({r["id"]: cvc_audio[r["id"]] for r in selected})
    cached = unpack("pairs.npz", ["clean"])["clean"]
    whole = {r["id"]: cached[r["id"]] for r in selected}
    speak_cache = DATA / "speak/frames"
    for key, samples in audio.items():
        if key.startswith("speak-"):
            digest = hashlib.sha256(samples.tobytes()).hexdigest()
            matches = list(speak_cache.glob(f"*/{digest}.npz"))
            if len(matches) != 1:
                raise ValueError(f"Expected one cached Speak feature for {key}")
            with np.load(matches[0], allow_pickle=False) as f:
                whole[key] = f["frames"]
    folder = ROOT / "runs/cvc-female-11"
    if not ready(folder, "A") or not ready(folder, "warm"):
        raise ValueError("Missing checkpoints")
    with np.load(folder / "prep.npz", allow_pickle=False) as f:
        prep = dict(f)
    from pilot import sha256

    if sha256(folder / "prep.npz") != json.loads((folder / "warm.json").read_text())["log"]["prep"]:
        raise ValueError("Preprocessing checksum mismatch")
    head = restore(folder, "A")

    def project(features):
        return display(predict(head, [features], prep["mean"], prep["std"]), prep)[0]

    assets = Assets(DATA / "model")
    assets.check_model("wavlm")
    path = assets.wavlm_directory()
    processor = Wav2Vec2FeatureExtractor.from_pretrained(path, local_files_only=True)
    model = WavLMModel.from_pretrained(path, local_files_only=True).eval()
    if not model.config.do_stable_layer_norm:
        raise ValueError("Expected stable layer norm")
    model.encoder.layers = model.encoder.layers[:LAYER]
    model.encoder.layer_norm = torch.nn.Identity()
    width, hop = 1, 1
    for kernel, stride in zip(model.config.conv_kernel, model.config.conv_stride, strict=True):
        width += (kernel - 1) * hop
        hop *= stride

    def encode(samples):
        with torch.inference_mode():
            return (
                model(**processor(samples, sampling_rate=RATE, return_tensors="pt"))
                .last_hidden_state[0]
                .numpy()
            )

    # Compare to a whole pass through the identical CPU kernels. The reference
    # cache used padded batches. Check relative L2 error on every clean frame.
    max_error = 0.0
    for key, samples in audio.items():
        fresh = encode(samples)
        cached_clip = whole[key]
        if fresh.shape != cached_clip.shape or not np.isfinite(fresh).all():
            raise ValueError("Invalid whole-clip input")
        error = np.linalg.norm(fresh - cached_clip, axis=1) / np.maximum(
            np.linalg.norm(cached_clip, axis=1), 1e-8
        )
        max_error = max(max_error, float(error.max()))
        if not np.all(error < 0.001):
            raise ValueError(f"Full clip disagreement on {key}")
        whole[key] = fresh
    print("Maximum relative discrepancy with offline cache", max_error, flush=True)
    # Separate warmup is excluded from all timings.
    first = next(iter(audio.values()))
    project(encode(first))
    all_rows, summaries = [], []
    for batch, lookahead in product((2, 4), (0, 2, 4)):
        group = []
        for clip, samples in audio.items():
            target = project(whole[clip])
            result, rtf = simulate(
                samples, width, hop, batch, lookahead, encode, project, whole[clip], target
            )
            if args.gate:
                gate = 0.5 * weights(past_observation(samples), tau, 0)
                online = np.array([[r[f"coord_{j}"] for j in range(3)] for r in result])
                errors = np.abs(apply_filter(online, gate) - apply_filter(target, gate))
                for r, err in zip(result, errors, strict=True):
                    r.update({f"filtered_{j}": float(err[j]) for j in range(3)})
            group.extend(
                dict(method="prefix", batch=batch, lookahead=lookahead, clip=clip, **r, rtf=rtf)
                for r in result
            )
        all_rows.extend(group)
        total_audio = sum(map(len, audio.values()))
        rtf = sum(r["rtf"] * len(audio[r["clip"]]) for r in group if r["frame"] == 0) / total_audio
        summaries.append(
            dict(
                method="prefix",
                threads=args.threads,
                batch=batch,
                lookahead=lookahead,
                aggregate_rtf=rtf,
                **summarize(group),
            )
        )
        if args.gate:
            for j in range(3):
                summaries[-1][f"filtered_mae_{j}"] = float(np.mean([r[f"filtered_{j}"] for r in group]))
        print(batch, lookahead, rtf, flush=True)
    out = DATA / "adaptive" / (f"stream-{args.threads}" + ("-gate" if args.gate else ""))
    out.mkdir(parents=True, exist_ok=True)
    write_csv(out / "stream.csv", all_rows)
    write_csv(out / "stream_summary.csv", summaries)


if __name__ == "__main__":
    main()
