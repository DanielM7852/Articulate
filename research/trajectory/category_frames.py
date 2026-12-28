"""Cache frame sequences for the same adult cohort as adaptive_learners."""

import json
from time import monotonic

import numpy as np
import torch

from adaptive_learners import inventory, ready_model, extract_batch, DIGEST
from pilot import DATA

ROOT = DATA / "categories"


@torch.inference_mode()
def main():
    clips, _ = inventory()
    model, proc = ready_model()
    folder = ROOT / DIGEST
    folder.mkdir(parents=True, exist_ok=True)
    records = []
    start = monotonic()
    for i in range(0, len(clips), 8):
        batch = clips[i : i + 8]
        paths = [folder / (row["ids"] + ".npy") for row, _ in batch]
        if not all(path.exists() for path in paths):
            values = extract_batch(model, proc, [x for _, x in batch])
            for j, ((row, x), path) in enumerate(zip(batch, paths)):
                n = (len(x) - 400) // 320 + 1
                tmp = path.with_suffix(".tmp.npy")
                np.save(tmp, values[j, :n].astype(np.float16))
                tmp.replace(path)
        for (row, x), path in zip(batch, paths):
            frames = np.load(path)
            if frames.shape != ((len(x) - 400) // 320 + 1, 1024) or not np.isfinite(frames).all():
                raise ValueError(path)
            records.append([row["ids"], row["speakers"], row["split"]])
        if i % 64 == 0:
            print(len(records), round(monotonic() - start, 1), flush=True)
    (folder / "index.json").write_text(json.dumps(records))


if __name__ == "__main__":
    main()
