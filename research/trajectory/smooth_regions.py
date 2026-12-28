"""Acoustic proxy regions and trajectory measurements for the smoothness study.

Frames use WavLM's 400-sample receptive field and 320-sample stride. Spectra
are Hann-windowed, magnitude-normalized to unit L2 norm, and differenced by
Euclidean distance. A conservative autocorrelation test is a coarse voicing
proxy, not a phonetic label. Thresholds are always fitted by the caller on
training recordings only.
"""

import numpy as np


RATE = 16000
WINDOW = 400
HOP = 320


def acoustic(audio):
    """Describe each unpadded WavLM frame of a mono, 16 kHz recording."""
    x = np.asarray(audio, dtype=np.float64)
    if x.ndim != 1 or len(x) < WINDOW or not np.isfinite(x).all():
        raise ValueError("Expected finite mono audio at least 400 samples long")
    frames = np.lib.stride_tricks.sliding_window_view(x, WINDOW)[::HOP]
    rms = np.sqrt(np.mean(frames * frames, axis=1))
    peak = rms.max()
    active = (rms >= peak * 10 ** (-35 / 20)) & (rms > 0)
    spectra = np.abs(np.fft.rfft(frames * np.hanning(WINDOW), axis=1))
    norm = np.linalg.norm(spectra, axis=1, keepdims=True)
    spectra = np.divide(spectra, norm, out=np.zeros_like(spectra), where=norm > 0)
    change = np.full(len(frames), np.nan)
    change[1:] = np.linalg.norm(np.diff(spectra, axis=0), axis=1)
    # Only adjacent active windows carry a meaningful spectral change.
    change[1:][~(active[1:] & active[:-1])] = np.nan
    voiced = np.zeros(len(frames), dtype=bool)
    for i in np.flatnonzero(active):
        frame = frames[i] - frames[i].mean()
        # 80–500 Hz. Normalize each lag by the actual overlapping energy.
        scores = []
        for lag in range(32, 201):
            a, b = frame[:-lag], frame[lag:]
            den = np.linalg.norm(a) * np.linalg.norm(b)
            scores.append(np.dot(a, b) / den if den > 0 else 0.0)
        voiced[i] = max(scores) >= 0.6
    return dict(change=change, active=active, voiced=voiced)


def thresholds(observations):
    """Fit the 40th and 90th percentiles of eligible training-frame changes."""
    chunks = []
    for obs in observations:
        change = np.asarray(obs['change'], dtype=float)
        active = np.asarray(obs['active'], dtype=bool)
        if change.ndim != 1 or change.shape != active.shape:
            raise ValueError("Invalid acoustic observations")
        eligible = active & np.isfinite(change)
        chunks.append(change[eligible])
    values = np.concatenate(chunks) if chunks else np.empty(0)
    if not values.size:
        raise ValueError("No active training-frame changes")
    return tuple(float(x) for x in np.quantile(values, [0.4, 0.9]))


def regions(obs, limits):
    """Find stable runs and nonoverlapping strongest transition events.

    Transition neighborhoods are removed before enforcing five-frame stable
    runs. Local maxima are greedy by change strength, then earlier index, with a
    minimum separation of nine frames so their ±4-frame windows do not overlap.
    """
    change = np.asarray(obs['change'], dtype=float)
    active = np.asarray(obs['active'], dtype=bool)
    voiced = np.asarray(obs['voiced'], dtype=bool)
    if change.ndim != 1 or change.shape != active.shape or change.shape != voiced.shape:
        raise ValueError("Invalid acoustic observations")
    low, high = limits
    if not np.isfinite([low, high]).all() or low > high:
        raise ValueError("Invalid thresholds")
    transitions = active & np.isfinite(change) & (change > high)
    candidates = np.flatnonzero(transitions)
    events = np.zeros(len(change), dtype=bool)
    accepted = []
    # Suppressed peaks still prevent weaker neighbors from being local maxima.
    strengths = np.where(transitions, change, -np.inf)
    peaks = []
    for idx in candidates:
        left = max(0, idx - 4)
        if left + np.argmax(strengths[left:idx + 5]) == idx:
            peaks.append(idx)
    for idx in sorted(peaks, key=lambda i: (-change[i], i)):
        if all(abs(idx - other) > 8 for other in accepted):
            events[idx] = True
            accepted.append(idx)
    stable = active & np.isfinite(change) & (change <= low)
    for idx in candidates:
        stable[max(0, idx - 2):min(len(stable), idx + 3)] = False
    starts = np.flatnonzero(np.diff(np.r_[False, stable, False].astype(int)) == 1)
    ends = np.flatnonzero(np.diff(np.r_[False, stable, False].astype(int)) == -1)
    for start, end in zip(starts, ends, strict=True):
        if end - start < 5:
            stable[start:end] = False
    return dict(stable=stable, voiced=voiced & active, event=events)


def ema(path):
    """Apply the planned 0.5 causal display filter with first-frame init."""
    x = np.asarray(path, dtype=float)
    if x.ndim != 2 or not len(x) or not np.isfinite(x).all():
        raise ValueError("Expected a finite nonempty path matrix")
    result = np.empty_like(x)
    result[0] = x[0]
    for i in range(1, len(x)):
        result[i] = 0.5 * x[i] + 0.5 * result[i - 1]
    return result


def measure(paths, displays, masks):
    """Pool eligible frames and events across clips without per-clip scaling.

    Display columns must already be standardized by the training projection.
    Event displacement uses the difference ending at each candidate frame;
    ties use the earliest frame. Times are absolute 20 ms frame offsets.
    """
    if not (len(paths) == len(displays) == len(masks)):
        raise ValueError("Expected matching clip lists")
    hold_clips = 0
    seconds, latents, firsts, all_seconds = [], [], [], []
    voiced_seconds, unvoiced_seconds, movements, delays, heights = [], [], [], [], []
    for path, display, mask in zip(paths, displays, masks, strict=True):
        z = np.asarray(path, dtype=float)
        d = np.asarray(display, dtype=float)
        if z.ndim != 2 or z.shape[1] != 8 or d.shape != (len(z), 3) or not len(z):
            raise ValueError("Expected matching T by 8 and T by 3 paths")
        if not np.isfinite(z).all() or not np.isfinite(d).all():
            raise ValueError("Expected finite paths")
        stable, voiced, event = (np.asarray(mask[k], dtype=bool) for k in ('stable', 'voiced', 'event'))
        if any(m.shape != (len(z),) for m in (stable, voiced, event)):
            raise ValueError("Mask lengths must match the paths")
        heights.append(d[:, 0])
        firsts.append(np.diff(z, axis=0).ravel())
        all_seconds.append(np.diff(z, n=2, axis=0).ravel())
        centers = stable[:-2] & stable[1:-1] & stable[2:]
        dd = np.diff(d, n=2, axis=0)
        dz = np.diff(z, n=2, axis=0)
        if centers.any():
            hold_clips += 1
            seconds.append(dd[centers])
            latents.append(dz[centers])
            voiced_seconds.append(dd[centers & voiced[1:-1], 0])
            unvoiced_seconds.append(dd[centers & ~voiced[1:-1], 0])
        displacement = np.linalg.norm(np.diff(d, axis=0), axis=1)
        for idx in np.flatnonzero(event):
            # Difference array index j describes the change into frame j+1.
            lo, hi = max(1, idx - 4), min(len(z) - 1, idx + 4)
            if lo <= hi:
                selection = displacement[lo - 1:hi]
                best = lo + int(np.argmax(selection))
                movements.append(float(selection[best - lo]))
                delays.append(float(abs(best - idx) * 20))

    def rms(parts, *, euclidean=False):
        nonempty = [p for p in parts if len(p)]
        if not nonempty:
            return None
        a = np.concatenate(nonempty)
        return float(np.sqrt(np.mean(np.sum(a * a, axis=1) if euclidean else a * a)))

    hold = np.concatenate(seconds) if seconds else np.empty((0, 3))
    first_rms, second_rms = rms(firsts), rms(all_seconds)
    values = np.concatenate(heights) if heights else np.empty(0)
    return dict(
        hold_clips=hold_clips, hold_frames=len(hold), events=len(movements),
        jitter=rms([hold[:, 0]]), radius_jitter=rms([hold[:, 1]]),
        colour_jitter=rms([hold[:, 2]]), latent_jitter=rms(latents, euclidean=True),
        whole_jitter=(second_rms / first_rms if first_rms else (0.0 if second_rms is not None else None)),
        voiced_jitter=rms(voiced_seconds), unvoiced_jitter=rms(unvoiced_seconds),
        movement=float(np.median(movements)) if movements else None,
        delay_ms=float(np.median(delays)) if delays else None,
        height_range=float(np.percentile(values, 95) - np.percentile(values, 5)) if values.size else None,
    )
