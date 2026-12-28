"""Paths and constants. Every path can be overridden with an environment variable so the experiment runs on another
machine without code edits."""
from __future__ import annotations

import os
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
DATA = Path(os.environ.get("FRIC_DATA", ROOT / "data"))
RESULTS = Path(os.environ.get("FRIC_RESULTS", ROOT / "studies" / "s_vs_sh" / "results"))

# The existing recognizer lives in this repository (services/phones). We import its code rather than copy it, so
# the benchmark runs the production normalisation, chunking and stream-window logic.
PHONES = ROOT.parents[1] / "services" / "phones"
PHONES_SRC = Path(os.environ.get("ARTICULATE_PHONES_SRC", PHONES / "src"))
# Gated AGPL weights; downloaded once by services/phones/scripts/download_model.py.
PHONES_MODELS_DIR = Path(os.environ.get("PHONES_MODELS_DIR", PHONES / "models"))
MODEL_ID = os.environ.get("PHONES_MODEL_ID", "KoelLabs/xlsr-english-01")

SAMPLE_RATE = 16000  # everything is analysed at 16 kHz: the generalist's rate, and the ARCTIC release rate

# Generalist vocabulary symbols that count as each target sound. KoelLabs has a rare "sʰ" token; we fold it into s,
# the same way the web app folds aspirated stops into plain ones.
S_TOKENS = ("s", "sʰ")
SH_TOKENS = ("ʃ",)
