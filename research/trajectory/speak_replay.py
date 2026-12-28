"""Build a portable, offline 'speak' comparison from pinned public recordings."""

import argparse
import base64
import hashlib
import io
import json
import subprocess
import time
import urllib.request
from pathlib import Path

import numpy as np
import soundfile as sf

from pilot import Assets, DATA, LAYER, RATE, extract, prepare
from speak_alignment import offline_progress, progress, project

HERE = Path(__file__).resolve().parent
CACHE = DATA / "speak"
# Relative URL on upload.wikimedia.org/wikipedia/commons, SHA-256, crop in ms.
SOURCES = {
    "us": (
        "0/0d/En-us-speak.ogg",
        "add10fbc8ea138211b608b94e91030b22abcb2fc2ec3557020d4e517ff1452bd",
        210,
        750,
    ),
    "uk": (
        "4/40/En-uk-to_speak.ogg",
        "62ec9aea2c89b56feb4b7b09a32d0d38cda9ac94f07fdf2c1359bbd51f453664",
        390,
        960,
    ),
    "seek": (
        "6/6f/En-us-seek.ogg",
        "02c8cd6557b0a4b8b0220e7b5bda7b6885c3af4d5f98c0e92c884deb2e7ac562",
        50,
        550,
    ),
}


def load_audio(fetch=False):
    raw = CACHE / "raw"
    raw.mkdir(parents=True, exist_ok=True)
    audio = {}
    for key in ("us", "uk", "slow", "seek"):
        url, digest, start, end = SOURCES["us" if key == "slow" else key]
        path = raw / Path(url).name
        if fetch and not path.exists():
            with urllib.request.urlopen(
                "https://upload.wikimedia.org/wikipedia/commons/" + url, timeout=30
            ) as r:
                data = r.read()
            if hashlib.sha256(data).hexdigest() != digest:
                raise ValueError(f"Unexpected download for {key}")
            path.write_bytes(data)
        if hashlib.sha256(path.read_bytes()).hexdigest() != digest:
            raise ValueError(f"Unexpected recording at {path}")
        filters = f"asetpts=N/SR/TB,atrim=start={start / 1000}:end={end / 1000},asetpts=PTS-STARTPTS,aresample={RATE},highpass=f=75"
        if key == "slow":
            filters += ",atempo=0.68"
        pcm = subprocess.check_output(
            [
                "ffmpeg",
                "-nostdin",
                "-v",
                "error",
                "-i",
                str(path),
                "-af",
                filters,
                "-ac",
                "1",
                "-ar",
                str(RATE),
                "-f",
                "f32le",
                "-",
            ]
        )
        x = np.frombuffer(pcm, dtype="<f4")
        x = x * (0.92 / np.max(np.abs(x)))
        fade = np.linspace(0, 1, RATE // 200)
        x[: len(fade)] *= fade
        x[-len(fade) :] *= fade[::-1]
        audio[key] = np.rint(x * 32768).astype("<i2").astype(np.float32) / 32768
    return audio


def cues(samples):
    """Inspect 10 ms bins for a quiet gap between sustained hiss and vowel.

    Thresholds are exploratory, chosen on this tiny set. A release-like sound
    after the vowel is optional. Neither signal identifies a phone by itself.
    """
    step = RATE // 100
    unknown = dict(status="uncertain", gap=None, sEnd=None, vowel=None, k=None)
    if len(samples) < step * 10:
        return unknown
    bins = samples[: len(samples) // step * step].reshape(-1, step)
    rms = bins.std(axis=1)
    if rms.max() < 1e-5:
        return unknown
    db = 20 * np.log10(np.maximum(rms / rms.max(), 1e-7))
    crossings = (np.diff(np.signbit(bins), axis=1)).mean(axis=1)
    hiss = (crossings > 0.43) & (db > -22)
    voiced = (crossings < 0.23) & (db > -12)
    starts = np.flatnonzero(voiced[:-2] & voiced[1:-1] & voiced[2:])
    if not starts.size:
        return unknown
    v = int(starts[0])
    s = np.flatnonzero(hiss[:v])
    if len(s) < 3:
        return unknown
    end = int(s[-1]) + 1
    quiet = db[end:v] < -23
    edges = np.flatnonzero(np.diff(np.r_[False, quiet, False]))
    gap = int((edges[1::2] - edges[::2]).max(initial=0)) * 10
    state = "gap" if 30 <= gap <= 160 else "continuous" if gap <= 10 and v - end <= 3 else "uncertain"
    # Find a noisy release only after the last strong, low-crossing vowel bin.
    last = int(np.flatnonzero(voiced)[-1])
    noise = (crossings > 0.27) & (db > -26) & (np.arange(len(db)) >= last + 4)
    release = np.flatnonzero(noise[:-1] & noise[1:])
    return dict(
        status=state, gap=gap, sEnd=end * 10, vowel=v * 10, k=int(release[0]) * 10 if release.size else None
    )


def wav_url(samples):
    stream = io.BytesIO()
    sf.write(stream, samples, RATE, format="WAV", subtype="PCM_16")
    return "data:audio/wav;base64," + base64.b64encode(stream.getvalue()).decode()


def chunks(samples, width, hop, batch=4, lookahead=4):
    """Release batches of frames from successively longer prefixes of this short word."""
    n = 1 + (len(samples) - width) // hop
    for first in range(0, n, batch):
        end = min(first + batch, n)
        stop = min(len(samples), (end - 1 + lookahead) * hop + width)
        yield first, end, samples[:stop]


def replay(audio, whole):
    import torch
    from transformers import WavLMModel, Wav2Vec2FeatureExtractor

    path = Assets(DATA / "model").wavlm_directory()
    processor = Wav2Vec2FeatureExtractor.from_pretrained(path, local_files_only=True)
    model = WavLMModel.from_pretrained(path, local_files_only=True).eval()
    # Match hidden_states[9] before the stable-layer-norm encoder's final norm.
    # Stop after block 9 to avoid computing the unused deeper blocks.
    if not model.config.do_stable_layer_norm:
        raise ValueError("Replay expects WavLM Large with stable layer norm")
    model.encoder.layers = model.encoder.layers[:LAYER]
    model.encoder.layer_norm = torch.nn.Identity()
    width, hop = 1, 1
    for kernel, stride in zip(model.config.conv_kernel, model.config.conv_stride, strict=True):
        width += (kernel - 1) * hop
        hop *= stride
    frames, metrics = {}, {}
    with torch.inference_mode():
        for key, x in audio.items():
            parts, cost, delay = [], [], []
            for start, end, prefix in chunks(x, width, hop):
                t0 = time.perf_counter()
                inputs = processor(prefix, sampling_rate=RATE, return_tensors="pt")
                out = model(**inputs).last_hidden_state[0].numpy()
                cost.append((time.perf_counter() - t0) * 1000)
                parts.append(out[start:end].copy())
                delay.extend((len(prefix) - (np.arange(start, end) * hop + (width - 1) / 2)) * 1000 / RATE)
            np.testing.assert_allclose(out, whole[key], rtol=1e-4, atol=1e-4)
            a, b = np.vstack(parts), whole[key]
            frames[key] = a
            cos = (a * b).sum(1) / (np.linalg.norm(a, axis=1) * np.linalg.norm(b, axis=1))
            metrics[key] = dict(
                cosine=round(float(cos.mean()), 4),
                bufferMs=np.percentile(delay, [50, 95]).round(2).tolist(),
                encoderMs=np.percentile(cost, [50, 95]).round(2).tolist(),
            )
    return frames, metrics, (width - 1) * 500 / RATE, hop * 1000 / RATE


def display_error(reference, query, matched):
    """Compare the same overlapping frames in both views, in display units."""
    count = min(len(reference), len(query))

    def error(target):
        return np.mean(np.abs(query[:count] - target), axis=0).round(4).tolist()

    return dict(count=count, time=error(reference[:count]), progress=error(reference[matched[:count]]))


def build(audio):
    rows = [dict(id=k, sha256=hashlib.sha256(x.tobytes()).hexdigest()) for k, x in audio.items()]
    whole, spec = extract(rows, audio, DATA / "model", CACHE / "frames")
    frames, metrics, offset, hop = replay(audio, whole)
    ref = frames["us"]
    coords = project([ref, frames["uk"]], list(frames.values()))
    clips = {}
    for (key, x), z in zip(audio.items(), coords, strict=True):
        query = frames[key]
        online = progress(ref, query)
        offline = offline_progress(ref, query)
        metrics[key]["alignmentMaeMs"] = round(float(np.mean(abs(online - offline)) * hop), 2)
        metrics[key]["display"] = display_error(coords[0], z, online)
        clips[key] = dict(
            duration=round(1000 * len(x) / RATE),
            audio=wav_url(x),
            xyz=z.round(5).tolist(),
            cues=cues(x),
            progress=online.tolist(),
            offline=offline.tolist(),
            metrics=metrics[key],
        )
    return dict(
        clips=clips,
        offset=round(offset, 3),
        hop=hop,
        width=spec["width"],
        revision=spec["revision"],
        layer=spec["layer"],
    )


def render(data):
    html = (HERE / "speak.html").read_text(encoding="utf-8")
    marker = "/*REPLAY_DATA*/ null"
    if html.count(marker) != 1:
        raise ValueError("Expected one data placeholder in speak.html")
    return html.replace(marker, json.dumps(data, allow_nan=False).replace("<", r"\u003c"))


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--fetch", action="store_true", help="download missing public recordings")
    parser.add_argument("--prepare", action="store_true", help="download the pinned WavLM checkpoint")
    parser.add_argument("--render-only", action="store_true", help="use the last local replay export")
    parser.add_argument("--output", type=Path, default=CACHE / "Speak.html")
    args = parser.parse_args()
    cache = CACHE / "replay.json"
    if not args.render_only:
        if args.prepare:
            prepare(DATA / "model")
        payload = build(load_audio(args.fetch))
        cache.write_text(json.dumps(payload, allow_nan=False))
    data = json.loads(cache.read_text())
    for key, c in data["clips"].items():
        print(key, c["duration"], c["cues"], c["metrics"])
    args.output.parent.mkdir(parents=True, exist_ok=True)
    args.output.write_text(render(data), encoding="utf-8")
    print(args.output)


if __name__ == "__main__":
    main()
