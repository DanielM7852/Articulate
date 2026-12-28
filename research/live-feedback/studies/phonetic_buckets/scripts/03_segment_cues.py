"""Measure cheap, closed-form acoustic cues for every labeled phone in the 2,997 clips.

No model is trained or run. Every number is a statistic of 25 ms frames (trailing window, 10 ms hop, as in
fricatives/acoustic.py) or an LPC formant estimate. Frames belong to a segment when their window centre lies inside it.

Per segment (results/segment_cues.parquet):
  level_db, centroid, hiss_frac, lf_frac, periodicity   medians over the segment's frames (see common.frame_features)
  rel_level_db      segment median level minus the clip's median vowel level (relative amplitude: cancels mic gain
                    and distance, which shift every frame of the clip by the same number of dB)
  voiced_share      share of frames with periodicity >= 0.5 (an a-priori cut, not tuned)
  first_half_periodicity  median periodicity over the first half of the segment (stop closures: voicing during closure)
  max_rise_db       largest 20 ms rise in hiss-band (1-8 kHz) level anywhere from the segment start to 30 ms after its
                    end (stops: the release burst; affricates: abrupt onset)
  rise_t_rel        where that rise happens, as a fraction of the segment (0 = start, 1 = end)
  burst_centroid    1-8 kHz centroid at the frame right after the largest rise (stop place cue)
  post_rise_ms      segment end minus the time of the largest rise (stops before vowels: a crude voice-onset-time proxy)
  onset_rise_db     largest 20 ms hiss-band rise within the first 50 ms of the segment (affricate vs fricative)
  hiss_rise_ms      time from segment start to the hiss-band level maximum (confounded by where the label starts)
  frication_rise_ms time from the first hiss-dominated frame (1-8 kHz share >= 0.4) to the hiss-band level maximum:
                    the affricate-vs-fricative "rise time" cue, measured from frication onset rather than the label
  min_rel_level_db  quietest frame in the segment relative to the clip's median vowel level (stop/affricate closure)
  burst_hiss_frac   1-8 kHz energy share at the frame after the largest rise (a burst is noise; a vowel onset is not)
  burst_rise_db     largest 20 ms hiss-band rise among *noise-dominated* frames only (1-8 kHz share >= 0.3), same
                    window as max_rise_db; -inf if no such frame. The release-burst detector: a vowel onset is a rise
                    too, but its energy is mostly below 1 kHz, so it is excluded.
  burst_centroid_nf 1-8 kHz centroid at that noise-dominated rise frame
  F1_20..F3_80      LPC formants at 20 %, 50 % and 80 % of the segment (vowels, approximants; nasals at 50 % only)
"""
from __future__ import annotations

from multiprocessing import Pool

import numpy as np
import pandas as pd

from common import FEMALE, FREQ, NFFT, RES, SR, WIN, frame_features, frames, lpc_formants, read_wav

seg = pd.read_parquet(RES / "segments.parquet")
BAND = (FREQ >= 1000) & (FREQ <= 8000)


def hiss_db(fr: np.ndarray) -> np.ndarray:
    spec = np.abs(np.fft.rfft(fr * np.hanning(WIN), n=NFFT, axis=1)) ** 2
    return 10 * np.log10(spec[:, BAND].sum(1) + 1e-12)


def formants_at(x: np.ndarray, t: float, female: bool) -> list[float]:
    c = int(t * SR)
    s = x[max(0, c - WIN // 2): c + WIN // 2]
    if len(s) < WIN:
        return []
    return lpc_formants(s, female)


def one_clip(args):
    cid, S = args
    x = read_wav(cid)
    fr, t = frames(x)
    if len(t) == 0:
        return []
    F = frame_features(fr)
    hd = hiss_db(fr)
    rise2 = np.full(len(t), np.nan)
    rise2[2:] = hd[2:] - hd[:-2]                      # 20 ms rise in hiss-band level, causal
    female = S.speaker.iloc[0] in FEMALE
    vmask = np.zeros(len(t), bool)
    for r in S[S.bucket == "vowel"].itertuples():
        vmask |= (t >= r.start_s) & (t < r.end_s)
    vowel_level = np.median(F["level_db"][vmask]) if vmask.any() else np.nan
    out = []
    for r in S.itertuples():
        if r.bucket == "silence":
            continue
        m = (t >= r.start_s) & (t < r.end_s)
        row = {"clip_id": cid, "i": r.i}
        if m.sum() >= 1:
            for k in ("level_db", "centroid", "hiss_frac", "lf_frac", "periodicity"):
                row[k] = float(np.median(F[k][m]))
            row["rel_level_db"] = row["level_db"] - vowel_level
            row["voiced_share"] = float(np.mean(F["periodicity"][m] >= 0.5))
            half = m & (t < (r.start_s + r.end_s) / 2)
            row["first_half_periodicity"] = float(np.median(F["periodicity"][half])) if half.any() else np.nan
            wr = (t >= r.start_s) & (t < r.end_s + 0.03) & np.isfinite(rise2)
            if wr.any():
                j = np.where(wr)[0][np.nanargmax(rise2[wr])]
                row["max_rise_db"] = float(rise2[j])
                row["rise_t_rel"] = float((t[j] - r.start_s) / max(r.dur_s, 1e-3))
                row["burst_centroid"] = float(F["centroid"][min(j + 1, len(t) - 1)])
                row["post_rise_ms"] = float(1000 * (r.end_s - t[j]))
                row["burst_hiss_frac"] = float(F["hiss_frac"][min(j + 1, len(t) - 1)])
            wb = wr & (F["hiss_frac"] >= 0.3)
            if wb.any():
                j = np.where(wb)[0][np.nanargmax(rise2[wb])]
                row["burst_rise_db"] = float(rise2[j])
                row["burst_centroid_nf"] = float(F["centroid"][j])
            else:
                row["burst_rise_db"] = -np.inf
            wo = (t >= r.start_s) & (t < r.start_s + 0.05) & np.isfinite(rise2)
            if wo.any():
                row["onset_rise_db"] = float(np.nanmax(rise2[wo]))
            row["hiss_rise_ms"] = float(1000 * (t[m][np.argmax(hd[m])] - r.start_s))
            row["min_rel_level_db"] = float(F["level_db"][m].min() - vowel_level)
            fm = m & (F["hiss_frac"] >= 0.4)
            if fm.any():
                tf = t[fm]
                row["frication_rise_ms"] = float(1000 * (tf[np.argmax(hd[fm])] - tf[0]))
        if r.bucket in ("vowel", "approximant") and r.dur_s >= 0.03:
            for p in (20, 50, 80):
                f = formants_at(x, r.start_s + r.dur_s * p / 100, female)
                for n in (1, 2, 3):
                    row[f"F{n}_{p}"] = f[n - 1] if len(f) >= n else np.nan
        elif r.bucket == "nasal" and r.dur_s >= 0.03:
            f = formants_at(x, (r.start_s + r.end_s) / 2, female)
            for n in (1, 2, 3):
                row[f"F{n}_50"] = f[n - 1] if len(f) >= n else np.nan
        out.append(row)
    return out


if __name__ == "__main__":
    jobs = list(seg.groupby("clip_id"))
    with Pool(8) as pool:
        res = pool.map(one_clip, jobs, chunksize=20)
    C = pd.DataFrame([r for rr in res for r in rr])
    D = seg.merge(C, on=["clip_id", "i"], how="inner")
    D.to_parquet(RES / "segment_cues.parquet")
    print(D.shape)
    print(D.groupby("bucket")[["rel_level_db", "centroid", "periodicity", "lf_frac", "hiss_frac", "F1_50", "F2_50",
                               "F3_50"]].median().round(2).to_string())
