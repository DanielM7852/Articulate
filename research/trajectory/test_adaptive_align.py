from itertools import product

import numpy as np
import pytest

from adaptive_align import MODES, SEEDS, indices, metrics, reference, select, summarize


def test_stretch_and_extra_frames():
    template = np.arange(4.0)[:, None]
    query = np.repeat(template, 2, axis=0)
    assert indices('time', template, query).tolist() == [0, 1, 2, 3, 3, 3, 3, 3]
    assert indices('offline', template, query).tolist() == [0, 0, 1, 1, 2, 2, 3, 3]
    assert len(indices('online', template, query)) == 8
    screen = np.repeat(query, 3, axis=1)
    target = np.repeat(template, 3, axis=1)
    result = metrics(template, query, target, template[:, 0], template[:, 0], screen, 'offline')
    assert result['all_mae'] == 0 and result['within_band'] == 1
    assert result['duration_ratio'] == 2 and result['final_progress'] == 1


def test_reference_direction_and_band():
    template = np.arange(3.0)[:, None]
    stretched = np.repeat(template, 2, axis=0)
    screens = [np.repeat(template, 3, axis=1), np.repeat(stretched + 1, 3, axis=1),
               np.repeat(stretched - 1, 3, axis=1)]
    mean, low, high = reference([template, stretched, stretched], screens)
    np.testing.assert_array_equal(mean[:, 0], template[:, 0])
    np.testing.assert_array_equal(low, template[:, 0] - 1)
    np.testing.assert_array_equal(high, template[:, 0] + 1)
    screen = np.repeat((template + 1), 3, axis=1)
    assert metrics(template, template, mean, low, high, screen, 'time')['within_band'] == 1
    screen[0, 0] += 0.01
    assert metrics(template, template, mean, low, high, screen, 'time')['within_band'] == pytest.approx(2 / 3)


def test_selection_and_counts():
    prompts = sorted('bak ban big bis bul das dug had hal has his hun kal kiz kum lan lim mal mat mis miz mul pim puk put ral riz ruk rus sig sum tal tid tig tuk tup'.split())
    training = [dict(id=f'{p}-{s}-{i}', speaker='male', speed=s, prompt=p, repetition=i)
                for p, s, i in product(prompts, ('fast', 'slow'), range(3))]
    evaluation = [dict(id=f'{speaker}-{speed}-{p}', speaker=speaker, speed=speed, prompt=p)
                  for speaker, speed, p in product(('female', 'male'), ('fast', 'slow'), prompts)]
    refs, queries, pairs = select(training, evaluation, 'female')
    assert len(refs) == 36 and len(queries) == 72 and len(pairs) == 27


def test_summary_paired_choices_and_counts():
    rows = []
    prompts = sorted('bak ban big bis bul das dug had hal has his hun kal kiz kum lan lim mal mat mis miz mul pim puk put ral riz ruk rus sig sum tal tid tig tuk tup'.split())
    for held, seed, mode, speed, prompt in product(('female', 'male'), SEEDS, MODES, ('fast', 'slow'), prompts):
        for target in prompts:
            if target != prompt and target[1:] != prompt[1:]:
                continue
            matching = target == prompt
            value = 0.0 if matching else 1.0
            rows.append(dict(held=held, seed=seed, mode=mode, speed=speed, query=prompt,
                             query_prompt=prompt, target=target, matching=matching,
                             height_mae=value, radius_mae=value, colour_mae=value, all_mae=value,
                             within_band=1.0, final_progress=1.0, full_distance=value))
    summary = summarize(rows)
    assert len(summary) == 36
    assert all(r['accuracy_all'] == r['accuracy_height'] == r['accuracy_full'] == 1 for r in summary)
    for row in rows:
        row['all_mae'] = 0.0
    assert all(r['accuracy_all'] == 0.5 for r in summarize(rows))
    assert summarize(rows) == summarize(rows)
