"""Phase 1 step 5 / Phase 3 inputs: what in each speaker's recordings is channel (microphone, preamp, filtering,
room), and what might be anatomy? Computed from audio, CPU only, on a fixed random sample of clips per speaker.

Per speaker:
  * Long-term average spectrum (LTAS) per sound class: silence, vowel, s, sh, f, th, hh, z, plus two LABEL-FREE
    classes that a live system could compute without knowing what was said:
        free_nonhiss: loud frames (level >= -40 dBFS) the gate would reject (hiss share < 0.375): vowels, nasals...
        free_hiss:    frames the gate would accept (level >= -40 dBFS and hiss share >= 0.375): s, sh, z, f, ch...
  * Recording quality: noise floor (median level of silence frames), speech level (median vowel level), their
    difference (a rough SNR), share of clipped samples, DC offset, low-frequency (<100 Hz) share in silence.
  * Vowel formants F1-F3 from linear prediction (LPC) at the middle of each labeled vowel >= 60 ms, and an
    'apparent vocal-tract length' from the average formant spacing (uniform-tube approximation).

Outputs: results/ltas_by_speaker.npz, results/recording_quality.csv, results/formants_by_speaker.csv
"""
from __future__ import annotations

import numpy as np
import pandas as pd

from common import RES, SPEAKERS, load_manifest, lpc_formants
from fricatives.audio import load_wav

SR, WIN, HOP, NFFT = 16000, 400, 160, 512
FREQ = np.fft.rfftfreq(NFFT, 1 / SR)
GATE_LEVEL, GATE_FF = -40.0, 0.375          # the most common fold gate (results/folds.json)
CLIPS_PER_SPK = 80
C_SOUND = 35000.0                            # speed of sound in warm moist air, cm/s
rng = np.random.default_rng(0)

man = load_manifest()
CLASSES = ["silence", "vowel", "s", "sh", "f", "th", "hh", "z", "free_nonhiss", "free_hiss"]


def frames_power(x):
    ends = np.arange(WIN, len(x) + 1, HOP)
    idx = ends[:, None] - WIN + np.arange(WIN)[None, :]
    fr = x[idx].astype(np.float64)
    spec = np.abs(np.fft.rfft(fr * np.hanning(WIN), n=NFFT, axis=1)) ** 2
    level = 10 * np.log10(np.mean(fr ** 2, axis=1) + 1e-12)
    return ends / SR, spec, level


ltas = {s: {c: np.zeros(len(FREQ)) for c in CLASSES} for s in SPEAKERS}
nfr = {s: {c: 0 for c in CLASSES} for s in SPEAKERS}
qual, forms = [], []
for spk in SPEAKERS:
    m = man[man.speaker_id == spk]
    clips = sorted(m.clip_id.unique())
    pick = sorted(rng.choice(clips, CLIPS_PER_SPK, replace=False))
    sil_lv, vow_lv, clip_share, dc, lf_share = [], [], [], [], []
    for cid in pick:
        ivs = m[m.clip_id == cid].sort_values("start_s")
        x, _ = load_wav(ivs.wav_path.iloc[0])
        clip_share.append(float(np.mean(np.abs(x) >= 0.99)))
        dc.append(float(np.mean(x)))
        t_end, spec, level = frames_power(x)
        t_lo = t_end - WIN / SR
        st, en = ivs.start_s.values, ivs.end_s.values
        k = np.searchsorted(st, t_lo, side="right") - 1
        inside = (k >= 0) & (t_end <= en[np.clip(k, 0, None)] + 1e-9)
        lab = np.where(inside, ivs.label.values[np.clip(k, 0, None)], "")
        ph = np.where(inside, ivs.prompt.values[np.clip(k, 0, None)], "")
        band = (FREQ >= 1000) & (FREQ <= 8000)
        ff = spec[:, band].sum(1) / (spec[:, FREQ >= 50].sum(1) + 1e-12)
        sel = {"silence": lab == "silence", "vowel": lab == "vowel", "s": ph == "s", "sh": ph == "sh",
               "f": ph == "f", "th": ph == "th", "hh": ph == "hh", "z": ph == "z",
               "free_nonhiss": (level >= GATE_LEVEL) & (ff < GATE_FF),
               "free_hiss": (level >= GATE_LEVEL) & (ff >= GATE_FF)}
        for c, mk in sel.items():
            if mk.any():
                ltas[spk][c] += spec[mk].sum(0)
                nfr[spk][c] += int(mk.sum())
        sil_lv += list(level[sel["silence"]])
        vow_lv += list(level[sel["vowel"]])
        if sel["silence"].any():
            lf_share.append(float(spec[sel["silence"]][:, FREQ < 100].sum() / spec[sel["silence"]].sum()))
        # formants: middle 25 ms of each vowel >= 60 ms
        for r in ivs[(ivs.label == "vowel") & (ivs.end_s - ivs.start_s >= 0.06)].itertuples():
            c0 = int(((r.start_s + r.end_s) / 2) * SR)
            seg = x[c0 - 200: c0 + 200].astype(np.float64)
            if len(seg) < 400:
                continue
            fr = lpc_formants(seg)
            if len(fr) >= 3:
                forms.append({"speaker": spk, "clip_id": cid, "vowel": r.prompt, "F1": fr[0], "F2": fr[1], "F3": fr[2],
                              "F4": fr[3] if len(fr) >= 4 else np.nan})
    qual.append({"speaker": spk, "clips_sampled": len(pick),
                 "noise_floor_dbfs_median_silence": float(np.median(sil_lv)),
                 "speech_level_dbfs_median_vowel": float(np.median(vow_lv)),
                 "approx_snr_db": float(np.median(vow_lv) - np.median(sil_lv)),
                 "clipped_sample_share": float(np.mean(clip_share)), "dc_offset_mean": float(np.mean(dc)),
                 "silence_energy_share_below_100hz": float(np.median(lf_share)) if lf_share else np.nan})

L = {f"{s}|{c}": ltas[s][c] / max(nfr[s][c], 1) for s in SPEAKERS for c in CLASSES}
np.savez_compressed(RES / "ltas_by_speaker.npz", freq=FREQ, **L,
                    counts=np.array([[nfr[s][c] for c in CLASSES] for s in SPEAKERS]),
                    speakers=np.array(SPEAKERS), classes=np.array(CLASSES))

q = pd.DataFrame(qual)
# spectral shape descriptors from the LTAS (dB relative to each curve's own 1-2 kHz mean level)
def rel_db(p, lo, hi):
    ref = p[(FREQ >= 1000) & (FREQ < 2000)].mean()
    return 10 * np.log10(p[(FREQ >= lo) & (FREQ < hi)].mean() / ref)


for c in ("silence", "vowel", "f", "th", "s", "sh", "free_nonhiss", "free_hiss"):
    q[f"{c}_6to7.5k_minus_1to2k_db"] = [rel_db(ltas[s][c] / max(nfr[s][c], 1), 6000, 7500) for s in SPEAKERS]
# where does the top of the band fall off? the frequency above 6 kHz at which the silence LTAS falls 10 dB below its
# 6-7 kHz mean (an anti-alias filter shows as a sharp cliff)
cut = []
for s in SPEAKERS:
    p = 10 * np.log10(ltas[s]["silence"] / max(nfr[s]["silence"], 1) + 1e-20)
    ref = p[(FREQ >= 6000) & (FREQ < 7000)].mean()
    above = np.where((FREQ > 7000) & (p < ref - 10))[0]
    cut.append(float(FREQ[above[0]]) if len(above) else np.nan)
q["silence_cliff_hz"] = cut
q.to_csv(RES / "recording_quality.csv", index=False)

F = pd.DataFrame(forms)
F.to_csv(RES / "formants_raw.csv", index=False)
agg = F.groupby("speaker")[["F1", "F2", "F3", "F4"]].median()
# apparent vocal-tract length: uniform tube closed at the glottis, F_n = (2n - 1) c / (4 L).
# Least-squares formant spacing dF over F1..F3 per token (Reby & McComb-style regression through the origin),
# median over tokens; L = c / (2 dF).
n = np.array([1, 3, 5]) / 2.0
dF = (F[["F1", "F2", "F3"]].values * n).sum(1) / (n ** 2).sum()
F["dF"] = dF
agg["formant_spacing_hz"] = F.groupby("speaker").dF.median()
agg["apparent_vtl_cm"] = C_SOUND / (2 * agg.formant_spacing_hz)
agg["n_tokens"] = F.groupby("speaker").size()
agg.to_csv(RES / "formants_by_speaker.csv")
with pd.option_context("display.width", 220, "display.max_columns", 30):
    print(q.round(3).T)
    print(agg.round(1))
    print(pd.DataFrame(nfr).T)
