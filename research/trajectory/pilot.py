"""Offline UCLA inventory and matched cross-speaker pilot. Never reads learner audio."""

import argparse
import csv
import hashlib
import io
import json
import re
import sys
import wave
import zipfile
from collections import Counter, defaultdict
from pathlib import Path

import numpy as np
from abx import evaluate

ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT / "services/articulation"))
from articulate_models.assets import Assets  # noqa: E402
from articulate_models.prepare import LOCK, download, sha256  # noqa: E402

DATA = ROOT / ".data/trajectory"
CV = re.compile(r"(b|d|g|p|t|k|m|n|s|Z|sh|SH|f|V|th|TH|j|ch)(a|ee|oo)\.(\d+)\.(peg|jb|bh|bps)")
CVC = re.compile(r"data/(female|male)/([a-z])([aiu])([a-z])/(fast|slow)/repno_(\d+)\.wav")
RATE = 16000
LAYER = 9


def write(path, value):
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(json.dumps(value, indent=2, sort_keys=True, allow_nan=False) + "\n")


def prepare(directory):
    spec = LOCK["wavlm"]
    entries = {}
    for name in spec["files"]:
        key = "wavlm/" + name
        url = f"https://huggingface.co/{spec['repository']}/resolve/{spec['revision']}/{name}"
        entries[key] = dict(path=key, **download(url, directory / key, spec["sha256"].get(name)))
    write(directory / "manifest.json", dict(models=dict(wavlm=spec), artifacts=entries))


def decode(payload, corpus):
    if corpus == "cvc":
        with wave.open(io.BytesIO(payload)) as wav:
            if wav.getparams()[:3] != (1, 2, RATE):
                raise ValueError("Expected mono 16 kHz PCM16")
            payload = wav.readframes(wav.getnframes())
            if len(payload) != 2 * wav.getnframes():
                raise ValueError("Truncated WAV")
    elif payload.startswith(b"RIFF"):
        raise ValueError("Expected headerless CV data")
    if not payload or len(payload) % 2:
        raise ValueError("Empty or incomplete PCM16 samples")
    return np.frombuffer(payload, dtype=">i2" if corpus == "cv" else "<i2").astype(np.float32) / 32768


def inventory(source, corpus):
    rows, audio, issues = [], {}, []
    seen = {}

    def add(path, payload):
        if corpus == "cv":
            match = CV.fullmatch(Path(path).name)
            if not match or Path(path).parent.name != Path(path).name.split(".")[0]:
                raise ValueError("Expected case-sensitive CV/CV.n.SU")
            onset, vowel, rep, speaker = match.groups()
            end = speed = ""
        else:
            match = CVC.fullmatch(path)
            if not match:
                raise ValueError("Unexpected CVC member")
            speaker, onset, vowel, end, speed, rep = match.groups()
        samples = decode(payload, corpus)
        if len(samples) < 400 or not np.any(samples):
            raise ValueError("Too short or silent")
        prompt = onset + vowel + end
        key = f"{speaker}-{prompt}-{speed}-{int(rep)}"
        digest = hashlib.sha256(payload).hexdigest()
        pcm = hashlib.sha256(samples.astype("<f4", copy=False).tobytes()).hexdigest()
        if key in audio or pcm in seen:
            raise ValueError(f"Duplicate ID or decoded audio of {seen.get(pcm, key)}")
        seen[pcm] = key
        audio[key] = samples
        rows.append(
            dict(
                id=key,
                speaker=speaker,
                consonant=onset,
                vowel=vowel,
                coda=end,
                prompt=prompt,
                speed=speed,
                repetition=int(rep),
                path=path,
                sha256=digest,
                samples_sha256=pcm,
                seconds=len(samples) / RATE,
                annotation="UCLA filename",
            )
        )

    def process(path, data):
        try:
            add(path, data)
        except (ValueError, EOFError, wave.Error) as exc:
            issues.append([path, str(exc)])

    if corpus == "cv":
        if not source.is_dir():
            raise ValueError("CV requires an unpacked directory of raw CV files, not the CVC ZIP")
        for path in sorted(source.rglob("*")):
            if path.is_file():
                process(path.relative_to(source).as_posix(), path.read_bytes())
    else:
        with zipfile.ZipFile(source) as archive:
            for info in sorted(archive.infolist(), key=lambda m: m.filename):
                if info.filename.lower().endswith(".wav"):
                    process(info.filename, archive.read(info))
    if not rows:
        raise ValueError(f"No usable {corpus} recordings. Check source. {issues[:2]}")
    return rows, audio, issues


def select(rows, corpus, speed):
    prompts, count, speakers = (("ba", "pa"), 8, 4) if corpus == "cv" else (("puk", "tuk"), 5, 2)
    chosen = [r for r in rows if r["prompt"] in prompts and r["speed"] == speed]
    groups = defaultdict(list)
    for row in chosen:
        groups[row["speaker"], row["prompt"]].append(row)
    if (
        len(groups) != len(prompts) * speakers
        or len({s for s, _ in groups}) != speakers
        or min(map(len, groups.values())) < count
    ):
        raise ValueError(f"Incomplete matched subset for {prompts}")
    # Keep an equal number per cell even when extra takes are present.
    return [
        r for cell in sorted(groups) for r in sorted(groups[cell], key=lambda r: r["repetition"])[:count]
    ]


def extract(rows, audio, model_dir, cache):
    import torch
    import transformers
    from transformers import WavLMModel, Wav2Vec2FeatureExtractor

    assets = Assets(model_dir)
    assets.check_model("wavlm")
    path = assets.wavlm_directory()
    spec = dict(
        revision=LOCK["wavlm"]["revision"],
        checkpoint=LOCK["wavlm"]["repository"],
        layer=LAYER,
        sample_rate=RATE,
        context="whole clip, offline",
        preprocessing="Wav2Vec2FeatureExtractor, normalize per clip, no padding",
        transformers=transformers.__version__,
        torch=str(torch.__version__),
        asset_hashes={
            f: entry["sha256"]
            for f, entry in assets.manifest()["artifacts"].items()
            if f.startswith("wavlm/")
        },
    )
    tag = hashlib.sha256(json.dumps(spec, sort_keys=True).encode()).hexdigest()
    cache = cache / tag
    cache.mkdir(parents=True, exist_ok=True)
    model = None
    features = {}
    for row in rows:
        dest = cache / (row["sha256"] + ".npz")
        if not dest.exists():
            if model is None:
                processor = Wav2Vec2FeatureExtractor.from_pretrained(path, local_files_only=True)
                model = WavLMModel.from_pretrained(path, local_files_only=True).eval()
                width, hop = 1, 1
                for kernel, stride in zip(model.config.conv_kernel, model.config.conv_stride, strict=True):
                    width += (kernel - 1) * hop
                    hop *= stride
                captured = []
                hook = model.encoder.layers[LAYER - 1].register_forward_hook(
                    lambda module, args, out: captured.append(out[0])
                )
            samples = audio[row["id"]]
            inputs = processor(samples, sampling_rate=RATE, return_tensors="pt")
            with torch.inference_mode():
                states = model(**inputs, output_hidden_states=True).hidden_states
                if captured:
                    torch.testing.assert_close(states[LAYER], captured.pop())
                    hook.remove()
                frames = states[LAYER][0].numpy()
            if len(frames) != 1 + (len(samples) - width) // hop:
                raise ValueError("Frame count differs from convolution geometry")
            centers = (np.arange(len(frames)) * hop + (width - 1) / 2) / RATE
            np.savez(dest, frames=frames, seconds=centers)
        with np.load(dest, allow_pickle=False) as entry:
            features[row["id"]] = entry["frames"]
            if len(entry["seconds"]) != len(entry["frames"]):
                raise ValueError("Invalid cache timestamps")
    spec.update(width=next(iter(features.values())).shape[1], cache_key=tag)
    write(cache / "metadata.json", spec)
    return features, spec


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("corpus", choices=["cv", "cvc"])
    parser.add_argument("source", type=Path)
    parser.add_argument("--output", type=Path, default=DATA)
    parser.add_argument("--prepare", action="store_true", help="Download the pinned WavLM weights")
    parser.add_argument("--inventory-only", action="store_true")
    parser.add_argument("--dims", type=int, nargs="+", default=[4])
    args = parser.parse_args()
    target = args.output / args.corpus
    rows, audio, issues = inventory(args.source, args.corpus)
    counts = Counter((r["speaker"], r["prompt"], r["speed"]) for r in rows)
    summary = dict(
        corpus=args.corpus,
        recordings=len(rows),
        speakers=sorted({r["speaker"] for r in rows}),
        prompts=sorted({r["prompt"] for r in rows}),
        issues=issues,
        cell_counts={"/".join(k): v for k, v in counts.items()},
    )
    if args.corpus == "cvc":
        summary["archive_sha256"] = sha256(args.source)
    else:
        summary["missing_or_incomplete"] = [
            f"{s}/{c}{v}"
            for s in ("peg", "jb", "bh", "bps")
            for c in "b d g p t k m n s Z sh SH f V th TH j ch".split()
            for v in ("a", "ee", "oo")
            if counts[s, c + v, ""] != 8
        ]
    write(target / "manifest.json", rows)
    identity = dict(
        manifest_sha256=sha256(target / "manifest.json"), archive_sha256=summary.get("archive_sha256")
    )
    summary.update(identity)
    write(target / "inventory.json", summary)
    print(f"{len(rows)} clips, {len(summary['prompts'])} prompts, {len(issues)} issues", flush=True)
    if args.inventory_only:
        return
    if issues:
        raise ValueError("Review inventory issues before evaluation")
    groups = {s: select(rows, args.corpus, s) for s in (["fast", "slow"] if args.corpus == "cvc" else [""])}
    if args.prepare:
        prepare(args.output / "model")
    selected = sum(groups.values(), [])
    features, metadata = extract(selected, audio, args.output / "model", args.output / "frames")
    results = [
        dict(speed=s, **result)
        for s, subset in groups.items()
        for result in evaluate(subset, features, args.dims)
    ]
    write(
        target / "results.json",
        dict(
            source=identity,
            model=metadata,
            ids=[r["id"] for r in selected],
            corpus=args.corpus,
            results=results,
        ),
    )
    with (target / "results.csv").open("w", newline="") as f:
        writer = csv.DictWriter(f, fieldnames=list(results[0]), lineterminator="\n")
        writer.writeheader()
        writer.writerows(results)
    print(json.dumps(results, indent=2))


if __name__ == "__main__":
    main()
