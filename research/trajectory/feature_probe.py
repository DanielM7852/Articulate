"""Inspect unprojected WavLM components under three single-factor perturbations."""

import argparse
import hashlib
import io
import json
import zipfile
from pathlib import Path

import numpy as np
import soundfile as sf
from scipy.signal import resample_poly

from digit_audio import DIGEST
from pilot import DATA, RATE, extract, sha256
from speak_replay import load_audio

OUT = DATA / "component-probe"
STEPS = np.arange(-3, 4)
FACTORS = ("pitch", "local", "global")
DISCOVERY = ("george", "lucas", "theo")
HOLDOUT = ("jackson", "nicolas", "yweweler")


def sources():
    archive = DATA / "fsdd-1.0.10.zip"
    if sha256(archive) != DIGEST:
        raise ValueError("Expected FSDD v1.0.10")
    with zipfile.ZipFile(archive) as z:
        names = {Path(n).stem: n for n in z.namelist() if n.endswith(".wav")}
        for speaker in DISCOVERY + HOLDOUT:
            for digit in (1, 2):
                for take in (0, 1):
                    name = f"{digit}_{speaker}_{take}"
                    x, rate = sf.read(io.BytesIO(z.read(names[name])))
                    if rate != 8000 or x.ndim != 1:
                        raise ValueError("Expected 8 kHz mono")
                    yield name, speaker, resample_poly(x, 2, 1)
    for key, x in load_audio().items():
        if key in ("us", "uk"):
            yield f"speak_{key}", key, x


def pitch_track(samples):
    import parselmouth as pm

    pitch = pm.Sound(samples, RATE).to_pitch(time_step=0.005, pitch_floor=70, pitch_ceiling=420)
    return pitch.xs(), pitch.selected_array["frequency"]


def locate(samples):
    """Four adjacent frame centres nearest the midpoint of the longest voiced run."""
    times, hz = pitch_track(samples)
    starts, stops = np.flatnonzero(np.diff(np.r_[False, hz > 0, False])).reshape(-1, 2).T
    if not len(starts):
        raise ValueError("No voiced samples")
    longest = np.argmax(stops - starts)
    center = (times[starts[longest]] + times[stops[longest] - 1]) / 2
    n = (len(samples) - 400) // 320 + 1
    first = int(np.clip(round((center * RATE - 199.5) / 320 - 1.5), 0, n - 4))
    return first, (first * 320 + 40) / RATE


def resynthesize(x, step):
    import parselmouth as pm
    from parselmouth.praat import call

    sound = pm.Sound(x, RATE)
    model = call(sound, "To Manipulation", 0.005, 70, 420)
    tier = call(model, "Extract pitch tier")
    call(tier, "Multiply frequencies", 0, sound.duration, 2 ** (step / 12))
    call([tier, model], "Replace pitch tier")
    y = call(model, "Get resynthesis (overlap-add)").values[0].copy()
    if y.shape != x.shape:
        raise ValueError("Resynthesis changed duration")
    return y


def rms(x):
    return np.sqrt(np.mean(np.square(x, dtype=float)))


def f0(x, start):
    t, hz = pitch_track(x)
    sel = hz[(t >= start) & (t < start + 0.08) & (hz > 0)]
    if len(sel) < 10:
        raise ValueError("Insufficient voiced samples in target window")
    return float(np.median(sel))


def variants(x, start):
    """Keep whole-clip RMS matched for pitch, and hold the timing mask fixed."""
    t = np.arange(len(x)) / RATE
    edge = np.clip((np.abs(t - start - 0.04) - 0.04) / 0.02, 0, 1)
    window = 0.5 + 0.5 * np.cos(np.pi * edge)
    for factor in FACTORS:
        for step in STEPS:
            if factor == "pitch":
                y = resynthesize(x, int(step))
                y *= rms(x) / rms(y)
            else:
                mask = window if factor == "local" else 1.0
                y = x * 10.0 ** (3 * step * mask / 20)
            if abs(y).max() >= 1:
                raise ValueError("Potential clipping")
            yield factor, int(step), np.asarray(y, dtype="<f4")


def measure():
    import parselmouth

    audio, rows, meta = {}, [], []
    for name, speaker, raw in sources():
        x = np.asarray(raw, dtype=np.float64)
        x *= 0.28 / np.max(np.abs(x))
        first, start = locate(x)
        a = round(start * RATE)
        region = slice(a, a + 1280)
        record = dict(
            name=name,
            speaker=speaker,
            first=first,
            start=start,
            split="find" if speaker in DISCOVERY else "check" if speaker in HOLDOUT else "speak",
            hz=[],
            db=[],
            relativeDb=[],
        )
        for factor, step, y in variants(x, start):
            key = f"{name}-{factor}-{step}"
            audio[key] = y
            rows.append(dict(id=key, sha256=hashlib.sha256(y.tobytes()).hexdigest()))
            record["hz"].append(f0(y, start))
            record["db"].append(float(20 * np.log10(rms(y[region]))))
            record["relativeDb"].append(float(20 * np.log10(rms(y[region]) / rms(y))))
        meta.append(record)
        print(name, np.round(record["hz"][:7], 1), flush=True)
    frames, spec = extract(rows, audio, DATA / "model", OUT / "frames")
    if spec["width"] != 1024 or spec["layer"] != 9:
        raise ValueError("Expected layer 9, width 1024")
    np.savez_compressed(OUT / "probe.npz", **frames)
    (OUT / "meta.json").write_text(
        json.dumps(dict(clips=meta, model=spec, praat=parselmouth.__version__), allow_nan=False)
    )
    print("Finished", len(rows), "variants", flush=True)


def match_level(y, start, target):
    """Restore the window / clip RMS ratio with a smooth local gain."""
    a = round(start * RATE)
    section = slice(a, a + 1280)
    t = np.arange(len(y)) / RATE
    edge = np.clip((np.abs(t - start - 0.04) - 0.04) / 0.02, 0, 1)
    w = 0.5 + 0.5 * np.cos(np.pi * edge)
    # The taper makes the denominator depend on the applied gain.
    low, high = -18.0, 18.0
    for _ in range(28):
        mid = (low + high) / 2
        z = y * 10.0 ** (w * mid / 20)
        if rms(z[section]) / rms(z) < target:
            low = mid
        else:
            high = mid
    z *= rms(y) / rms(z)
    if not np.isclose(rms(z[section]) / rms(z), target, rtol=1e-6) or np.max(abs(z)) >= 1:
        raise ValueError("Local energy control failed")
    return z.astype("<f4")


def matched_check():
    """Second pitch pass with local-to-global energy fixed to the zero-shift control."""
    rows, audio, readings = [], {}, []
    for name, _, raw in sources():
        x = np.asarray(raw, dtype=float)
        x *= 0.28 / np.max(np.abs(x))
        first, start = locate(x)
        a = round(start * RATE)
        base = resynthesize(x, 0)
        ratio = rms(base[a : a + 1280]) / rms(base)
        hz, relative = [], []
        for factor, step, y in variants(x, start):
            if factor != "pitch":
                continue
            z = match_level(y, start, ratio)
            key = f"{name}-{step}"
            rows.append(dict(id=key, sha256=hashlib.sha256(z.tobytes()).hexdigest()))
            audio[key] = z
            hz.append(f0(z, start))
            relative.append(20 * np.log10(rms(z[a : a + 1280]) / rms(z)))
        readings.append((name, first, hz, relative))
    frames, _ = extract(rows, audio, DATA / "model", OUT / "frames")
    y = np.array(
        [
            [frames[f"{name}-{step}"][i : i + 4].mean(axis=0, dtype=float) for step in STEPS]
            for name, i, _, _ in readings
        ]
    )
    np.savez_compressed(
        OUT / "matched.npz",
        y=y,
        names=[r[0] for r in readings],
        hz=[r[2] for r in readings],
        relative=[r[3] for r in readings],
    )


def unpack(meta, frames):
    # Each record has three ordered sweeps. All values are before any projection.
    clips = meta["clips"]
    means, spread, examples = [], [], []
    for rec in clips:
        name, i = rec["name"], rec["first"]
        curves = np.stack([[frames[f"{name}-{factor}-{int(step)}"] for step in STEPS] for factor in FACTORS])
        if not np.array_equal(curves[1, 3], curves[2, 3]):
            raise ValueError("Gain baselines should be the same input")
        means.append(curves[:, :, i : i + 4].mean(axis=2, dtype=float))
        if rec["split"] == "find":
            spread.append(curves[1, 3])
        if rec["split"] == "speak":
            examples.append(curves)
    return np.stack(means), np.vstack(spread).std(axis=0, dtype=float), examples


def axes(meta):
    hz, db = [np.array([c[k] for c in meta["clips"]]).reshape(-1, 3, 7) for k in ["hz", "db"]]
    x = db - db[:, :, 3:4]
    x[:, 0] = 12 * np.log2(hz[:, 0] / hz[:, 0, 3:4])
    return x


def analyze(meta, means, scale):
    from probe_stats import rank_components, response

    clips = meta["clips"]
    ids = np.array([c["speaker"] for c in clips])
    split = np.array([c["split"] for c in clips])
    find, check = split == "find", split == "check"
    x = axes(meta)
    rankings = []
    for j, factor in enumerate(FACTORS):
        r, slope = response(x[:, j], means[:, j])
        order, score = rank_components(r[find], slope[find], ids[find], scale)
        # Report the signed change in units of ordinary between-frame variation.
        delta = (means[:, j, -1] - means[:, j, 0]) / scale
        clean = np.nan_to_num(r)
        test_sign = np.sign(slope[find].mean(0))
        agree = (np.sign(slope[check]) == test_sign).sum(0)
        summary = dict(
            order=order,
            score=score,
            findR=clean[find].mean(0),
            checkR=clean[check].mean(0),
            findDelta=delta[find].mean(0),
            checkDelta=delta[check].mean(0),
            agree=agree,
        )
        rankings.append(summary)
        print(factor, "top dimension, discovery r, check r, check delta, agreement, speak r")
        for d in order[:5]:
            print(
                d,
                *(round(float(summary[k][d]), 4) for k in ("findR", "checkR", "checkDelta", "agree")),
                np.round(r[split == "speak", d], 3),
            )
        print(
            "check recordings, vector change (min/median/max)",
            np.percentile(
                np.linalg.norm(means[check, j, -1] - means[check, j, 0], axis=1)
                / np.linalg.norm(means[check, j, 3], axis=1),
                [0, 50, 100],
            ),
        )
    return rankings


def inspect():
    meta = json.loads((OUT / "meta.json").read_text())
    with np.load(OUT / "probe.npz") as frames:
        y, sd, ex = unpack(meta, frames)
    scores = analyze(meta, y, sd)
    print("pitch target error (semitones)", np.percentile(abs(axes(meta)[:, 0] - STEPS), [50, 95, 100]))
    hz, rel = [np.array([c[k] for c in meta["clips"]]).reshape(-1, 3, 7) for k in ["hz", "relativeDb"]]
    print("level drift under pitch", np.percentile(abs(rel[:, 0] - rel[:, 0, 3:4]), [50, 95, 100]))
    print(
        "pitch drift under local", np.percentile(abs(12 * np.log2(hz[:, 1] / hz[:, 1, 3:4])), [50, 95, 100])
    )
    mask = np.array([c["split"] == "check" for c in meta["clips"]])
    print(
        "check recordings, zero-shift resynthesis change (min/median/max)",
        np.percentile(
            np.linalg.norm(y[mask, 0, 3] - y[mask, 1, 3], axis=1) / np.linalg.norm(y[mask, 1, 3], axis=1),
            [0, 50, 100],
        ),
    )
    with np.load(OUT / "matched.npz") as matched:
        from probe_stats import response

        if matched["names"].tolist() != [c["name"] for c in meta["clips"]]:
            raise ValueError("Mismatched pitch controls")
        if np.ptp(matched["relative"], axis=1).max() > 1e-4:
            raise ValueError("Relative levels drifted in matched check")
        pitch = 12 * np.log2(matched["hz"] / matched["hz"][:, 3:4])
        r, _ = response(pitch, matched["y"])
        scores[0]["matchedR"] = np.nan_to_num(r[mask]).mean(0)
        scores[0]["matchedDelta"] = ((matched["y"][mask, -1] - matched["y"][mask, 0]) / sd).mean(0)
        print(
            "energy-matched pitch control",
            np.ptp(matched["relative"], axis=1).max(),
            np.percentile(abs(pitch - STEPS), [50, 95, 100]),
        )
        for d in scores[0]["order"][:3]:
            print(d, scores[0]["matchedR"][d], scores[0]["matchedDelta"][d], r[-2:, d])
    return meta, y, sd, ex, scores


def export(directory):
    import base64
    import csv
    from speak_replay import wav_url

    meta, y, sd, examples, scores = inspect()
    directory.mkdir(exist_ok=True, parents=True)
    with (directory / "Component-sweep.csv").open("w", newline="") as f:
        table = csv.writer(f)
        keys = ["score", "findR", "checkR", "findDelta", "checkDelta", "agree", "matchedR", "matchedDelta"]
        table.writerow(["factor", "index_0_based", "rank", "reference_sd", *keys])
        for factor, s in zip(FACTORS, scores, strict=True):
            for i, d in enumerate(s["order"]):
                table.writerow([factor, d, i + 1, sd[d], *[s[k][d] if k in s else "" for k in keys]])

    def encode(a, dtype="<f4"):
        return base64.b64encode(np.asarray(a, dtype=dtype).tobytes()).decode("ascii")

    recordings = []
    for key, x in load_audio().items():
        if key in ("us", "uk"):
            x = x.astype(float)
            x *= 0.28 / np.max(abs(x))
            _, start = locate(x)
            recordings.append([wav_url(y) for _, _, y in variants(x, start)])
    body = dict(
        clips=meta["clips"],
        means=encode(y, "<f8"),
        sd=sd.tolist(),
        audio=recordings,
        traces=[encode(a) for a in examples],
        lengths=[a.shape[2] for a in examples],
        stats=[{k: v.tolist() for k, v in s.items()} for s in scores],
    )
    marker = "/*PROBE*/ null"
    html = Path(__file__).with_name("feature_probe.html").read_text(encoding="utf-8")
    if html.count(marker) != 1:
        raise ValueError("Expected a single data marker")
    html = html.replace(
        marker, json.dumps(body, allow_nan=False, separators=(",", ":")).replace("<", r"\u003c")
    )
    (directory / "Components.html").write_text(html, encoding="utf-8")


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--output", type=Path, default=OUT)
    parser.add_argument("--render-only", action="store_true")
    args = parser.parse_args()
    if not args.render_only:
        measure()
        matched_check()
    export(args.output)
