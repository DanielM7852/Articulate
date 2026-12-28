"""Offline expected-phone grading pilot. Individual predictions stay in the ignored cache."""

import json
import hashlib
import tarfile
from adaptive_learners import ARCHIVE

import numpy as np
import torch
from torch import nn
from torch.nn import functional as F

from category_frames import ROOT, DIGEST

GROUPS = {
    "vowel": "AA AE AH AO AW AY EH ER EY IH IY OW OY UH UW",
    "stop": "B D G K P T",
    "fricative": "DH F HH S SH TH V Z ZH",
    "nasal": "M N NG",
    "approximant": "L R W Y",
    "affricate": "CH JH",
}
PHONES = [p for group in GROUPS.values() for p in group.split()]
ROUTE = np.array([i for i, group in enumerate(GROUPS.values()) for _ in group.split()])
SEEDS = [11, 23, 47]
MODELS = ["A", "B", "C", "D", "random", "random_aux", "small", "student"]
TIME_MODELS = ["A", "B", "C", "D", "random_aux"]
OLD = ROOT.parent / "adaptive"


def distance(a, b):
    row = list(range(len(b) + 1))
    for i, x in enumerate(a):
        cur = [i + 1]
        for j, y in enumerate(b):
            cur.append(min(cur[-1] + 1, row[j + 1] + 1, row[j] + int(x != y)))
        row = cur
    return row[-1]


def examples(matched=False):
    out = ROOT / "matched" if matched else ROOT
    out.mkdir(exist_ok=True)
    from category_align import align

    folder = ROOT / DIGEST
    index = json.loads((folder / "index.json").read_text())
    ids, speakers, splits = map(np.asarray, zip(*index))
    with np.load(OLD / "learners.npz") as previous:
        for name, items in zip(["ids", "speakers", "split"], [ids, speakers, splits]):
            np.testing.assert_array_equal(previous[name], items)
        cached = previous["full"]
    train = splits == "train"
    if set(speakers[train]) & set(speakers[~train]) or train.sum() != 536 or len(ids) != 1024:
        raise ValueError("Unexpected adult split")
    with tarfile.open(ARCHIVE, "r|gz") as archive:
        for item in archive:
            if item.name == "speechocean762/resource/scores.json":
                blob = archive.extractfile(item).read()
                if (
                    hashlib.sha256(blob).hexdigest()
                    != "5236684423da360be06aaa692fa306d270adeb945b46b0f56727ba6968f62585"
                ):
                    raise ValueError("Unexpected phone labels")
                ratings = json.loads(blob)
                break
        else:
            raise ValueError("Missing scores")
    targets, scores, frames = [], [], []
    for key in ids:
        words = ratings[key]["words"]
        tokens = [PHONES.index(p.rstrip("012")) for w in words for p in w["phones"]]
        marks = [v for w in words for v in w["phones-accuracy"]]
        if len(tokens) != len(marks) or not all(0 <= v <= 2 for v in marks):
            raise ValueError(key)
        targets.append(np.array(tokens))
        scores.extend(marks)
        frames.append(np.load(folder / (key + ".npy")).astype("f"))
    means = np.stack([x.mean(0) for x in frames])
    discrepancy = np.linalg.norm(means - cached, axis=1) / np.linalg.norm(cached, axis=1)
    if not np.all(discrepancy < 0.001):
        raise ValueError("Inconsistent frame cache")
    print("maximum mean discrepancy", discrepancy.max(), flush=True)
    if matched:
        # Retain the original held-out inputs bit for bit.
        centers, probs, decoded = ([None] * len(ids) for _ in range(3))
    else:
        centers, probs, decoded = align(frames, targets, train)
    # Avoid feeding in-sample recognizer confidence into the supervised grader.
    training_ids = np.flatnonzero(train)
    voices = np.random.default_rng(23).permutation(np.unique(speakers[train]))
    for fold in np.array_split(voices, 3):
        held = np.isin(speakers[train], fold)
        c, q, d = align(
            [frames[i] for i in training_ids],
            [targets[i] for i in training_ids],
            ~held,
            updates=680 if matched else None,
        )
        print("aligned fold", len(fold), flush=True)
        for j in np.flatnonzero(held):
            i = training_ids[j]
            centers[i], probs[i], decoded[i] = c[j], q[j], d[j]
    windows, conf = [], []
    for x, t, c, prob in zip(frames, targets, centers, probs, strict=True):
        if c is None and matched:
            windows.append(np.empty((len(t), 5, 1024), dtype="e"))
            conf.append(np.empty(len(t), dtype="f"))
            continue
        if len(t) != len(c) or np.any(np.diff(c) <= 0) or min(c) < 0 or max(c) >= len(x):
            raise ValueError("Invalid alignment")
        windows.append(x[np.clip(c[:, None] + np.arange(-2, 3), 0, len(x) - 1)])
        conf.append(prob[c, t])
    counts = list(map(len, targets))
    audit = []
    for mask in (train, ~train):
        if matched and mask is not train:
            audit.append(json.loads((ROOT / "alignment.json").read_text())[1])
            continue
        err = sum(distance(targets[i], decoded[i]) for i in np.flatnonzero(mask))
        audit.append([int(err), int(sum(np.array(counts)[mask]))])
        print("greedy edits, phones", audit[-1], flush=True)
    (out / "alignment.json").write_text(json.dumps(audit))
    arrays = dict(
        x=np.concatenate(windows).astype("e"),
        p=np.concatenate(targets),
        y=np.array(scores, dtype="f"),
        confidence=np.concatenate(conf),
        speaker=np.repeat(speakers, counts),
        train=np.repeat(train, counts),
    )
    if matched:
        heldout = ~arrays["train"]
        with np.load(ROOT / "aligned.npz") as base:
            for name in ("train", "speaker", "p", "y"):
                np.testing.assert_array_equal(arrays[name], base[name])
            for name in ("x", "confidence"):
                arrays[name][heldout] = base[name][heldout]
    np.savez(out / "aligned.npz", **arrays)


def geometry(x, group):
    middle = x[:, 1:4].mean(1)
    variation = x.std(1)
    delta = x[:, 3] - x[:, 1]
    span = x[:, 4] - x[:, 0]
    return torch.stack([middle, delta, variation, middle, span, delta + variation], 1)[
        torch.arange(len(x)), group
    ]


class Grader(nn.Module):
    def __init__(self, width, separate, inputs=1025):
        super().__init__()
        self.shared = nn.Sequential(nn.Linear(inputs + 39, 64), nn.GELU())
        self.project = nn.Linear(64, width)
        self.read = nn.Sequential(nn.Linear(width + 39, 32), nn.GELU(), nn.Linear(32, 1))
        self.separate = separate
        if separate:
            self.project.weight = nn.Parameter(self.project.weight.repeat(6, 1))
            self.project.bias = nn.Parameter(self.project.bias.repeat(6))
            self.project.out_features = width * 6

    def forward(self, x, phone, route):
        code = F.one_hot(phone, 39).float()
        z = self.project(self.shared(torch.cat([x, code], 1)))
        if self.separate:
            z = z.reshape(len(z), 6, -1)[torch.arange(len(z)), route]
        grade = 2 * torch.sigmoid(self.read(torch.cat([z, code], 1)).flatten())
        return grade, z


def partners(phone, generator):
    other = torch.arange(len(phone))
    for p in torch.unique(phone):
        idx = torch.where(phone == p)[0]
        order = idx[torch.randperm(len(idx), generator=generator)]
        other[order] = order.roll(1)
    return other


def gap(a, b):
    return 1 - F.cosine_similarity(a, b)


def fit(kind, seed, x, p, y, train, proxy, teacher=None):
    torch.manual_seed(seed)
    rng = torch.Generator().manual_seed(seed)
    separate = kind in ("C", "D", "random", "random_aux")
    table = np.random.default_rng(seed).permutation(ROUTE) if kind.startswith("random") else ROUTE
    route = torch.tensor(table)[p]
    model = Grader(3 if kind in ("small", "student") else 8, separate, x.shape[1])
    opt = torch.optim.AdamW(model.parameters(), lr=0.002)
    idx = torch.where(train)[0]
    target = teacher if kind == "student" else proxy
    for _ in range(16):
        other = idx[partners(p[idx], rng)]
        for batch in torch.randperm(len(idx), generator=rng).split(512):
            a, b = idx[batch], other[batch]
            k = torch.cat([a, b])
            grade, z = model(x[k], p[k], route[k])
            loss = F.mse_loss(grade, y[k])
            if kind in ("B", "D", "random_aux", "student"):
                loss = loss + 0.1 * F.mse_loss(gap(*z.chunk(2)), gap(target[a], target[b]))
            opt.zero_grad()
            loss.backward()
            opt.step()
    with torch.no_grad():
        return model(x, p, route)


def run(temporal=False, out=ROOT):
    data = np.load(out / "aligned.npz")
    x, p, y, train, conf = [torch.tensor(data[k]) for k in ("x", "p", "y", "train", "confidence")]
    x = x.float()
    ref = x[train].flatten(0, 1)
    x = (x - ref.mean(0)) / ref.std(0).clamp_min(1e-5)
    proxy = geometry(x, torch.tensor(ROUTE)[p])
    center = x[:, 1:4].mean(1)
    if temporal:
        center = torch.cat([center, x[:, 3] - x[:, 1], x[:, 4] - x[:, 0], x.std(1)], 1)
    x = torch.cat([center, conf[:, None]], 1)
    code = F.one_hot(p, 39).double()
    design = torch.cat([code, conf[:, None].double()], 1)
    beta = torch.linalg.lstsq(design[train], y[train].double(), driver="gelsd").solution
    means = ((code[train].T @ y[train].double()) / code[train].sum(0).clamp_min(1))[p]
    if (code[train].sum(0) == 0).any():
        means[code[train].sum(0)[p] == 0] = y[train].mean().double()
    preds = dict(mean=means, confidence=(design @ beta).clamp(0, 2))
    for seed in SEEDS:
        teacher = None
        for kind in TIME_MODELS if temporal else MODELS:
            pred, z = fit(kind, seed, x, p, y, train, proxy, teacher)
            if kind == "D":
                teacher = z
            preds[f"{kind}_{seed}"] = pred
            print(kind, seed, flush=True)
    np.savez(
        out / ("temporal.npz" if temporal else "predictions.npz"),
        **{k: v[~train].numpy() for k, v in preds.items()},
        y=y[~train].numpy(),
        p=p[~train].numpy(),
        speaker=data["speaker"][~train.numpy()],
    )


if __name__ == "__main__":
    import argparse

    parser = argparse.ArgumentParser()
    parser.add_argument("--matched", action="store_true")
    args = parser.parse_args()
    dest = ROOT / "matched" if args.matched else ROOT
    examples(args.matched)
    run(out=dest)
    run(True, out=dest)
