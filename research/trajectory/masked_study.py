"""Six low-label training schedules with identical digit splits and ranking minibatches."""

import argparse
import copy
from concurrent.futures import ProcessPoolExecutor
import hashlib
from itertools import product
import json
from multiprocessing import get_context
from time import monotonic

import numpy as np
import torch
from torch import nn

from abx import dtw
from fast_dtw import batch_rank
from many_score import evaluate
from many_words import split
from masked_features import PAIRS, ROOT
from masked_metrics import digit_metrics
from pilot import DATA, write
from speak_replay import load_audio, cues

SEEDS = (11, 23, 47)
STEPS = 250
BATCH = 16


class Model(nn.Module):
    def __init__(self):
        super().__init__()
        self.input = nn.Sequential(nn.Linear(1024, 32), nn.GELU())
        self.local = nn.Conv1d(32, 32, kernel_size=5, padding=2)
        self.output = nn.Linear(32, 8)
        self.decoder = nn.Linear(8, 1024)

    def forward(self, x, valid):
        h = self.input(x) * valid[..., None]
        delta = self.local(h.transpose(1, 2)).transpose(1, 2)
        return self.output(h + nn.functional.gelu(delta))


def partition(voices, held):
    train = sorted(set(voices) - {held})
    if len(set(voices)) != 6 or held not in voices:
        raise ValueError("Expected six voices including the held speaker")

    def keys(speakers, digits, takes):
        return [f"{d}_{s}_{t}" for s, d, t in product(speakers, digits, takes)]

    return (
        keys(train, range(1, 9), (5, 6)),
        keys(train, range(1, 9), range(11, 31)),
        keys(train, range(10), (10,)),
        keys([held], range(10), range(5)),
    )


def triplets(seed, steps):
    rng = np.random.default_rng(seed)
    for _ in range(steps):
        a = rng.integers(5, size=BATCH)
        b = (a + rng.integers(1, 5, size=BATCH)) % 5
        d = rng.integers(8, size=BATCH)
        e = (d + rng.integers(1, 8, size=BATCH)) % 8
        cells = np.stack([a * 8 + d, b * 8 + d, b * 8 + e], axis=1)
        ids = cells * 2 + rng.integers(2, size=cells.shape)
        selected, indices = np.unique(ids.ravel(), return_inverse=True)
        yield selected, [tuple(row) for row in indices.reshape(-1, 3).tolist()]


def auxiliary_batches(seed, steps, size):
    rng = np.random.default_rng(seed + 1000)
    ids = []
    while len(ids) < BATCH * steps:
        ids.extend(rng.permutation(size))
    return np.asarray(ids[: BATCH * steps]).reshape(steps, BATCH)


class Clips:
    """Pad each minibatch only to its longest sequence. Keep one copy per frame."""

    def __init__(self, arrays, mean, std, corrupt=None, targets=None):
        self.lengths = np.array(list(map(len, arrays)))
        self.offsets = np.cumsum(np.r_[0, self.lengths[:-1]])
        self.x = torch.from_numpy((np.concatenate(arrays) - mean) / std)
        if corrupt is not None:
            self.corrupt = torch.from_numpy((np.concatenate(corrupt) - mean) / std)
            self.targets = torch.from_numpy(np.concatenate(targets))

    def batch(self, ids):
        lengths = self.lengths[ids]
        t = np.arange(lengths.max())
        valid = t < lengths[:, None]
        frames = self.offsets[ids, None] + t
        frames[~valid] = 0
        index = torch.from_numpy(frames)
        return self.x[index], torch.from_numpy(valid), lengths.tolist(), index


def mse(model, x, valid, target, select):
    pred = model.decoder(model(x, valid)[select])
    error = (pred - target[select]).square().mean(-1)
    # Each utterance contributes equally regardless of target length.
    weights = select.sum(1, keepdim=True).expand_as(select)[select]
    return (error / weights).sum() / len(x)


def aux_loss(model, pool, ids, mode):
    x, valid, _, index = pool.batch(ids)
    terms = []
    if mode in ("rec", "both"):
        terms.append(mse(model, x, valid, x, valid))
    if mode in ("mask", "both"):
        select = pool.targets[index] & valid
        terms.append(mse(model, pool.corrupt[index], valid, x, select))
    return sum(terms) / len(terms)


def update(model, optimizer, loss):
    optimizer.zero_grad(set_to_none=True)
    loss.backward()
    nn.utils.clip_grad_norm_(model.parameters(), 1.0, error_if_nonfinite=True)
    optimizer.step()


def fetch(cache, rows):
    out = []
    for r in rows:
        with np.load(cache / (r["sha256"] + ".npz")) as f:
            out.append(f["frames"])
    return out


def read_data():
    digits = DATA / "digits"
    manifest = json.loads((digits / "manifest.json").read_text())
    key = manifest["model"]["cache_key"]
    rows = manifest["rows"]
    if len({r["sha256"] for r in rows}) != 660:
        raise ValueError("Duplicate digit recordings")
    voices = sorted({r["speaker"] for r in rows})
    features = dict(zip([r["id"] for r in rows], fetch(digits / "frames" / key, rows), strict=True))
    with np.load(PAIRS) as pairs:
        if pairs["cache_key"].item() != key:
            raise ValueError("Incompatible WavLM cache")
        cuts = np.cumsum(pairs["lengths"])[:-1]
        streams = [np.split(pairs[k], cuts) for k in ("clean", "corrupt", "mask")]
        extra = dict(zip(pairs["ids"].tolist(), zip(*streams, strict=True), strict=True))
    prompts, _, val = split(json.loads((DATA / "cvc/manifest.json").read_text()))
    split_info = json.loads((DATA / "many/split.json").read_text())
    if split_info["model"]["cache_key"] != key or split_info["validation"] != [r["id"] for r in val]:
        raise ValueError("Incompatible CVC validation cache")
    cvc = fetch(DATA / "frames" / key, val)
    audio = load_audio()
    speak = fetch(
        DATA / "speak/frames" / key,
        [
            dict(sha256=hashlib.sha256(audio[k].tobytes()).hexdigest())
            for k in ("us", "uk", "slow", "seek")
        ],
    )
    releases = [cues(audio[k])["k"] for k in ("us", "uk")]
    return voices, features, extra, prompts, cvc + speak, releases


def release_ratio(z, ms):
    # Relative movement between adjacent centers around the acoustic release cue.
    speed = np.linalg.norm(np.diff(z, axis=0), axis=1)
    nearby = np.abs(22.5 + 20 * np.arange(len(speed)) - ms) <= 30
    return float(speed[nearby].mean() / (speed.mean() + 1e-8))


@torch.inference_mode()
def score(model, evaluation, prompts, releases):
    paths = []
    for ids in np.array_split(np.arange(len(evaluation.lengths)), 8):
        x, valid, lengths, _ = evaluation.batch(ids)
        z = model(x, valid).numpy()
        paths.extend([a[:n] for a, n in zip(z, lengths, strict=True)])
    result = digit_metrics(
        [paths[s : s + 10] for s in range(0, 50, 10)], [paths[s : s + 5] for s in range(50, 100, 5)]
    )
    cvc = evaluate(paths[100:-4], prompts)
    us, uk, slow, seek = paths[-4:]
    same, other = dtw(us, slow), dtw(us, seek)
    result.update(
        cvc=cvc["accuracy"],
        onset=1 - cvc["pair_error"],
        pairs=cvc["pairs"],
        speak_margin=(other - same) / (other + same + 1e-8),
        release=(release_ratio(us, releases[0]) + release_ratio(uk, releases[1])) / 2,
    )
    return result


def run_seed(seed, steps, labeled, pool, evaluation, prompts, releases):
    torch.manual_seed(seed)
    base = Model()
    unsup = auxiliary_batches(seed, 2 * steps, len(pool.lengths))
    ranking = list(triplets(seed, 2 * steps))
    results = {}

    def record(name, model):
        results[name] = score(model, evaluation, prompts, releases)

    for mode, names in [(None, "A"), ("rec", "BC"), ("mask", "DE"), ("both", "F")]:
        warm = copy.deepcopy(base)
        if mode:
            opt = torch.optim.Adam(warm.parameters(), lr=0.001)
            for ids in unsup[:steps]:
                update(warm, opt, aux_loss(warm, pool, ids, mode))
            record(mode, warm)
        for name in names:
            model = copy.deepcopy(warm)
            opt = torch.optim.Adam(model.parameters(), lr=0.001)
            for i, (ids, triples) in enumerate(ranking[: 2 * steps if name == "A" else steps]):
                x, valid, lengths, _ = labeled.batch(ids)
                loss = batch_rank(model(x, valid)[valid].contiguous(), lengths, triples)
                if name in "CE":
                    loss = loss + 0.1 * aux_loss(model, pool, unsup[steps + i], mode)
                update(model, opt, loss)
                if i + 1 == steps:
                    record(name, model)
            if name == "A":
                record("long", model)
    return results


def fold(job):
    held, seeds, steps, small = job
    voices, features, extra, prompts, other, releases = CORPUS
    train, aux, refs, queries = partition(voices, held)
    if small:
        aux = [k for k in aux if int(k.split("_")[-1]) <= 12]
    raw = [features[k] for k in train]
    frames = np.concatenate(raw)
    mean, std = frames.mean(0), frames.std(0).clip(1e-5)
    labeled = Clips(raw, mean, std)
    clean, corrupt, mask = zip(*(extra[k] for k in aux), strict=True)
    pool = Clips(clean, mean, std, corrupt, mask)
    evaluation = Clips([features[k] for k in refs + queries] + other, mean, std)
    for seed in seeds:
        start = monotonic()
        result = run_seed(seed, steps, labeled, pool, evaluation, prompts, releases)
        dest = (ROOT / "small" if small else ROOT) / f"steps-{steps}" / f"{held}-{seed}.json"
        write(dest, dict(seed=seed, held=held, steps=steps, scores=result))
        print(held, seed, round(monotonic() - start, 1), "seconds", flush=True)


def main():
    global CORPUS
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--workers", type=int, default=6)
    parser.add_argument("--steps", type=int, default=STEPS)
    parser.add_argument("--small", action="store_true", help="Use 80 extra recordings instead of 800")
    args = parser.parse_args()
    if min(args.workers, args.steps) <= 0:
        parser.error("Positive workers and steps required")
    torch.set_num_threads(1)
    CORPUS = read_data()
    batch_rank(torch.randn(9, 8), [3] * 3, [(0, 1, 2)])
    jobs = [(held, SEEDS, args.steps, args.small) for held in CORPUS[0]]
    with ProcessPoolExecutor(max_workers=args.workers, mp_context=get_context("fork")) as executor:
        list(executor.map(fold, jobs))


if __name__ == "__main__":
    main()
