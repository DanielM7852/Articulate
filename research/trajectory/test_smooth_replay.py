"""Exercise the offline replay export and its input validation."""

import base64
import io
import json
import re
import wave

import numpy as np
import pytest

from smooth_replay import METHODS, export


def example(label="A recording", width=10, duration=0.4):
    path = np.zeros((width, 3), dtype=np.float32)
    path[:, 0] = np.arange(width) / 3
    return {
        "id": "clip-one",
        "label": label,
        "detail": "one speaker",
        "audio": np.linspace(-0.5, 0.5, int(16000 * duration), dtype=np.float32),
        "displays": {method: path.copy() for method in METHODS},
        "stable": np.array([True] * width),
        "event": np.array([False] * (width - 1) + [True]),
    }


def payload(path):
    html = path.read_text(encoding="utf-8")
    match = re.search(r'<script id="replay-data" type="application/json">(.*?)</script>', html)
    assert match
    return html, json.loads(match.group(1))


def test_export_is_self_contained_safe_and_deterministic(tmp_path):
    ex = example('</script><script>alert("x")</script> &')
    other = example(width=12, duration=0.8)
    other["id"] = "clip-two"
    other["displays"]["B"][:, 1] = -7
    first, second = tmp_path / "one.html", tmp_path / "two.html"
    export(first, [ex, other])
    export(second, [ex, other])
    assert first.read_bytes() == second.read_bytes()
    html, data = payload(first)
    assert ex["label"] not in html
    assert data["examples"][0]["label"] == ex["label"]
    assert data["extent"][1] == 7
    assert data["seconds"] == 0.8
    assert set(data["examples"][0]["displays"]) == set(METHODS)
    assert data["examples"][0]["event"][-1]
    url = data["examples"][0]["audio"]
    with wave.open(io.BytesIO(base64.b64decode(url.split(",", 1)[1]))) as wav:
        assert (wav.getnchannels(), wav.getframerate(), wav.getnframes()) == (1, 16000, 6400)
    # Attribution links may be followed manually. Load no external resources.
    assert 'src="http' not in html and 'href="http' not in re.sub(r"<a [^>]*>", "", html)
    assert 'id="scrub"' in html and 'id="audio"' in html


def test_rejects_inconsistent_or_nonfinite_inputs(tmp_path):
    ex = example()
    ex["displays"]["B"] = np.zeros((11, 3))
    with pytest.raises(ValueError, match="same frame count"):
        export(tmp_path / "out.html", [ex])
    ex = example()
    ex["displays"]["A"][0, 0] = np.nan
    with pytest.raises(ValueError, match="finite"):
        export(tmp_path / "out.html", [ex])
    ex = example()
    ex["stable"] = [1] * 10
    with pytest.raises(ValueError, match="Boolean"):
        export(tmp_path / "out.html", [ex])
    with pytest.raises(ValueError, match="distinct"):
        export(tmp_path / "out.html", [example(), example()])
