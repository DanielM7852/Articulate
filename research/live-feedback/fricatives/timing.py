"""Real-time replay timing: how long each system takes per chunk of incoming audio on this machine, and the total
delay budget from a sound happening to its value being ready to draw (excluding screen paint, ~8-16 ms)."""
from __future__ import annotations

import json
import platform
import subprocess
import time
from pathlib import Path

import numpy as np
import pandas as pd

from . import manifest
from .acoustic import FEATURES, WIN_MS, AcousticStream, Anchors
from .audio import load_wav


def _hardware() -> dict:
    def sh(cmd):
        try:
            return subprocess.run(cmd, capture_output=True, text=True, timeout=5).stdout.strip()
        except Exception:  # noqa: BLE001
            return ""
    import torch
    return {"platform": platform.platform(), "machine": platform.machine(),
            "cpu": sh(["sysctl", "-n", "machdep.cpu.brand_string"]),
            "ram_gb": round(int(sh(["sysctl", "-n", "hw.memsize"]) or 0) / 2**30, 1),
            "python": platform.python_version(), "torch": torch.__version__,
            "mps": bool(torch.backends.mps.is_available())}


def _stats(ms: list[float]) -> dict:
    a = np.asarray(ms)
    if len(a) == 0:
        return {"n": 0}
    return {"n": int(len(a)), "median_ms": round(float(np.median(a)), 3), "p95_ms": round(float(np.percentile(a, 95)), 3),
            "max_ms": round(float(a.max()), 3)}


def run_timing(manifest_path: Path, cache: Path, n_clips: int = 40, n_cpu_clips: int = 3) -> dict:
    clips = list(manifest.by_clip(manifest.load(manifest_path)).items())
    rng = np.random.default_rng(0)
    n_clips = min(n_clips, len(clips))
    pick = [clips[i] for i in rng.choice(len(clips), n_clips, replace=False)]
    waves = [load_wav(ivs[0].wav_path)[0] for _, ivs in pick]
    rep: dict = {"hardware": _hardware(), "clips": n_clips}

    # Acoustic stream + rule + a 5-input logistic regression, per chunk, single thread, Python/numpy.
    from sklearn.linear_model import LogisticRegression
    lr = LogisticRegression().fit(np.random.default_rng(1).standard_normal((50, 5)), np.arange(50) % 2)
    anchors = Anchors()
    for chunk_ms in (50, 10):
        per = []
        for x in waves:
            st = AcousticStream()
            step = int(16 * chunk_ms)
            for i in range(0, len(x), step):
                t0 = time.perf_counter()
                f = st.push(x[i : i + step])
                if len(f["t"]):
                    anchors.position(f["centroid"])
                    lr.predict_proba(np.stack([f[k] for k in FEATURES], axis=1))
                per.append((time.perf_counter() - t0) * 1000)
        rep[f"acoustic_per_chunk_{chunk_ms}ms"] = _stats(per)

    meta = json.loads((cache / "generalist_meta.json").read_text())
    rep["generalist_mps_per_hop"] = {**_stats(meta["hop_infer_ms"]), "engine": meta["engine"],
                                     "note": "2 s window (shorter at stream start), measured during the full live replay"}
    gen = pd.read_parquet(cache / "generalist_frames.parquet")
    live = gen[gen["mode"] == "live"].delay_ms.values
    rep["generalist_live_frame_delay_ms"] = {
        "median": round(float(np.median(live)), 1), "p95": round(float(np.percentile(live, 95)), 1),
        "includes": "50 ms chunking + waiting for the next 100 ms hop + inference; frames from the first 500 ms "
                    "of a stream wait longer (the first decode happens at 500 ms)"}

    # A clean GPU measurement (the replay's own timings ran alongside other jobs on this machine).
    from .generalist import Generalist
    g_gpu = Generalist()
    hops = []
    for x in waves[:10]:
        hops += g_gpu.live(x)[2]
    rep["generalist_gpu_per_hop_clean"] = {**_stats(hops), "engine": g_gpu.rec.engine_name}
    del g_gpu

    # The same model on CPU, for machines without a usable GPU.
    try:
        g = Generalist(backend="torch-cpu")
        hops = []
        for x in waves[:n_cpu_clips]:
            hops += g.live(x)[2]
        rep["generalist_cpu_per_hop"] = {**_stats(hops), "keeps_up_with_100ms_hop": bool(np.percentile(hops, 95) < 100)}
    except Exception as e:  # noqa: BLE001
        rep["generalist_cpu_per_hop"] = {"error": str(e)}

    a50 = rep["acoustic_per_chunk_50ms"]["median_ms"]
    rep["delay_budget_ms"] = {
        "acoustic_50ms_chunks": {
            "window_centre_lag": WIN_MS / 2, "chunk_wait_mean": 25.0, "chunk_wait_max": 50.0, "processing": a50,
            "total_mean": round(WIN_MS / 2 + 25.0 + a50, 1), "total_max": round(WIN_MS / 2 + 50 + a50, 1)},
        "acoustic_10ms_chunks": {
            "total_mean": round(WIN_MS / 2 + 5.0 + rep["acoustic_per_chunk_10ms"]["median_ms"], 1),
            "total_max": round(WIN_MS / 2 + 10 + rep["acoustic_per_chunk_10ms"]["max_ms"], 1)},
        "ema_smoothing_alpha_0.3": {"extra_mean": round((1 - 0.3) / 0.3 * 10, 1)},
        "generalist_live": {"measured_median": rep["generalist_live_frame_delay_ms"]["median"],
                            "measured_p95": rep["generalist_live_frame_delay_ms"]["p95"]},
        "not_included": "browser capture (~3-10 ms), WebSocket transport, screen paint (~8-16 ms)",
    }
    return rep
