"""Exploratory shift and context sensitivity of fixed held-speaker encoders."""
import io
import json
import wave
import zipfile

import numpy as np
from scipy.signal import resample_poly
from sklearn.linear_model import Ridge
from sklearn.metrics import r2_score
import torch
from transformers import Wav2Vec2FeatureExtractor, WavLMModel

from pilot import DATA
from smooth_run import restore
from smooth_train import predict

SPEAKERS = ('george', 'jackson', 'lucas', 'nicolas', 'theo', 'yweweler')
RATE = 16000
STARTS = (3200, 6400)
LENGTH = 12800
SEGMENT = 2560
HOP = 320


def canvas(segment, start, context):
    if len(segment) != SEGMENT or start % HOP or start + SEGMENT > LENGTH:
        raise ValueError('invalid segment or start')
    out = np.asarray(context, dtype=np.float32).copy()
    if out.shape != (LENGTH,):
        raise ValueError('invalid context')
    out[start:start + SEGMENT] = segment
    return out


def aligned_slice(features, start):
    # Ignore two frames at either boundary, whose receptive fields cross the splice.
    first = start // HOP + 2
    return features[first:first + 4]


def change_metrics(x, y, scale):
    x, y, scale = np.asarray(x), np.asarray(y), np.asarray(scale)
    delta = (x - y) / np.maximum(scale, 1e-8)
    return float(np.sqrt(np.mean(delta ** 2)))


def motion(path, scale):
    x = np.asarray(path) / np.maximum(scale, 1e-8)
    velocity = np.diff(x, axis=0)
    acceleration = np.diff(velocity, axis=0)
    return {'drift': float(np.linalg.norm(x[-1] - x[0]) / np.sqrt(x.shape[1])),
            'speed_per_frame': float(np.sqrt(np.mean(velocity ** 2))),
            'acceleration_per_frame2': float(np.sqrt(np.mean(acceleration ** 2)))}


def load_segment(archive, speaker):
    name = next(n for n in archive.namelist() if n.endswith(f'/0_{speaker}_11.wav'))
    with wave.open(io.BytesIO(archive.read(name))) as w:
        raw = np.frombuffer(w.readframes(w.getnframes()), '<i2').astype(np.float32) / 32768
    x = resample_poly(raw, 2, 1).astype(np.float32)
    if len(x) < SEGMENT:
        raise ValueError('recording too short')
    # Select a high-energy 160 ms region. This is a speech proxy, not a verified steady vowel.
    power = np.convolve(x * x, np.ones(SEGMENT), mode='valid')
    index = int(np.argmax(power))
    return x[index:index + SEGMENT]


def main():
    torch.set_num_threads(3)
    model_path = DATA / 'model/wavlm'
    processor = Wav2Vec2FeatureExtractor.from_pretrained(model_path, local_files_only=True)
    wavlm = WavLMModel.from_pretrained(model_path, local_files_only=True).eval()
    results = {name: {'shift': [], 'context': [], 'motion': [], 'probe': [], 'groups': [], 'labels': []}
               for name in ('wavlm', 'ranking', 'masked', 'ranking_display', 'masked_display')}
    rng = np.random.default_rng(71)
    noise = rng.normal(0, 0.005, LENGTH).astype(np.float32)
    frame_cache = {}
    with zipfile.ZipFile(DATA / 'fsdd-1.0.10.zip') as archive, torch.inference_mode():
        for speaker in SPEAKERS:
            segment = load_segment(archive, speaker)
            frame_cache[speaker] = []
            for context, start in ((np.zeros(LENGTH), STARTS[0]), (np.zeros(LENGTH), STARTS[1]), (noise, STARTS[0])):
                samples = canvas(segment, start, context)
                inputs = processor(samples, sampling_rate=RATE, return_tensors='pt')
                frame_cache[speaker].append(wavlm(**inputs, output_hidden_states=True).hidden_states[9][0].numpy())
        for held in SPEAKERS:
            folder = DATA / 'smoothness/runs' / f'digits-{held}-11'
            with np.load(folder / 'prep.npz') as saved:
                prep = {key: saved[key] for key in saved.files}
            encoders = {'ranking': restore(folder, 'A'), 'masked': restore(folder, 'B')}
            scales = {'wavlm': prep['std']}
            for name, branch in [('ranking', 'A'), ('masked', 'B')]:
                scales[name] = np.asarray(json.loads((folder / f'{branch}.json').read_text())['log']['training_std'])
                scales[name + '_display'] = np.ones(3)
            fold = {name: {'x': [], 'y': [], 'groups': []} for name in results}
            for speaker in SPEAKERS:
                outputs = []
                for frames, start in zip(frame_cache[speaker], (STARTS[0], STARTS[1], STARTS[0]), strict=True):
                    item = {'wavlm': aligned_slice(frames, start)}
                    for name, encoder in encoders.items():
                        path = predict(encoder, [frames], prep['mean'], prep['std'])[0]
                        item[name] = aligned_slice(path, start)
                        item[name + '_display'] = (item[name] - prep['center']) @ prep['axes'].T / prep['scale']
                    outputs.append(item)
                for name, result in results.items():
                    a, b, c = (item[name] for item in outputs)
                    if speaker == held:
                        result['shift'].append(change_metrics(a, b, scales[name]))
                        result['context'].append(change_metrics(a, c, scales[name]))
                        result['motion'].append(motion(a, scales[name]))
                    for path, label in ((a, STARTS[0] / RATE), (b, STARTS[1] / RATE)):
                        fold[name]['x'].append(path.mean(axis=0))
                        fold[name]['y'].append(label)
                        fold[name]['groups'].append(speaker)
            for name, item in fold.items():
                x, y, groups = np.asarray(item['x']), np.asarray(item['y']), np.asarray(item['groups'])
                train = groups != held
                reg = Ridge(alpha=1.0).fit(x[train], y[train])
                results[name]['probe'].extend(reg.predict(x[~train]).tolist())
                results[name]['labels'].extend(y[~train].tolist())
    summary = {}
    for name, r in results.items():
        motions = {key: float(np.mean([v[key] for v in r['motion']])) for key in r['motion'][0]}
        summary[name] = {'mean_normalized_shift_rms': float(np.mean(r['shift'])),
                         'mean_normalized_context_rms': float(np.mean(r['context'])),
                         'motion': motions,
                         'held_speaker_position_probe_r2': float(r2_score(r['labels'], r['probe']))}
    paired = {}
    for suffix in ('', '_display'):
        delta = np.subtract(results['masked'+suffix]['shift'], results['ranking'+suffix]['shift'])
        paired['masked'+suffix] = dict(increased=int((delta > 0).sum()),
                                      decreased=int((delta < 0).sum()), tied=int((delta == 0).sum()))
    print(json.dumps({'paired_shift': paired, 'protocol': {'speakers': len(SPEAKERS), 'segment_ms': SEGMENT / RATE * 1000,
                                  'position_seconds': [v / RATE for v in STARTS], 'canvas_seconds': LENGTH / RATE,
                                  'limitations': ['High-energy 160 ms segment is not independently verified stable',
                                      'Elapsed and relative positions are confounded at fixed length',
                                      'Each position probe trains on other voices using the same fold checkpoint',
                                      'Noise is synthetic, not a controlled comparison of surrounding speech',
                                      'WavLM normalizes each complete canvas', 'One utterance and one seed per speaker']},
                      'results': summary}, indent=2, allow_nan=False))


if __name__ == '__main__':
    main()
