"""Pipeline steps. Run `python -m fricatives.run <step> [--manifest PATH]`. Steps, in order:

  manifest    build data/arctic_manifest.csv from CMU ARCTIC (skip for your own manifest)
  generalist  run the pretrained recognizer offline and as a live replay -> data/cache/generalist_*.parquet
  acoustic    causal acoustic measurements for every clip                -> data/cache/acoustic.parquet
  inspect     look at the measurements before training anything          -> results/inspect.json, inspect.png
  specialist  leave-one-speaker-out logistic regression                   -> data/cache/specialist.parquet
  evaluate    every comparison metric, the timestamped CSV                -> results/summary.json, frames_test.csv
  timing      chunked real-time replay timing                             -> results/timing.json
  plot        the diagnostic comparison figure                            -> results/diagnostic.png
"""
from __future__ import annotations

import argparse
import json
import platform
import time
from pathlib import Path

import numpy as np
import pandas as pd

from . import config, manifest
from .audio import load_wav

CACHE = config.DATA / "cache"
DEFAULT_MANIFEST = config.DATA / "arctic_manifest.csv"


def cpath(name: str, args) -> Path:
    """Cache file for this manifest: ARCTIC uses the bare name, other manifests add _<tag>."""
    tag = getattr(args, "tag", "") or ""
    stem, ext = name.rsplit(".", 1)
    return CACHE / (f"{stem}_{tag}.{ext}" if tag else name)


def rpath(name: str, args) -> Path:
    tag = getattr(args, "tag", "") or ""
    stem, ext = name.rsplit(".", 1)
    return config.RESULTS / (f"{stem}_{tag}.{ext}" if tag else name)


def _clips(path: Path) -> dict[str, list[manifest.Interval]]:
    return manifest.by_clip(manifest.load(path))


def _phone_rows(clip: str, mode: str, phones) -> list[dict]:
    out = []
    for p in phones:
        if isinstance(p, dict):
            out.append({"clip_id": clip, "mode": mode, "p": p["p"], "start_s": p["startMs"] / 1000,
                        "end_s": p["endMs"] / 1000, "conf": p["conf"]})
        else:
            out.append({"clip_id": clip, "mode": mode, "p": p.p, "start_s": p.startMs / 1000,
                        "end_s": p.endMs / 1000, "conf": p.conf})
    return out


def step_manifest(args) -> None:
    from . import arctic
    rows = arctic.build(config.DATA / "raw" / "arctic")
    manifest.save(rows, DEFAULT_MANIFEST)
    print(f"wrote {len(rows)} intervals, {len({r.clip_id for r in rows})} clips -> {DEFAULT_MANIFEST}")


def step_generalist(args) -> None:
    from .generalist import Generalist
    clips = _clips(args.manifest)
    g = Generalist()
    frames, phones, hops = [], [], []
    modes = ["offline"] + ([] if args.offline_only else ["live"])
    t0 = time.perf_counter()
    for i, (cid, ivs) in enumerate(clips.items()):
        x, native = load_wav(ivs[0].wav_path)
        for mode in modes:
            if mode == "offline":
                sc, ph, _ = g.offline(x)
            else:
                sc, ph, h = g.live(x, chunk_ms=args.chunk_ms)
                hops += h
            frames.append(pd.DataFrame({
                "clip_id": cid, "speaker_id": ivs[0].speaker_id, "mode": mode, "t": sc.t, "s": sc.s, "sh": sc.sh,
                "blank": sc.blank, "other": sc.other, "delay_ms": sc.delay_ms,
            }))
            phones += _phone_rows(cid, mode, ph)
        if i % 100 == 0:
            print(f"{i}/{len(clips)} clips, {time.perf_counter() - t0:.0f}s", flush=True)
    CACHE.mkdir(parents=True, exist_ok=True)
    pd.concat(frames).to_parquet(cpath("generalist_frames.parquet", args))
    pd.DataFrame(phones).to_parquet(cpath("generalist_phones.parquet", args))
    (cpath("generalist_meta.json", args)).write_text(json.dumps({
        **g.describe, "chunk_ms": args.chunk_ms, "hop_infer_ms": hops,
        "hardware": f"{platform.machine()} {platform.platform()}", "manifest": str(args.manifest),
    }))
    print("done", time.perf_counter() - t0)


DEV_SPEAKERS = ("bdl", "clb")  # the only speakers looked at by eye when making design decisions


def assign_segments(t_lo: np.ndarray, t_hi: np.ndarray, ivs: list[manifest.Interval]):
    """For frames covering [t_lo, t_hi]: the interval that contains the whole span (seg id/label/start) and the label
    at the span's centre. Frames straddling a boundary get seg -1 so they never count as clean examples."""
    starts = np.array([r.start_s for r in ivs])
    ends = np.array([r.end_s for r in ivs])
    labels = np.array([r.label for r in ivs] + [""])
    k = np.searchsorted(starts, t_lo, side="right") - 1
    inside = (k >= 0) & (t_hi <= ends[np.clip(k, 0, None)] + 1e-9)
    seg = np.where(inside, k, -1)
    c = (t_lo + t_hi) / 2
    kc = np.searchsorted(starts, c, side="right") - 1
    in_c = (kc >= 0) & (c < ends[np.clip(kc, 0, None)])
    label_c = labels[np.where(in_c, kc, -1)]
    seg_label = labels[seg]
    seg_start = np.where(seg >= 0, starts[np.clip(seg, 0, None)], np.nan)
    return seg, seg_label, seg_start, label_c


def step_acoustic(args) -> None:
    from . import acoustic as ac
    clips = _clips(args.manifest)
    parts = []
    natives = set()
    for cid, ivs in clips.items():
        x, native = load_wav(ivs[0].wav_path)
        natives.add(native)
        f = ac.extract(x)
        seg, seg_label, seg_start, label_c = assign_segments(f["t"] - ac.WIN_MS / 1000, f["t"], ivs)
        parts.append(pd.DataFrame({"clip_id": cid, "speaker_id": ivs[0].speaker_id, **f, "seg": seg,
                                   "seg_label": seg_label, "seg_start": seg_start, "label_c": label_c}))
    CACHE.mkdir(parents=True, exist_ok=True)
    df = pd.concat(parts, ignore_index=True)
    df.to_parquet(cpath("acoustic.parquet", args))
    print(f"{len(df)} frames from {len(clips)} clips; native sample rates {sorted(natives)}")


def step_inspect(args) -> None:
    """Descriptive look before training: how far apart are S and SH on each measurement, per speaker, and does the
    generalist already separate them? Design choices use the dev speakers only."""
    from .specialist import fit_anchors, fit_gate
    ac_df = pd.read_parquet(cpath("acoustic.parquet", args))
    dev = ac_df[ac_df.speaker_id.isin(DEV_SPEAKERS)]
    gate = fit_gate(dev)
    known = gate.known(ac_df.level_db.values, ac_df.fric_frac.values)
    tgt = ac_df[known & ac_df.seg_label.isin(["s", "sh"])]
    rep = {"dev_speakers": DEV_SPEAKERS, "dev_gate": gate.__dict__, "dev_anchors": fit_anchors(tgt[tgt.speaker_id.isin(DEV_SPEAKERS)]).__dict__}
    per = {}
    for spk, d in tgt.groupby("speaker_id"):
        row = {}
        for feat in ("centroid", "spread", "hf_frac", "level_db"):
            a, b = d[d.seg_label == "s"][feat], d[d.seg_label == "sh"][feat]
            pooled = np.sqrt((a.var() + b.var()) / 2)
            # Cohen's d: difference of means in units of the pooled standard deviation (>0.8 is "large")
            row[feat] = {"s_median": round(float(a.median()), 3), "sh_median": round(float(b.median()), 3),
                         "cohens_d": round(float((a.mean() - b.mean()) / pooled), 2)}
        all_t = ac_df[(ac_df.speaker_id == spk) & ac_df.seg_label.isin(["s", "sh"])]
        row["target_frames_known"] = round(float(known[all_t.index].mean()), 3)
        per[spk] = row
    rep["per_speaker"] = per
    gpath = cpath("generalist_frames.parquet", args)
    if gpath.exists():
        g = pd.read_parquet(gpath)
        g = g[g["mode"] == "offline"]
        man = manifest.load(args.manifest)
        segs = pd.DataFrame([r.__dict__ for r in man if r.label in ("s", "sh")])
        # per labeled segment: total S and SH posterior mass in the generalist's frames over the segment
        out = []
        gb = dict(tuple(g.groupby("clip_id")))
        for r in segs.itertuples():
            f = gb.get(r.clip_id)
            if f is None:
                continue
            m = (f.t >= r.start_s - 0.02) & (f.t <= r.end_s + 0.02)
            out.append((r.speaker_id, r.label, f.s[m].sum(), f.sh[m].sum()))
        o = pd.DataFrame(out, columns=["spk", "label", "S", "SH"])
        o["pred"] = np.where(o.S + o.SH < 0.05, "none", np.where(o.SH > o.S, "sh", "s"))
        rep["generalist_offline_segment_acc"] = {
            spk: round(float((d.pred == d.label).mean()), 3) for spk, d in o.groupby("spk")}
    config.RESULTS.mkdir(parents=True, exist_ok=True)
    rpath("inspect.json", args).write_text(json.dumps(rep, indent=1))
    print(json.dumps(rep, indent=1))


ENROL_CLIPS = 20  # per speaker: the first 20 clips containing SH (about 60 s of speech) emulate a setup step


def enrol_clips(ac_df: pd.DataFrame, man: list[manifest.Interval]) -> set[str]:
    has_sh = {r.clip_id for r in man if r.label == "sh"}
    out = set()
    for spk, d in ac_df.groupby("speaker_id"):
        out |= set(sorted(c for c in d.clip_id.unique() if c in has_sh)[:ENROL_CLIPS])
    return out


def step_specialist(args) -> None:
    from .specialist import loso
    ac_df = pd.read_parquet(cpath("acoustic.parquet", args))
    man = manifest.load(args.manifest)
    ac_df["enrol"] = ac_df.clip_id.isin(enrol_clips(ac_df, man))
    speakers = sorted(ac_df.speaker_id.unique())
    table, folds = loso(ac_df, speakers)
    table.to_parquet(cpath("specialist.parquet", args))
    rep = [{"test": f.test, "tune": f.tune, "train": f.train, "gate": f.gate.__dict__,
            "population_anchors": f.anchors.__dict__, **f.chosen} for f in folds]
    config.RESULTS.mkdir(parents=True, exist_ok=True)
    rpath("folds.json", args).write_text(json.dumps(rep, indent=1))
    print(json.dumps(rep, indent=1))


def step_evaluate(args) -> None:
    from . import evaluate as E
    man = manifest.load(args.manifest)
    ac_df = pd.read_parquet(cpath("specialist.parquet", args))
    gen = pd.read_parquet(cpath("generalist_frames.parquet", args))
    phones = pd.read_parquet(cpath("generalist_phones.parquet", args))
    d = E.Data(man, ac_df, gen, phones, chunk_ms=args.chunk_ms)
    held_out = sorted(set(ac_df.speaker_id) - set(DEV_SPEAKERS))
    seg = E.segment_decisions(d)
    config.RESULTS.mkdir(parents=True, exist_ok=True)
    seg.to_csv(rpath("segments.csv", args), index=False)
    meta = json.loads((cpath("generalist_meta.json", args)).read_text())
    summary = {
        "data": {"manifest": str(args.manifest), "eval_clips": len(d.ac), "speakers": sorted(set(ac_df.speaker_id)),
                 "dev_speakers": DEV_SPEAKERS, "held_out_speakers": held_out,
                 "enrolment_clips_per_speaker_excluded": ENROL_CLIPS},
        "generalist": {k: v for k, v in meta.items() if k != "hop_infer_ms"},
        "recognition": E.recognition_summary(seg, held_out, d.systems),
        "feedback": E.feedback_summary(d),
        "routing": E.routing_summary(d),
        "routed_pipeline": E.routed_summary(d) if "live" in d.gen else "needs the live generalist replay",
        "glides_sustained": E.glide_and_sustained_summary(d),
    }
    (rpath("summary.json", args)).write_text(json.dumps(summary, indent=1, default=float))
    _write_frames_csv(d, seg, rpath("frames_sample.csv", args))
    for k in ("routed_pipeline",):
        print(k, json.dumps(summary[k], indent=1, default=float)[:4000])


def _write_frames_csv(d, seg: pd.DataFrame, out: Path, per_speaker: int = 6) -> None:
    """Timestamped per-frame CSV for every system on a fixed sample of clips (6 per speaker, the first that
    contain SH): results/frames_sample.csv. The full tables stay in data/cache/*.parquet."""
    clips = (seg[seg.label == "sh"].groupby("speaker_id").clip_id.apply(lambda s: sorted(s.unique())[:per_speaker]))
    rows = []
    man = {}
    for r in d.man:
        man.setdefault(r.clip_id, []).append(r)
    for spk, cl in clips.items():
        for clip in cl:
            for sysname in d.systems:
                f = d.frames(sysname, clip)
                lab = [manifest.label_at(man[clip], t) for t in f.t.values]
                rows.append(pd.DataFrame({
                    "clip_id": clip, "speaker_id": spk, "system": sysname, "t_s": f.t.values.round(4),
                    "shown_at_s": f.t_avail.values.round(4), "label": lab, "sh_position": f.trace.values.round(4),
                    "decision": f.answer.values}))
    pd.concat(rows).to_csv(out, index=False)


def step_selftest(args) -> None:
    """Self-recordings: population models from all ARCTIC speakers, calibration + personal model from the first
    take, evaluation on the other takes. Run `generalist` and `acoustic` with the same --manifest/--tag first."""
    from collections import Counter

    from .specialist import fit_for_new_speaker
    if not args.tag:
        raise SystemExit("selftest needs --tag (e.g. --tag self) so ARCTIC caches are not overwritten")
    arctic = pd.read_parquet(CACHE / "acoustic.parquet")
    arctic["enrol"] = arctic.clip_id.isin(enrol_clips(arctic, manifest.load(DEFAULT_MANIFEST)))
    new = pd.read_parquet(cpath("acoustic.parquet", args))
    man = manifest.load(args.manifest)
    takes = sorted({r.take for r in man}, key=lambda t: int(t) if t.isdigit() else t)
    if len(takes) < 2:
        raise SystemExit("need at least 2 takes: take 1 calibrates, the others are tested")
    first = {r.clip_id for r in man if r.take == takes[0]}
    new["enrol"] = new.clip_id.isin(first)
    folds = json.loads((config.RESULTS / "folds.json").read_text())
    C = {k: Counter(f[k]["C"] for f in folds).most_common(1)[0][0] for k in ("lr", "lr_bands", "lr_cal")}
    table, info = fit_for_new_speaker(arctic, new, C)
    table.to_parquet(cpath("specialist.parquet", args))
    info.update(calibration_take=takes[0], test_takes=takes[1:], C=C)
    rpath("selftest_fit.json", args).write_text(json.dumps(info, indent=1))
    print(json.dumps(info, indent=1))


def _arctic_only(args, step: str) -> None:
    if args.tag:
        raise SystemExit(f"'{step}' runs on the ARCTIC benchmark only; run it without --tag")


def step_timing(args) -> None:
    _arctic_only(args, "timing")
    from .timing import run_timing
    rep = run_timing(args.manifest, CACHE)
    config.RESULTS.mkdir(parents=True, exist_ok=True)
    (config.RESULTS / "timing.json").write_text(json.dumps(rep, indent=1))
    print(json.dumps(rep, indent=1))


def step_plot(args) -> None:
    _arctic_only(args, "plot")
    from .plots import diagnostic
    diagnostic(args.manifest, CACHE, config.RESULTS)


def main() -> None:
    ap = argparse.ArgumentParser()
    ap.add_argument("step")
    ap.add_argument("--manifest", type=Path, default=DEFAULT_MANIFEST)
    ap.add_argument("--chunk-ms", type=float, default=50.0)
    ap.add_argument("--offline-only", action="store_true")
    ap.add_argument("--tag", default="", help="cache/results suffix for a non-ARCTIC manifest, e.g. self")
    args = ap.parse_args()
    STEPS[args.step](args)


STEPS = {"manifest": step_manifest, "generalist": step_generalist, "acoustic": step_acoustic, "inspect": step_inspect,
         "specialist": step_specialist, "evaluate": step_evaluate, "selftest": step_selftest, "timing": step_timing, "plot": step_plot}

if __name__ == "__main__":
    main()
