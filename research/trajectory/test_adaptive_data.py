import hashlib
import io
import wave
import zipfile

import numpy as np
import pytest

import adaptive_data as subject


def wav(samples):
    buffer = io.BytesIO()
    with wave.open(buffer, 'wb') as out:
        out.setparams((1, 2, 8000, len(samples), 'NONE', 'not compressed'))
        out.writeframes(np.asarray(samples, dtype='<i2').tobytes())
    return buffer.getvalue()


def test_inventory_accounts_for_missing_short_duplicates_and_manifest(tmp_path):
    path = tmp_path / 'input.zip'
    signal = np.arange(250, dtype=np.int16)
    payload = wav(signal)
    samples_hash = hashlib.sha256(subject.read_audio(payload).tobytes()).hexdigest()
    with zipfile.ZipFile(path, 'w') as archive:
        archive.writestr('0_george_11.wav', payload)
        archive.writestr('0_george_12.wav', payload)
        archive.writestr('0_george_13.wav', wav([1] * 100))
        archive.writestr('0_george_14.wav', wav(signal + 1))
    digest = subject.sha256(path)
    manifest = {'archive_sha256': digest, 'rows': [
        {'speaker': s, 'id': f'old_{s}', 'sha256': samples_hash if s == 'jackson' else s}
        for s in subject.SPEAKERS]}
    rows, audio, excluded = subject.inventory(path, manifest, digest)
    reasons = {r['id']: r['reason'] for r in excluded}
    assert len(rows) + len(excluded) == 2340
    assert [r['id'] for r in rows] == ['0_george_14']
    assert len(audio['0_george_14']) == 500
    assert reasons['0_george_11'] == reasons['0_george_12'] == 'duplicate_audio_or_manifest_overlap'
    assert reasons['0_george_13'] == 'too_short'
    assert reasons['0_george_15'] == 'missing'


def test_acoustic_frame_boundaries():
    for n in (400, 719, 720, 1040):
        obs = subject.acoustic(np.ones(n, dtype=np.float32))
        assert all(len(v) == (n - 400) // 320 + 1 for v in obs.values())
    with pytest.raises(ValueError):
        subject.acoustic(np.ones(399))


def test_nonoverwrite_before_any_loading(tmp_path):
    output = tmp_path / 'extension.npz'
    output.write_bytes(b'existing')
    with pytest.raises(FileExistsError):
        subject.prepare(output)
    assert output.read_bytes() == b'existing'
    output.unlink()
    output.with_suffix('.json').write_text('existing')
    with pytest.raises(FileExistsError):
        subject.prepare(output)


def test_extract_batch_requests_attention_mask_and_preserves_shape():
    class Processor:
        def __call__(self, samples, **kwargs):
            assert kwargs == dict(sampling_rate=16000, padding=True, return_tensors='pt',
                                  return_attention_mask=True)
            return {'samples': samples}

    class Model:
        def __call__(self, samples):
            class Output:
                last_hidden_state = subject.torch.zeros((len(samples), 2, 1024))
            return Output()

    result = subject.extract_batch(Model(), Processor(), [np.ones(720)])
    assert result.shape == (1, 2, 1024)
    assert np.isfinite(result).all()
