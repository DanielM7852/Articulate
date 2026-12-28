"""Use remaining adult training speech and expected transcript phones only."""

import hashlib
import json
import tarfile
from time import monotonic

import numpy as np
import torch

from adaptive_learners import ARCHIVE, DIGEST, read_table, ready_model, extract_batch
from category_study import ROOT, PHONES
from pilot import decode, sha256

OUT = ROOT.parent / "sentences"
BASE = ROOT / DIGEST


def inventory():
    if sha256(ARCHIVE) != DIGEST:
        raise ValueError("Unexpected archive")
    with tarfile.open(ARCHIVE, "r|gz") as archive:
        tables = {
            m.name.split("/", 1)[1]: archive.extractfile(m).read()
            for m in archive
            if m.isfile() and m.name.startswith("speechocean762/") and "/WAVE/" not in m.name
        }
    phone = {
        key: [PHONES.index(p.rstrip("012")) for w in item["words"] for p in w["phones"]]
        for key, item in json.loads(tables["resource/scores.json"]).items()
    }
    text, spk, age, wav = [
        read_table(tables["train/" + k]) for k in ["text", "utt2spk", "spk2age", "wav.scp"]
    ]
    base = json.loads((BASE / "index.json").read_text())
    seen = {row[0] for row in base}
    train = {s for _, s, split in base if split == "train"}
    if train != {s for s in age if int(age[s]) >= 18} or train.intersection(
        s for _, s, k in base if k == "test"
    ):
        raise ValueError("Unexpected speakers")
    rows = {}
    for s in sorted(train):
        keys = [k for k in spk if spk[k] == s and k not in seen]
        if len(keys) != 12:
            raise ValueError("Expected twelve extra sentences")
        for j, k in enumerate(sorted(keys, key=lambda k: (len(phone[k]), k))):
            rows["speechocean762/" + wav[k]] = [k, s, "short" if j < 6 else "long", len(text[k].split())]
    if len(rows) != 804:
        raise ValueError("Missing speech")
    return base, rows, phone


@torch.inference_mode()
def main():
    start = monotonic()
    OUT.mkdir(exist_ok=True)
    base, wanted, phone = inventory()
    clips = []
    hashes = set()
    with tarfile.open(ARCHIVE, "r|gz") as archive:
        for m in archive:
            if m.name in wanted:
                x = decode(archive.extractfile(m).read(), "cvc")
                digest = hashlib.sha256(x.tobytes()).digest()
                if digest in hashes or not np.isfinite(x).all():
                    raise ValueError(m.name)
                hashes.add(digest)
                clips.append((wanted[m.name], x))
    if len(clips) != 804:
        raise ValueError("Incomplete inventory")
    clips.sort(key=lambda r: (len(r[1]), r[0][0]))
    model, proc = ready_model()
    extra = []
    for i in range(0, len(clips), 8):
        batch = clips[i : i + 8]
        paths = [OUT / (r[0] + ".npy") for r, x in batch]
        if not all(p.exists() for p in paths):
            values = extract_batch(model, proc, [x for r, x in batch])
            for j, ((r, x), p) in enumerate(zip(batch, paths)):
                tmp = p.with_suffix(".tmp.npy")
                np.save(tmp, values[j, : (len(x) - 400) // 320 + 1].astype("e"))
                tmp.replace(p)
        for (r, x), p in zip(batch, paths):
            feat = np.load(p)
            if feat.shape != ((len(x) - 400) // 320 + 1, 1024) or not np.isfinite(feat).all():
                raise ValueError(p)
            extra.append(r)
        if i % 64 == 0 or len(extra) == 804:
            print(len(extra), round(monotonic() - start, 1), flush=True)
    keys = [r[0] for r in extra + base]
    (OUT / "index.json").write_text(
        json.dumps(dict(extra=extra, base=base, phones={k: phone[k] for k in keys}))
    )


if __name__ == "__main__":
    main()
