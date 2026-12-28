"""Small offline/streaming WavLM comparison on held-out UCLA repetitions.

The two UCLA speakers have both been used in earlier studies. Estimates are
exploratory. All timing excludes model loading, microphone, display and queuing.
"""
import argparse
import json
import time

import numpy as np
import torch
from scipy.spatial.distance import cdist
from numba import njit

from many_words import split
from pilot import Assets, DATA, LAYER, RATE
from smooth_data import inventory


def dtw_distance(a, b):
    """Average path cost of the minimum-sum Euclidean DTW path."""
    a, b = np.asarray(a), np.asarray(b)
    if a.ndim != 2 or b.ndim != 2 or not len(a) or not len(b) or a.shape[1] != b.shape[1]:
        raise ValueError("Expected nonempty frame matrices of matching width")
    if not np.isfinite(a).all() or not np.isfinite(b).all():
        raise ValueError("Features must be finite")
    return _dtw_cost(cdist(a, b))


@njit(cache=False)
def _dtw_cost(d):
    n, m = d.shape
    costs = np.full((n + 1, m + 1), np.inf)
    lengths = np.zeros(costs.shape, dtype=np.int64)
    costs[0, 0] = 0
    for i in range(1, n + 1):
        for j in range(1, m + 1):
            pi, pj = i-1, j-1
            if costs[i-1, j] < costs[pi, pj]:
                pi, pj = i-1, j
            if costs[i, j-1] < costs[pi, pj]:
                pi, pj = i, j-1
            costs[i, j] = costs[pi, pj] + d[i-1, j-1]
            lengths[i, j] = lengths[pi, pj] + 1
    return costs[n, m] / lengths[n, m]


def score_sequences(sequences, rows):
    """Cross-speaker nearest-template and same-rime onset identification.

    sequences maps clip IDs to 2D NumPy frame arrays. rows supplies id,
    speaker, prompt, speed. Exactly one template per speaker/prompt/speed is
    required. The onset metric compares prompts differing only in first letter.
    """
    if not rows or len({r['id'] for r in rows}) != len(rows):
        raise ValueError('Need unique clip IDs')
    speakers = {r['speaker'] for r in rows}
    if len(speakers) != 2:
        raise ValueError('Need exactly two speakers')
    keys = {(r['speaker'], r['prompt'], r['speed']) for r in rows}
    if len(keys) != len(rows) or any(r['id'] not in sequences for r in rows):
        raise ValueError('Need one available clip per speaker, prompt and speed')
    totals, onsets = [], []
    for row in rows:
        candidates = [r for r in rows if r['speaker'] != row['speaker'] and r['speed'] == row['speed']]
        if not candidates or row['prompt'] not in {r['prompt'] for r in candidates}:
            raise ValueError('Missing cross-speaker match')
        scores = [(dtw_distance(sequences[row['id']], sequences[r['id']]), r['prompt']) for r in candidates]
        totals.append(min(scores)[1] == row['prompt'])
        rime = [(d, p) for d, p in scores if p[1:] == row['prompt'][1:]]
        if len(rime) > 1:
            onsets.append(min(rime)[1][0] == row['prompt'][0])
    return {'clips': len(rows), 'identification_accuracy': float(np.mean(totals)),
            'onset_accuracy': float(np.mean(onsets)) if onsets else None,
            'onset_examples': len(onsets)}


def windows(samples, width, hop=320, pad=False):
    """Window starts match WavLM's 320-sample stride; pad 20 ms to 25 ms."""
    samples = np.asarray(samples, dtype=np.float32)
    starts = range(0, len(samples) - width + 1, hop)
    return np.stack([np.pad(samples[i:i+width], (0, 400-width if pad else 0)) for i in starts])


def main():
    from transformers import Wav2Vec2FeatureExtractor, WavLMModel

    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--threads', type=int, default=4)
    parser.add_argument('--full', action='store_true', help='score all 144 held-out takes')
    args = parser.parse_args()
    torch.set_num_threads(args.threads)
    _, audio, _, _ = inventory()
    _, _, val = split(json.loads((DATA / 'cvc/manifest.json').read_text()))
    pilot_rows = [r for r in val if r['speed'] == 'fast' and r['prompt'] in ('kal', 'tal', 'puk', 'tuk')]
    if len(pilot_rows) != 8:
        raise ValueError('Expected eight held-out takes')
    rows = val if args.full else pilot_rows
    pilot_ids = {r['id'] for r in pilot_rows}
    assets = Assets(DATA / 'model')
    assets.check_model('wavlm')
    path = assets.wavlm_directory()
    processor = Wav2Vec2FeatureExtractor.from_pretrained(path, local_files_only=True)
    model = WavLMModel.from_pretrained(path, local_files_only=True).eval()
    model.encoder.layers = model.encoder.layers[:LAYER]
    model.encoder.layer_norm = torch.nn.Identity()

    @torch.inference_mode()
    def encode(xs):
        inputs = processor(xs, sampling_rate=RATE, return_tensors='pt', padding=True)
        return model(**inputs).last_hidden_state.numpy()

    # Warm the model on a whole clip and a frame, without including startup.
    first = audio[rows[0]['id']]
    encode([first])
    encode([first[:400]])
    results = {}
    all_features = {mode: {} for mode in ('offline', 'prefix', 'isolated20', 'isolated25')}
    timings = {mode: [] for mode in ('prefix', 'isolated20', 'isolated25')}
    timing_audio = {mode: 0.0 for mode in timings}
    for row in rows:
        x = audio[row['id']]
        key = row['id']
        whole = encode([x])[0]
        all_features['offline'][key] = whole
        if key in pilot_ids:
            frames = []
            for i in range(len(whole)):
                start = time.perf_counter()
                feature = encode([x[:400 + i*320]])[0, -1]
                timings['prefix'].append(time.perf_counter() - start)
                frames.append(feature)
            all_features['prefix'][key] = np.stack(frames)
            timing_audio['prefix'] += len(whole) * .02
        for mode, width in (('isolated20', 320), ('isolated25', 400)):
            ws = windows(x, width, pad=(width == 320))
            # First window normalized on its actual available samples, before zero pad.
            if width == 320:
                ws = np.stack([np.pad((w[:320] - w[:320].mean()) / np.sqrt(w[:320].var()+1e-7), (0, 80)) for w in ws])
                # Already normalized, so avoid processor's second normalization.
                with torch.inference_mode():
                    features = model(input_values=torch.from_numpy(ws)).last_hidden_state[:, 0].numpy()
            else:
                features = encode(list(ws))[:, 0]
            all_features[mode][key] = features
            # Sequential batch-one timing is separate from batched quality inference.
            if key in pilot_ids:
                for frame_index, w in enumerate(ws):
                    start = time.perf_counter()
                    if width == 320:
                        raw = x[frame_index * 320:frame_index * 320 + 320]
                        normalized = (raw - raw.mean()) / np.sqrt(raw.var() + 1e-7)
                        padded = np.pad(normalized, (0, 80))
                        with torch.inference_mode():
                            model(input_values=torch.from_numpy(padded[None]))
                    else:
                        encode([w])
                    timings[mode].append(time.perf_counter() - start)
                timing_audio[mode] += len(ws) * .02
    for mode, features in all_features.items():
        score_rows = pilot_rows if mode == 'prefix' else rows
        metrics = score_sequences(features, score_rows)
        differences = []
        for row in score_rows:
            x = features[row['id']]
            target = all_features['offline'][row['id']]
            n = min(len(x), len(target))
            differences.extend(np.linalg.norm(x[:n]-target[:n], axis=1) / np.maximum(np.linalg.norm(target[:n], axis=1), 1e-8))
        metrics['relative_l2_to_offline_mean'] = float(np.mean(differences))
        if mode in timings:
            metrics.update(compute_ms_p95=float(np.percentile(timings[mode],95)*1000),
                           compute_rtf=float(sum(timings[mode])/timing_audio[mode]),
                           algorithmic_buffer_ms=20 if mode == 'isolated20' else 25,
                           timing_frames=len(timings[mode]))
        results[mode] = metrics
    print(json.dumps({'data': 'UCLA CVC held-out fourth repetition, two familiar voices',
                      'prompts': sorted({r['prompt'] for r in rows}), 'threads': args.threads,
                      'full': args.full,
                      'notes': 'Onset accuracy is same-rime discrimination, not temporal onset localization. '
                               'Offline and 25 ms frame timestamps are 25 ms after window start; '
                               '20 ms uses 5 ms right zero padding and is available after 20 ms. '
                               'Prefix recomputes the full available prefix. Timing excludes microphone, '
                               'queue, projection and screen.',
                      'results': results}, indent=2, allow_nan=False))


if __name__ == '__main__':
    main()
