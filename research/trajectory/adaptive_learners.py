"""Extract aggregate display descriptors on OpenSLR 101. Adult-only, offline, no saved WAVs."""

import hashlib
import json
from pathlib import Path
import tarfile
from time import monotonic

import numpy as np
import torch

from adaptive_data import extract_batch
from adaptive_eval import apply_filter, past_observation, weights
from adaptive_run import OUT, baseline, folder_for, study
from pilot import Assets, DATA, LAYER, decode, sha256
from smooth_run import atomic, display, predict, restore

ARCHIVE = OUT / "speechocean762.tar.gz"
DIGEST = "876c34b828c2ebcc35ba2ff1ba5947d50e6b0162fc4a4af91db0942422b3bdd5"


def read_table(blob):
    rows = [line.split(maxsplit=1) for line in blob.decode().splitlines()]
    result = dict(rows)
    if len(result) != len(rows):
        raise ValueError("Duplicate metadata keys")
    return result


def sample(keys, n=8):
    return sorted(keys, key=lambda key: hashlib.sha256(("articulate-23/" + key).encode()).digest())[:n]


def inventory():
    if sha256(ARCHIVE) != DIGEST:
        raise ValueError("Check the SLR101 release")
    tables = {}
    with tarfile.open(ARCHIVE, "r|gz") as archive:
        for item in archive:
            if item.isfile() and item.name.startswith("speechocean762/") and "/WAVE/" not in item.name:
                tables[item.name.split("/", 1)[1]] = archive.extractfile(item).read()
    ratings = json.loads(tables["resource/scores.json"])
    selected, seen_ids, seen_speakers = {}, set(), set()
    audit = {}
    adult_prompts = {}
    for split in ("train", "test"):
        text, speaker, age, wav = [
            read_table(tables[split + "/" + f]) for f in ("text", "utt2spk", "spk2age", "wav.scp")
        ]
        if not (
            text.keys() == speaker.keys() == wav.keys()
            and len(text) == 2500
            and len(age) == 125
            and set(speaker.values()) == age.keys()
            and text.keys().isdisjoint(seen_ids)
            and age.keys().isdisjoint(seen_speakers)
        ):
            raise ValueError("Invalid speaker split")
        seen_ids.update(text)
        seen_speakers.update(age)
        prompts = {}
        for s in sorted(age):
            ids = [i for i in text if speaker[i] == s]
            if len(ids) != 20:
                raise ValueError("Unexpected clip count")
            if int(age[s]) < 18:
                continue
            for i in ids:
                prompts.setdefault(text[i], []).append(s)
            for i in sample(ids):
                key = "speechocean762/" + wav[i]
                if key in selected:
                    raise ValueError("Duplicate recording path")
                selected[key] = dict(
                    ids=i,
                    speakers=s,
                    split=split,
                    words=len(text[i].split()),
                    accuracy=ratings[i]["accuracy"],
                    fluency=ratings[i]["fluency"],
                )
        adult_prompts[split] = prompts
        audit[split] = dict(
            adult_clips=sum(map(len, prompts.values())),
            adult_speakers=sum(int(a) >= 18 for a in age.values()),
        )
    shared = adult_prompts["train"].keys() & adult_prompts["test"].keys()
    audit["shared_sentences"] = len(shared)
    audit["shared_speaker_counts"] = {
        s: len({sp for p in shared for sp in prompts[p]}) for s, prompts in adult_prompts.items()
    }
    if seen_ids != ratings.keys() or len(selected) != 1024:
        raise ValueError("Mismatch with official scores or selected inventory")
    clips = []
    hashes = set()
    with tarfile.open(ARCHIVE, "r|gz") as archive:
        for item in archive:
            if item.isfile() and item.name in selected:
                x = decode(archive.extractfile(item).read(), "cvc")
                digest = hashlib.sha256(x.tobytes()).hexdigest()
                if digest in hashes or len(x) < 1040 or not np.isfinite(x).all():
                    raise ValueError(f"Duplicate or invalid {item.name}")
                hashes.add(digest)
                clips.append((selected[item.name], x))
    if len(clips) != len(selected):
        raise ValueError("Missing audio")
    clips.sort(key=lambda pair: (len(pair[1]), pair[0]["ids"]))
    return clips, audit


def describe(d):
    if len(d) < 3 or not np.isfinite(d).all():
        raise ValueError("Invalid display path")
    return np.concatenate(
        [d.mean(0), d.std(0), *(np.sqrt((np.diff(d, n=k, axis=0) ** 2).mean(0)) for k in (1, 2))]
    )


def ready_model():
    from transformers import Wav2Vec2FeatureExtractor, WavLMModel

    assets = Assets(DATA / "model")
    assets.check_model("wavlm")
    path = assets.wavlm_directory()
    proc = Wav2Vec2FeatureExtractor.from_pretrained(path, local_files_only=True)
    model = WavLMModel.from_pretrained(path, local_files_only=True).eval()
    if not model.config.do_stable_layer_norm:
        raise ValueError("Unexpected WavLM configuration")
    model.encoder.layers = model.encoder.layers[:LAYER]
    model.encoder.layer_norm = torch.nn.Identity()
    return model, proc


@torch.inference_mode()
def main():
    start = monotonic()
    clips, audit = inventory()
    print(audit, "audio seconds", sum(len(x) for _, x in clips) / 16000, flush=True)
    fold = next(f for f in study() if f["held"] == "female")
    prep, _ = baseline(fold, 11)
    old, _ = folder_for(fold, 11)
    head = restore(old, "A")
    model, proc = ready_model()
    folder = OUT / "learner-batches"
    folder.mkdir(exist_ok=True)
    config = {
        p.name: sha256(p)
        for p in (
            old / "A.pt",
            old / "prep.npz",
            Path(__file__),
            Path("adaptive_eval.py"),
            Path("adaptive_fit.py"),
            Path("adaptive_data.py"),
        )
    }
    config["archive"] = DIGEST
    config["threads"] = torch.get_num_threads()
    lock = folder / "lock.json"
    if lock.exists() and json.loads(lock.read_text()) != config:
        raise ValueError("Different learner input or code")
    atomic(lock, config)
    parts = []
    for i in range(0, len(clips), 8):
        section = clips[i : i + 8]
        path = folder / f"batch-{i:04d}.npz"
        if not path.exists():
            values = extract_batch(model, proc, [x for _, x in section])
            records = []
            for j, (row, x) in enumerate(section):
                n = (len(x) - 400) // 320 + 1
                frames = values[j, :n]
                if frames.shape != (n, 1024) or not np.isfinite(frames).all():
                    raise ValueError("Bad WavLM output")
                path_z = predict(head, [frames], prep["mean"], prep["std"])
                d = display(path_z, prep)[0]
                obs = past_observation(x)
                gated = apply_filter(d, 0.5 * weights(obs, fold["thresholds"][0], 0))
                seconds = len(x) / 16000
                controls = [seconds, row["words"], row["words"] / seconds, obs["active"].mean()]
                records.append(
                    dict(
                        **row,
                        controls=controls,
                        raw=describe(d),
                        filtered=describe(gated),
                        full=frames.mean(0, dtype=np.float64),
                    )
                )
            tmp = path.with_suffix(".tmp.npz")
            np.savez(tmp, **{k: [r[k] for r in records] for k in records[0]})
            tmp.replace(path)
        with np.load(path, allow_pickle=False) as batch:
            if batch["ids"].tolist() != [r["ids"] for r, _ in section]:
                raise ValueError("Changed learner order")
            parts.append(dict(batch))
        if i % 32 == 0 or i + 8 == len(clips):
            print(i + 8, "of", len(clips), round(monotonic() - start, 1), "s", flush=True)
    output = OUT / "learners.npz"
    np.savez(output, **{k: np.concatenate([p[k] for p in parts]) for k in parts[0]})
    atomic(
        OUT / "learners.json", dict(audit=audit, selected=len(clips), sha256=sha256(output), inputs=config)
    )


if __name__ == "__main__":
    main()
