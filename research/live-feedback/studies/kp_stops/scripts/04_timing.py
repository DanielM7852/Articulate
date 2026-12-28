"""How long does the live k / p / t classifier take to compute, per chunk of audio, on one CPU thread?

Timed: kplib.Stream.push (level, periodicity, mel frames) plus nets.Net.proba on the decisions now due. A 10 ms chunk
gives 1 decision, a 50 ms chunk gives 5. Networks: the saved examples cache/net_<model>.npz (test awb, text fold 0).
Not timed: audio capture, transport, screen paint. mlp_eq has no live code path (running per-band average), so it is
not timed. Parameters and multiply-adds count the network only, not the FFTs of the features.
Timing is the one output that differs between reruns; the machine load is recorded next to it.

Rerun: .venv/bin/python studies/kp_stops/scripts/04_timing.py
Output: results/timing.json
"""
import json
import os
import platform
import time

import kplib as K  # sets one thread before numpy loads
import numpy as np
import pandas as pd

import nets

N_CLIPS = 40
TARGET_MS = 1.0


def load_net(name: str) -> nets.Net:
    z = np.load(K.CACHE / f"net_{name}.npz")
    layers = [(z[f"w{i}"], z[f"b{i}"]) for i in range(2) if f"w{i}" in z]
    return nets.Net(z["mu"], z["sd"], layers)


def stats(ms) -> dict:
    a = np.asarray(ms)
    return {"n_chunks": int(len(a)), "median_ms": round(float(np.median(a)), 4),
            "p95_ms": round(float(np.percentile(a, 95)), 4), "max_ms": round(float(a.max()), 4)}


def time_chunks(net, waves, chunk: int) -> tuple[list, list]:
    total, model = [], []
    for x in waves:
        s = K.Stream()
        for i in range(0, len(x) - chunk + 1, chunk):
            t0 = time.perf_counter()
            rows = s.push(x[i:i + chunk])
            t1 = time.perf_counter()
            net.proba(np.stack([r[1] for r in rows]))
            t2 = time.perf_counter()
            total.append((t2 - t0) * 1000)
            model.append((t2 - t1) * 1000)
    return total, model


if __name__ == "__main__":
    clips = pd.read_parquet(K.CACHE / "clips.parquet").clip_id.values
    pick = np.random.default_rng(0).choice(len(clips), N_CLIPS, replace=False)
    waves = [K.read_wav(clips[i]) for i in np.sort(pick)]
    load0 = os.getloadavg()
    out = {"machine": platform.platform(), "cpu_count": os.cpu_count(), "threads": 1, "clips": N_CLIPS,
           "target_ms_per_10ms_hop": TARGET_MS, "models": {}}
    for name in ("lr", "mlp"):
        net = load_net(name)
        time_chunks(net, waves[:3], 160)                       # warm up
        m = {"n_params": net.n_params, "macs_per_decision": net.macs}
        for ms, chunk in ((10, 160), (50, 800)):
            total, model = time_chunks(net, waves, chunk)
            m[f"chunk_{ms}ms"] = {**stats(total), "network_only_median_ms": round(float(np.median(model)), 4)}
        m["meets_target"] = m["chunk_10ms"]["p95_ms"] < TARGET_MS
        out["models"][name] = m
    out["load_average_1_5_15_min_before"] = [round(v, 2) for v in load0]
    out["load_average_1_5_15_min_after"] = [round(v, 2) for v in os.getloadavg()]
    (K.RES / "timing.json").write_text(json.dumps(out, indent=2) + "\n")
    print(json.dumps(out, indent=2))
