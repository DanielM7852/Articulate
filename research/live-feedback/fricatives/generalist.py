"""The existing pretrained phone recognizer (KoelLabs/xlsr-english-01), run two ways.

What the model outputs: wav2vec2 + CTC. For every 20 ms frame it gives a probability distribution over 79 IPA
symbols plus a special *blank* token (id 0, "<pad>"). CTC training lets the model say "blank" whenever it is not
emitting a new phone, so a long sustained /s/ usually shows up as a short *spike* of high P(s) surrounded by blank
frames, not as a steady plateau. That matters for feedback: P(s) is a "this phone is being emitted here" score, not a
"how S-like is the sound right now" meter. We record per frame:
  s_score   P(s) + P(sʰ)          sh_score  P(ʃ)
  blank     P(blank)               other     1 - s - sh - blank  (all other phones)
  sh_share  sh / (s + sh) when s + sh >= 0.05, else NaN. A 0.5 here means the model is torn between the two symbols,
            NOT that the sound is acoustically halfway between S and SH. It is reported so it can be checked as a
            feedback signal, not assumed to be one.

offline(): the whole clip in one pass. The transformer is bidirectional, so every frame sees the future as well as
           the past. Best case accuracy, but impossible live -> always flagged offline-only.
live():    replays the clip through Articulate's real StreamSession exactly as ws /ws/phones does: 50 ms chunks
           arrive, every 100 ms the latest <= 2 s window is decoded (once >= 500 ms has arrived), windows below the
           RMS gate are skipped, and only frames new since the previous message are kept. Each kept frame therefore
           sees 0-100 ms of future audio. Its delay is (window end + inference time) - frame time.
"""
from __future__ import annotations

import os
import sys
import time
from dataclasses import dataclass

import numpy as np

from . import config

FRAME_MS = 20.0


def _import_phones():
    os.environ.setdefault("PHONES_MODELS_DIR", str(config.PHONES_MODELS_DIR))
    os.environ.setdefault("PHONES_MODEL_ID", config.MODEL_ID)
    if str(config.PHONES_SRC) not in sys.path:
        sys.path.insert(0, str(config.PHONES_SRC))
    import phones.config
    import phones.ctc
    import phones.engine
    import phones.stream
    return phones


@dataclass
class FrameScores:
    t: np.ndarray        # frame centre, seconds (clip time)
    s: np.ndarray
    sh: np.ndarray
    blank: np.ndarray
    other: np.ndarray
    delay_ms: np.ndarray  # live: display delay of each frame; offline: NaN

    @property
    def sh_share(self) -> np.ndarray:
        tot = self.s + self.sh
        with np.errstate(invalid="ignore", divide="ignore"):
            return np.where(tot >= 0.05, self.sh / tot, np.nan)

    def __len__(self) -> int:
        return len(self.t)


class Generalist:
    def __init__(self, backend: str | None = None):
        if backend:
            os.environ["PHONES_BACKEND"] = backend
        ph = _import_phones()
        self.ph = ph
        self.settings = ph.config.Settings()
        model_dir = self.settings.model_dir
        if not (model_dir / "model.safetensors").exists() and not (model_dir / "pytorch_model.bin").exists():
            raise FileNotFoundError(
                f"No weights in {model_dir}. Accept the licence at https://huggingface.co/{config.MODEL_ID}, log in, "
                f"then run services/phones/scripts/download_model.py, or set PHONES_MODELS_DIR."
            )
        self.rec = ph.engine.load_recognizer(self.settings)
        tok2id = {v: k for k, v in self.rec.id2tok.items()}
        self.s_ids = [tok2id[t] for t in config.S_TOKENS if t in tok2id]
        self.sh_ids = [tok2id[t] for t in config.SH_TOKENS if t in tok2id]
        self.blank_id = self.rec.blank_id
        self.rec.logits(np.random.default_rng(0).standard_normal(32000).astype(np.float32) * 0.1)  # warm up

    @property
    def describe(self) -> dict:
        return {
            "model_id": self.rec.model_id, "engine": self.rec.engine_name, "device": self.rec.device,
            "vocab_size": len(self.rec.id2tok), "blank_id": self.blank_id, "frame_ms": FRAME_MS,
            "s_tokens": [self.rec.id2tok[i] for i in self.s_ids], "sh_tokens": [self.rec.id2tok[i] for i in self.sh_ids],
            "hop_ms": self.settings.hop_ms, "window_ms": self.settings.window_ms,
            "min_window_ms": self.settings.min_window_ms, "silence_rms": self.settings.silence_rms,
        }

    def _scores(self, logits: np.ndarray) -> tuple[np.ndarray, np.ndarray, np.ndarray, np.ndarray]:
        p = self.ph.ctc.softmax(logits)
        s = p[:, self.s_ids].sum(axis=1)
        sh = p[:, self.sh_ids].sum(axis=1)
        blank = p[:, self.blank_id]
        return s, sh, blank, np.clip(1.0 - s - sh - blank, 0.0, 1.0)

    def offline(self, x: np.ndarray) -> tuple[FrameScores, list, float]:
        """Whole clip, full bidirectional context. Returns (scores, greedy phones, inference ms)."""
        t0 = time.perf_counter()
        lg = self.rec.logits(x)
        ms = (time.perf_counter() - t0) * 1000.0
        s, sh, blank, other = self._scores(lg)
        t = (np.arange(len(lg)) + 0.5) * FRAME_MS / 1000.0
        phones = self.ph.ctc.greedy_decode(lg, self.rec.id2tok, self.blank_id, FRAME_MS)
        return FrameScores(t, s, sh, blank, other, np.full(len(t), np.nan)), phones, ms

    def live(self, x: np.ndarray, chunk_ms: float = 50.0) -> tuple[FrameScores, list, list[float]]:
        """Replay through the production StreamSession. Returns (frame scores, committed+final phones, per-hop ms)."""
        sess = self.ph.stream.StreamSession(self.settings)
        sr = self.settings.sample_rate
        pcm = (np.clip(x, -1.0, 1.0) * 32767.0).astype("<i2")
        step = int(sr * chunk_ms / 1000)
        cols: dict[str, list] = {k: [] for k in ("t", "s", "sh", "blank", "other", "delay_ms")}
        hop_ms: list[float] = []
        phones_out: list = []
        last_end = float("-inf")
        last_provisional: list = []
        for i in range(0, len(pcm), step):
            sess.push_pcm16(pcm[i : i + step].tobytes())
            if not sess.due():  # same check-and-schedule as the ws handler in services/phones/src/phones/app.py
                continue
            sess.next_infer_at = sess.total + int(sr * self.settings.hop_ms / 1000)
            wave, start_ms, end_ms = sess.window()
            if self.ph.ctc.rms(wave) < self.settings.silence_rms:
                out = sess.finish([], end_ms, 0.0)  # silence gate: no frames sent
                last_end = max(last_end, end_ms)
                phones_out += out["committed"]
                last_provisional = out["provisional"]
                continue
            t0 = time.perf_counter()
            lg = self.rec.logits(wave)
            ms = (time.perf_counter() - t0) * 1000.0
            hop_ms.append(ms)
            phones = self.ph.ctc.greedy_decode(lg, self.rec.id2tok, self.blank_id, FRAME_MS, start_ms)
            out = sess.finish(phones, end_ms, ms)
            phones_out += out["committed"]
            last_provisional = out["provisional"]
            s, sh, blank, other = self._scores(lg)
            tc = start_ms + (np.arange(len(lg)) + 0.5) * FRAME_MS
            new = (tc > last_end) & (tc <= end_ms)
            last_end = max(last_end, end_ms)
            cols["t"] += list(tc[new] / 1000.0)
            cols["s"] += list(s[new])
            cols["sh"] += list(sh[new])
            cols["blank"] += list(blank[new])
            cols["other"] += list(other[new])
            cols["delay_ms"] += list(end_ms + ms - tc[new])
        arr = {k: np.asarray(v, dtype=float) for k, v in cols.items()}
        return FrameScores(**arr), phones_out + last_provisional, hop_ms
