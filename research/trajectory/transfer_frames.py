"""A deterministic sample of read speech for training only."""

import hashlib
import io
import json
from pathlib import Path
import tarfile
from time import monotonic

import numpy as np
import soundfile as sf
import torch

from adaptive_learners import ready_model, extract_batch
from category_study import PHONES, ROOT
from pilot import sha256

OUT = ROOT.parent / "transfer"
LEX = Path("/usr/share/pocketsphinx/model/en-us/cmudict-en-us.dict")
ARCHIVE = OUT / "dev-clean.tar.gz"


def phones(text, lexicon):
    words = text.lower().split()
    if not words or any(w not in lexicon for w in words):
        return None
    return [PHONES.index(p) for w in words for p in lexicon[w]]


def select(items):
    result = []
    for s in sorted({r[1] for r in items}):
        candidates = [r for r in items if r[1] == s]
        result.extend(
            sorted(candidates, key=lambda r: hashlib.sha256(("read-23/" + r[0]).encode()).digest())[:20]
        )
    return sorted(result, key=lambda r: (r[2], r[0]))


def inventory():
    with ARCHIVE.open("rb") as f:
        if hashlib.file_digest(f, "md5").hexdigest() != "42e2234ba48799c1f50f24a7926300a1":
            raise ValueError("Unexpected LibriSpeech dev-clean archive")
    if sha256(LEX) != "9de99dd2a24b63c653c1c30ab39388d05185cae36d0875f15c319b4ad6dc43af":
        raise ValueError("Unexpected dictionary")
    lexicon = {
        w: p
        for w, *p in (line.split() for line in LEX.read_text().splitlines())
        if p and set(p) <= set(PHONES)
    }
    texts, audio = {}, {}
    with tarfile.open(ARCHIVE, "r|gz") as archive:
        for obj in archive:
            if obj.name.endswith(".trans.txt"):
                for line in archive.extractfile(obj).read().decode().splitlines():
                    key, text = line.split(maxsplit=1)
                    texts[key] = text
            if obj.name.endswith(".flac"):
                audio[Path(obj.name).stem] = archive.extractfile(obj).read()
    if texts.keys() != audio.keys() or len(texts) != 2703:
        raise ValueError("Incomplete speech inventory")
    items = []
    missing = 0
    for key, text in texts.items():
        labels = phones(text, lexicon)
        if not labels:
            missing += 1
            continue
        info = sf.info(io.BytesIO(audio[key]))
        if info.samplerate != 16000 or info.channels != 1:
            raise ValueError(key)
        if 16000 * 4 <= info.frames <= 16000 * 12:
            items.append([key, key.split("-")[0], info.frames, labels])
    rows = select(items)
    print(
        "uncovered",
        missing,
        "eligible",
        len(items),
        "selected",
        len(rows),
        "speakers",
        len({r[1] for r in rows}),
        "minutes",
        sum(r[2] for r in rows) / 960000,
        "phones",
        sum(len(r[3]) for r in rows),
        flush=True,
    )
    return rows, audio


@torch.inference_mode()
def main():
    start = monotonic()
    rows, audio = inventory()
    model, proc = ready_model()
    for i in range(0, len(rows), 8):
        batch = rows[i : i + 8]
        paths = [OUT / (r[0] + ".npy") for r in batch]
        if not all(p.exists() for p in paths):
            samples = [sf.read(io.BytesIO(audio[r[0]]), dtype="float32")[0] for r in batch]
            val = extract_batch(model, proc, samples)
            for j, (r, path) in enumerate(zip(batch, paths)):
                tmp = path.with_suffix(".tmp.npy")
                np.save(tmp, val[j, : (r[2] - 400) // 320 + 1].astype("e"))
                tmp.replace(path)
        for r, path in zip(batch, paths):
            x = np.load(path)
            if x.shape != ((r[2] - 400) // 320 + 1, 1024) or not np.isfinite(x).all():
                raise ValueError(path)
        if i % 64 == 0 or i + 8 >= len(rows):
            print(i + len(batch), round(monotonic() - start, 1), flush=True)
    (OUT / "read.json").write_text(json.dumps(rows))


if __name__ == "__main__":
    main()
