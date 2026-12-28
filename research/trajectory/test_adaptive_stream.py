import numpy as np

from adaptive_stream import RATE, batches, queue, simulate, summarize


def test_batches_flush_and_no_future():
    assert list(batches(22, 4, 2, 2, 0)) == [
        (0, 2, 6), (2, 4, 10), (4, 6, 14), (6, 8, 18), (8, 10, 22)
    ]
    assert list(batches(23, 4, 2, 4, 2)) == [(0, 4, 14), (4, 8, 22), (8, 10, 23)]
    assert queue(10, 20, 3) == 23
    assert queue(30, 20, 3) == 33


def test_simulation_timeline_summary_and_determinism():
    samples = np.arange(23, dtype=float)
    seen = []
    def encode(x):
        seen.append(len(x))
        return np.column_stack([np.arange(1, 1 + (len(x) - 4) // 2 + 1),
                                np.ones(1 + (len(x) - 4) // 2)])
    def project(x):
        return np.column_stack([x, x[:, 0]])
    whole = encode(samples)
    seen.clear()
    times = iter(np.arange(100) * 0.001)
    rows, rtf = simulate(samples, 4, 2, 4, 2, encode, project, whole, project(whole), lambda: next(times))
    assert seen == [14, 22, 23]
    assert [r['frame'] for r in rows] == list(range(10))
    assert rows[0]['buffer_ms'] == (14 - 1.5) * 1000 / RATE
    assert rows[0]['latency_ms'] == rows[0]['buffer_ms'] + 2
    assert rows[4]['latency_ms'] > rows[4]['buffer_ms'] + 2
    assert all(np.isclose(r['cosine'], 1) and r['mae_0'] == 0 for r in rows)
    augmented = [dict(clip='a', **r, rtf=rtf) for r in rows]
    summary = summarize(augmented)
    assert summary['frames'] == 10 and summary['clips'] == 1
    assert summary['mae_0_mean'] == 0 and summary['rtf_mean'] == rtf
    assert summary['latency_ms_p95'] == np.percentile([r['latency_ms'] for r in rows], 95)
    times = iter(np.arange(100) * 0.002)
    again, _ = simulate(samples, 4, 2, 4, 2, encode, project, whole, project(whole), lambda: next(times))
    for a, b in zip(rows, again, strict=True):
        for field in ('frame', 'prefix_samples', 'buffer_ms', 'cosine', 'mae_0', 'mae_1', 'mae_2'):
            assert a[field] == b[field]


def test_one_final_prefix_when_lookahead_reaches_end():
    assert list(batches(22, 4, 2, 2, 4)) == [(0, 2, 14), (2, 4, 18), (4, 10, 22)]
