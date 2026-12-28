"""Export an offline, synchronized comparison of smoothness experiment paths."""

import base64
import io
import json
from pathlib import Path
import wave

import numpy as np

METHODS = ("A", "B", "C", "D", "A-filter")


def _audio_url(audio):
    """Encode mono float samples as a deterministic 16 kHz PCM WAV."""
    samples = np.asarray(audio)
    if samples.ndim != 1 or not samples.size or not np.isfinite(samples).all():
        raise ValueError("Audio must be a finite, nonempty mono sample array")
    pcm = np.round(np.clip(samples, -1, 1) * 32767).astype("<i2")
    output = io.BytesIO()
    with wave.open(output, "wb") as wav:
        wav.setnchannels(1)
        wav.setsampwidth(2)
        wav.setframerate(16000)
        wav.writeframes(pcm.tobytes())
    return "data:audio/wav;base64," + base64.b64encode(output.getvalue()).decode("ascii")


def export(output, examples):
    """Write a self-contained replay. Display values use a common global scale.

    ``examples`` contains id, label, detail, mono 16 kHz audio, five displays
    of standardized 3D frames, and Boolean stable and event frame vectors.
    Frame centers occur at 12.5 ms + 20 ms * frame index.
    """
    if not examples:
        raise ValueError("At least one example is required")
    data = []
    ids = set()
    maximum = np.zeros(3)
    max_seconds = 0.0
    for example in examples:
        ident, label, detail = (example[key] for key in ("id", "label", "detail"))
        if not all(isinstance(value, str) for value in (ident, label, detail)) or not ident:
            raise ValueError("Example id, label, and detail must be strings")
        if ident in ids:
            raise ValueError("Example ids must be distinct")
        ids.add(ident)
        audio = np.asarray(example["audio"])
        url = _audio_url(audio)
        displays = example["displays"]
        if set(displays) != set(METHODS):
            raise ValueError("Every example must supply all five methods")
        paths = {}
        nframes = None
        for method in METHODS:
            path = np.asarray(displays[method], dtype=float)
            if path.ndim != 2 or path.shape[1] != 3 or not len(path) or not np.isfinite(path).all():
                raise ValueError("Each display must contain finite frames with three channels")
            if nframes is not None and nframes != len(path):
                raise ValueError("All methods must have the same frame count")
            nframes = len(path)
            maximum = np.maximum(maximum, np.max(np.abs(path), axis=0))
            paths[method] = path.tolist()
        flags = {}
        for name in ("stable", "event"):
            flag = np.asarray(example[name])
            if flag.shape != (nframes,) or flag.dtype != np.bool_:
                raise ValueError(f"{name} must be a Boolean vector with one value per frame")
            flags[name] = flag.tolist()
        duration = len(audio) / 16000
        if 0.0125 + 0.02 * (nframes - 1) > duration:
            raise ValueError("Frame centers must fit within audio duration")
        max_seconds = max(max_seconds, duration)
        data.append(dict(id=ident, label=label, detail=detail, audio=url, duration=duration,
                         displays=paths, **flags))
    payload = dict(examples=data, extent=np.maximum(maximum, 1e-6).tolist(), seconds=max_seconds)
    # Escape the HTML raw-text end tag and Unicode line separators in embedded JSON.
    encoded = json.dumps(payload, ensure_ascii=True, allow_nan=False, separators=(",", ":"))
    encoded = encoded.replace("&", "\\u0026").replace("<", "\\u003c").replace(">", "\\u003e")
    template = Path(__file__).with_name("smooth_replay.html").read_text(encoding="utf-8")
    if template.count("__REPLAY_DATA__") != 1:
        raise ValueError("Replay template must contain exactly one data placeholder")
    output = Path(output)
    output.parent.mkdir(parents=True, exist_ok=True)
    output.write_text(template.replace("__REPLAY_DATA__", encoded), encoding="utf-8")
