"""Score pinned local WakeHuBERT streaming and EnCodec encoder weights."""
import json
from time import perf_counter

import numpy as np
import onnxruntime as ort
import torch
from scipy.signal import resample_poly
from transformers import EncodecModel

from streambench import DATA, inventory, score_sequences, split


def wake_frames(session, audio, times):
    state = {i.name: np.zeros(i.shape, np.float32) for i in session.get_inputs()[1:]}
    frames = []
    # Flush the five-frame training lag and drop initial outputs.
    chunks = np.pad(audio, (0, (-len(audio)) % 320 + 1600)).reshape(-1, 320)
    for chunk in chunks:
        start = perf_counter()
        y, *new = session.run(None, {'waveform': chunk[None], **state})
        state = dict(zip(state, new, strict=True))
        times.append(perf_counter() - start)
        frames.append(y[0])
    return np.concatenate(frames)[5:]


@torch.inference_mode()
def main():
    torch.set_num_threads(1)
    opts = ort.SessionOptions()
    opts.intra_op_num_threads = 1
    session = ort.InferenceSession(str(DATA/'model/wake/wakehubert_stream.onnx'), opts)
    codec = EncodecModel.from_pretrained(DATA/'model/encodec24', local_files_only=True).eval()
    _, audio, _, _ = inventory()
    _, _, rows = split(json.loads((DATA/'cvc/manifest.json').read_text()))
    pilot = [r for r in rows if r['speed'] == 'fast' and r['prompt'] in ('kal','tal','puk','tuk')]
    wake, latent, times = {}, {}, []
    wake_frames(session, audio[rows[0]['id']], [])
    for row in rows:
        key = row['id']
        x = audio[key]
        wake[key] = wake_frames(session, x, times)
        wave = torch.from_numpy(resample_poly(x, 3, 2))[None, None]
        latent[key] = codec.encoder(wave)[0].T.numpy()
    result = {name: {'pilot': score_sequences(seq, pilot), 'full': score_sequences(seq, rows)}
              for name, seq in [('wake', wake), ('encodec_offline', latent)]}
    result['wake'].update(p95_compute_ms=float(np.percentile(times, 95)*1000),
                          compute_rtf=sum(times)/sum(len(audio[r['id']])/16000 for r in rows),
                          calls=len(times), target_lag_ms=100)
    print(json.dumps(result, indent=2, allow_nan=False))


if __name__ == '__main__':
    main()
