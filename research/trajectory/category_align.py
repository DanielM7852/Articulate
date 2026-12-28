"""Exploratory CTC forced alignment on frozen WavLM frames.

Forced paths assume the expected phone sequence occurred. Use greedy decoding
and an independent annotated alignment audit to assess this assumption.
"""

import numpy as np
import torch
from torch import nn

BLANK = 39
EPOCHS = 20
BATCH_SIZE = 16
SEED = 1234


def _validate(frames, targets, train):
    if len(frames) != len(targets) or not len(frames):
        raise ValueError('frames and targets must have the same nonzero length')
    train = np.asarray(train)
    if train.shape != (len(frames),) or train.dtype != np.bool_ or not train.any():
        raise ValueError('train must be a boolean vector with a training example')
    for x, y in zip(frames, targets):
        if not isinstance(x, np.ndarray) or x.ndim != 2 or x.shape[1] != 1024 or not np.isfinite(x).all():
            raise ValueError('each frame array must be finite and shaped (T, 1024)')
        if not isinstance(y, np.ndarray) or y.ndim != 1 or y.dtype != np.int64 or not len(y):
            raise ValueError('targets must be nonempty int64 vectors')
        if (y < 0).any() or (y >= BLANK).any():
            raise ValueError('invalid phone target')
        if len(x) < len(y) + np.count_nonzero(y[1:] == y[:-1]):
            raise ValueError('insufficient frames for target and repeated phones')
    return train


def greedy_decode(probs):
    """Collapse repeats before blanks according to the CTC decoding rule."""
    values = np.asarray(probs)
    if values.ndim != 2 or values.shape[1] != 40 or not len(values) or not np.isfinite(values).all():
        raise ValueError('expected finite (T, 40) values')
    path = values.argmax(axis=1)
    return [int(a) for i, a in enumerate(path) if a != BLANK and (i == 0 or a != path[i - 1])]


def viterbi(log_probs, targets):
    """Return the highest-probability frame for each forced CTC phone state."""
    lp = np.asarray(log_probs, dtype=np.float64)
    y = np.asarray(targets)
    if lp.ndim != 2 or lp.shape[1] != 40 or not np.isfinite(lp).all():
        raise ValueError('log probabilities must be finite (T, 40)')
    if y.ndim != 1 or not np.issubdtype(y.dtype, np.integer) or not len(y) or (y < 0).any() or (y >= BLANK).any():
        raise ValueError('invalid targets')
    if len(lp) < len(y) + np.count_nonzero(y[1:] == y[:-1]):
        raise ValueError('impossible alignment')
    labels = np.full(2 * len(y) + 1, BLANK, dtype=np.int64)
    labels[1::2] = y
    states = len(labels)
    prev = np.full(states, -np.inf)
    prev[:2] = lp[0, labels[:2]]
    pointers = np.zeros((len(lp), states), dtype=np.int8)
    can_skip = np.zeros(states, dtype=bool)
    can_skip[2:] = (labels[2:] != BLANK) & (labels[2:] != labels[:-2])
    for t in range(1, len(lp)):
        one = np.r_[-np.inf, prev[:-1]]
        two = np.r_[-np.inf, -np.inf, prev[:-2]]
        two[~can_skip] = -np.inf
        choices = np.stack((prev, one, two))
        best = np.argmax(choices, axis=0)
        pointers[t] = best
        prev = choices[best, np.arange(states)] + lp[t, labels]
    state = states - 1 if prev[-1] >= prev[-2] else states - 2
    if not np.isfinite(prev[state]):
        raise ValueError('no valid alignment')
    path = np.empty(len(lp), dtype=np.int64)
    for t in range(len(lp) - 1, -1, -1):
        path[t] = state
        state -= int(pointers[t, state])
    centers = np.empty(len(y), dtype=np.int64)
    for i, label in enumerate(y):
        selected = np.flatnonzero(path == 2 * i + 1)
        if not len(selected):
            raise ValueError('alignment skipped a target')
        centers[i] = selected[np.argmax(lp[selected, label])]
    return centers


def align(frames, targets, train, *, updates=None):
    """Fit on training clips only and return forced centers, probabilities, decodes."""
    train = _validate(frames, targets, train)
    ids = np.flatnonzero(train)
    # Equal frame weights; all statistics come from training clips only.
    count = sum(len(frames[i]) for i in ids)
    mean = sum(np.asarray(frames[i], dtype=np.float64).sum(axis=0) for i in ids) / count
    var = sum(((np.asarray(frames[i], dtype=np.float64) - mean) ** 2).sum(axis=0) for i in ids) / count
    scale = np.maximum(np.sqrt(var), 1e-4)
    x = [torch.from_numpy(((a - mean) / scale).astype(np.float32)) for a in frames]
    ys = [torch.from_numpy(y.copy()) for y in targets]
    with torch.random.fork_rng():
        torch.manual_seed(SEED)
        model = nn.Sequential(nn.Linear(1024, 128), nn.GELU(), nn.Linear(128, 40))
        optimizer = torch.optim.Adam(model.parameters(), lr=0.001)
        criterion = nn.CTCLoss(blank=BLANK, zero_infinity=False)
        rng = np.random.default_rng(SEED)
        model.train()
        batches = int(np.ceil(len(ids) / BATCH_SIZE))
        remaining = EPOCHS * batches if updates is None else updates
        if remaining < 1:
            raise ValueError('need positive update count')
        while remaining > 0:
            for chunk in np.array_split(rng.permutation(ids), int(np.ceil(len(ids) / BATCH_SIZE))):
                batch = [x[i] for i in chunk]
                padded = nn.utils.rnn.pad_sequence(batch, batch_first=True)
                lengths = torch.tensor([len(a) for a in batch], dtype=torch.long)
                target_lengths = torch.tensor([len(ys[i]) for i in chunk], dtype=torch.long)
                logits = model(padded).log_softmax(-1).transpose(0, 1)
                loss = criterion(logits, torch.cat([ys[i] for i in chunk]), lengths, target_lengths)
                if not torch.isfinite(loss):
                    raise ValueError('nonfinite CTC loss')
                optimizer.zero_grad()
                loss.backward()
                optimizer.step()
                remaining -= 1
                if remaining == 0:
                    break
        model.eval()
        centers, probabilities, decoded = [], [], []
        with torch.inference_mode():
            for i in range(len(x)):
                logp = model(x[i]).log_softmax(-1).numpy()
                probabilities.append(np.exp(logp).astype(np.float32))
                centers.append(viterbi(logp, targets[i]))
                decoded.append(greedy_decode(logp))
    return centers, probabilities, decoded
