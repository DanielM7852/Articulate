import numpy as np
import pytest

from streambench import dtw_distance, score_sequences, windows


def test_dtw_and_matched_cross_speaker_onsets():
    assert dtw_distance(np.array([[1.0], [1.0]]), np.array([[1.0]])) == 0
    rows = [dict(id=f'{s}-{p}', speaker=s, prompt=p, speed='fast')
            for s in ('a', 'b') for p in ('pak', 'tak')]
    seq = {r['id']: np.full((3, 2), 0 if r['prompt'] == 'pak' else 5.) for r in rows}
    result = score_sequences(seq, rows)
    assert result['identification_accuracy'] == result['onset_accuracy'] == 1
    assert result['onset_examples'] == 4
    with pytest.raises(ValueError):
        score_sequences(seq, rows[:-1])


def test_frame_geometry_and_right_padding():
    audio = np.arange(1040, dtype=np.float32)
    short = windows(audio, 320, pad=True)
    normal = windows(audio, 400)
    assert short.shape == (3, 400)
    assert normal.shape == (3, 400)
    np.testing.assert_array_equal(short[1, :320], audio[320:640])
    assert np.all(short[:, 320:] == 0)
    np.testing.assert_array_equal(normal[1], audio[320:720])
