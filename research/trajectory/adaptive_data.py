"""Extract fresh WavLM features for the held FSDD takes 11–49."""

import argparse
import hashlib
import io
import json
import os
from pathlib import Path
import resource
import tempfile
import time
import wave
import zipfile

import numpy as np
from scipy.signal import resample_poly
import torch

from digit_audio import DIGEST
from pilot import Assets, DATA, LAYER, RATE, sha256
from smooth_regions import acoustic

SPEAKERS = ('george', 'jackson', 'lucas', 'nicolas', 'theo', 'yweweler')


def read_audio(payload):
    with wave.open(io.BytesIO(payload)) as wav:
        if wav.getparams()[:3] != (1, 2, 8000):
            raise ValueError('Unexpected WAV format')
        raw = wav.readframes(wav.getnframes())
        if len(raw) != 2 * wav.getnframes():
            raise ValueError('Truncated WAV')
    x = np.frombuffer(raw, '<i2').astype(np.float32) / 32768
    return resample_poly(x, 2, 1).astype('<f4')


def inventory(archive_path, manifest, digest=DIGEST):
    """Enumerate every expected take and account for exclusions deterministically."""
    if sha256(archive_path) != digest or manifest['archive_sha256'] != digest:
        raise ValueError('Unexpected digit archive')
    old = manifest['rows']
    if {r['speaker'] for r in old} != set(SPEAKERS):
        raise ValueError('Unexpected manifest speakers')
    old_ids = {r['id'] for r in old}
    seen = {r['sha256'] for r in old}
    rows, samples, excluded = [], {}, []
    with zipfile.ZipFile(archive_path) as archive:
        names = {}
        for path in archive.namelist():
            if path.endswith('.wav'):
                stem = Path(path).stem
                if stem in names:
                    raise ValueError(f'Duplicate archive ID: {stem}')
                names[stem] = path
        for speaker in SPEAKERS:
            for digit in range(10):
                for take in range(11, 50):
                    name = f'{digit}_{speaker}_{take}'
                    if name in old_ids:
                        excluded.append(dict(id=name, reason='manifest_id_overlap'))
                        continue
                    if name not in names:
                        excluded.append(dict(id=name, reason='missing'))
                        continue
                    payload = archive.read(names[name])
                    x = read_audio(payload)
                    sample_hash = hashlib.sha256(x.tobytes()).hexdigest()
                    if len(x) < 400:
                        reason = 'too_short'
                    elif sample_hash in seen:
                        reason = 'duplicate_audio_or_manifest_overlap'
                    else:
                        seen.add(sample_hash)
                        samples[name] = x
                        rows.append(dict(id=name, sha256=sample_hash,
                                         payload_sha256=hashlib.sha256(payload).hexdigest()))
                        continue
                    excluded.append(dict(id=name, reason=reason))
    return rows, samples, excluded


def extract_batch(model, processor, samples):
    inputs = processor(samples, sampling_rate=RATE, padding=True, return_tensors='pt',
                       return_attention_mask=True)
    return model(**inputs).last_hidden_state.numpy()


@torch.inference_mode()
def prepare(output, batch_size=24):
    output = Path(output)
    metadata = output.with_suffix('.json')
    if output.exists() or metadata.exists():
        raise FileExistsError('Refusing to overwrite output or metadata')
    started = time.monotonic()
    manifest = json.loads((DATA / 'digits/manifest.json').read_text())
    archive_path = DATA / 'fsdd-1.0.10.zip'
    rows, audio, excluded = inventory(archive_path, manifest)
    if len(rows) + len(excluded) != 2340 or not rows:
        raise ValueError('Unexpected candidate inventory')
    assets = Assets(DATA / 'model')
    assets.check_model('wavlm')
    from transformers import Wav2Vec2FeatureExtractor, WavLMModel

    path = assets.wavlm_directory()
    processor = Wav2Vec2FeatureExtractor.from_pretrained(path, local_files_only=True)
    model = WavLMModel.from_pretrained(path, local_files_only=True).eval()
    if not (model.config.do_stable_layer_norm and model.config.apply_spec_augment):
        raise ValueError('Unexpected WavLM configuration')
    model.encoder.layers = model.encoder.layers[:LAYER]
    model.encoder.layer_norm = torch.nn.Identity()
    # One cached clip from each speaker, extracted anew through the same batch path.
    old_rows = [next(r for r in manifest['rows'] if r['speaker'] == speaker) for speaker in SPEAKERS]
    with zipfile.ZipFile(archive_path) as archive:
        names = {Path(p).stem: p for p in archive.namelist() if p.endswith('.wav')}
        old_audio = [read_audio(archive.read(names[r['id']])) for r in old_rows]
    old_clean = extract_batch(model, processor, old_audio)
    max_relative = 0.0
    for i, (row, x) in enumerate(zip(old_rows, old_audio, strict=True)):
        n = (len(x) - 400) // 320 + 1
        cache = DATA / 'digits/frames' / manifest['model']['cache_key'] / (row['sha256'] + '.npz')
        with np.load(cache, allow_pickle=False) as entry:
            existing = entry['frames']
            if existing.shape != (n, 1024):
                raise ValueError(f'Cached shape mismatch: {row["id"]}')
            relative = np.linalg.norm(old_clean[i, :n] - existing, axis=1) / np.maximum(
                np.linalg.norm(existing, axis=1), 1e-8)
            if not np.isfinite(relative).all() or np.max(relative) >= .001:
                raise ValueError(f'Cached feature mismatch: {row["id"]}')
            max_relative = max(max_relative, float(np.max(relative)))
    ordered = sorted(rows, key=lambda row: (len(audio[row['id']]), row['id']))
    streams = {k: [] for k in ('clean', 'change', 'active', 'voiced')}
    lengths, audio_lengths = [], []
    for start in range(0, len(ordered), batch_size):
        batch = ordered[start:start + batch_size]
        samples = [audio[r['id']] for r in batch]
        clean = extract_batch(model, processor, samples)
        for i, x in enumerate(samples):
            n = (len(x) - 400) // 320 + 1
            frames = clean[i, :n]
            obs = acoustic(x)
            if frames.shape != (n, 1024) or not np.isfinite(frames).all() or any(len(v) != n for v in obs.values()):
                raise ValueError(f'Invalid extracted shape or features: {batch[i]["id"]}')
            lengths.append(n)
            audio_lengths.append(len(x))
            streams['clean'].append(frames.copy())
            for key in obs:
                streams[key].append(obs[key])
        print(f'Extracted {min(start + batch_size, len(ordered))}/{len(ordered)}', flush=True)
    output.parent.mkdir(parents=True, exist_ok=True)
    temps = []
    published = []
    try:
        for suffix in ('.npz', '.json'):
            fd, name = tempfile.mkstemp(prefix='.extension-', suffix=suffix, dir=output.parent)
            os.close(fd)
            temps.append(Path(name))
        np.savez(temps[0], ids=[r['id'] for r in ordered], lengths=lengths,
                 audio_lengths=audio_lengths, audio=np.concatenate([audio[r['id']] for r in ordered]),
                 **{k: np.concatenate(v) for k, v in streams.items()})
        info = dict(archive_sha256=DIGEST, sha256=sha256(temps[0]), retained=ordered,
                    exclusions=excluded, candidates=2340, validation_ids=[r['id'] for r in old_rows],
                    max_frame_relative=max_relative, seconds=time.monotonic() - started,
                    peak_rss_kib=resource.getrusage(resource.RUSAGE_SELF).ru_maxrss)
        temps[1].write_text(json.dumps(info, indent=2) + '\n')
        for tmp, dest in zip(temps, (output, metadata), strict=True):
            os.link(tmp, dest)  # Atomic and refuses overwrite even under a race.
            published.append(dest)
    except BaseException:
        for dest in published:
            dest.unlink()
        raise
    finally:
        for tmp in temps:
            tmp.unlink(missing_ok=True)


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--output', type=Path, default=DATA / 'adaptive/extension.npz')
    parser.add_argument('--batch-size', type=int, default=24)
    args = parser.parse_args()
    if args.batch_size < 1:
        parser.error('--batch-size must be positive')
    prepare(args.output, args.batch_size)


if __name__ == '__main__':
    main()
