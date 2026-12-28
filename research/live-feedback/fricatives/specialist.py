"""Everything that is *fit* from labeled data: the unknown-gate thresholds, the S/SH centroid anchors, and the trained
specialist (logistic regression). All of it is fit on training speakers only.

Logistic regression in one paragraph: it computes a weighted sum of the (standardised) measurements, z = w·x + b,
and squashes it into a probability with the logistic curve p(SH) = 1 / (1 + e^-z). Training picks w and b that make
the observed labels most probable (maximum likelihood), with an L2 penalty (strength alpha = 1/C) that keeps weights small so
the model does not memorise the training speakers. With one input (the centroid) it is just a soft threshold; with
several inputs it can also use spread, high-frequency share and level, but it can only draw a straight boundary in
that space, which is why it is cheap, fast and hard to overfit.

Splits: leave-one-speaker-out (LOSO). For each of the 7 speakers in turn: that speaker is the test set, the next
speaker in the list is the tuning set (used to pick C and to choose between feature sets), the other 5 train. All
frames from one recording stay with that recording's speaker, so no clip is ever split across train and test.
"""
from __future__ import annotations

from dataclasses import dataclass

import numpy as np
import pandas as pd
from sklearn.linear_model import LogisticRegression
from sklearn.pipeline import make_pipeline
from sklearn.preprocessing import StandardScaler

from .acoustic import BAND_FEATURES, Anchors, Gate

BASE = ("centroid", "spread", "hf_frac", "fric_frac", "level_db")
FEATURE_SETS = {"lr": BASE, "lr_bands": BASE + BAND_FEATURES}
# Frames from these labels are what the gate should reject. Voiced sibilants and affricates are left out on purpose:
# they are genuinely sibilant hiss, and whether to show them is a routing question, measured separately.
NON_SIBILANT = ("vowel", "nasal", "approximant", "stop", "nonsib_fric", "silence")


def fit_gate(train: pd.DataFrame) -> Gate:
    """Grid search for the (level, hiss-share) thresholds that best separate S/SH frames from non-sibilant frames.
    Criterion: balanced accuracy = mean of (S/SH frames kept, non-sibilant frames rejected)."""
    tgt = train[train.seg_label.isin(["s", "sh"])]
    non = train[train.label_c.isin(NON_SIBILANT)]
    best, best_g = -1.0, Gate()
    for lvl in np.arange(-75, -29, 2.5):
        for ff in np.arange(0.30, 0.97, 0.025):
            g = Gate(float(lvl), float(ff))
            score = 0.5 * (g.known(tgt.level_db.values, tgt.fric_frac.values).mean()
                           + (~g.known(non.level_db.values, non.fric_frac.values)).mean())
            if score > best:
                best, best_g = score, g
    return best_g


def fit_anchors(train_known: pd.DataFrame) -> Anchors:
    s = train_known[train_known.seg_label == "s"].centroid.median()
    sh = train_known[train_known.seg_label == "sh"].centroid.median()
    return Anchors(float(s), float(sh))


def _fit_lr(df: pd.DataFrame, cols, C: float):
    y = (df.seg_label == "sh").astype(int).values
    m = make_pipeline(StandardScaler(), LogisticRegression(alpha=1.0 / C, class_weight="balanced", max_iter=2000))
    return m.fit(df[list(cols)].values, y)


def _bal_acc(model, df: pd.DataFrame, cols) -> float:
    y = (df.seg_label == "sh").values
    p = model.predict_proba(df[list(cols)].values)[:, 1] > 0.5
    return 0.5 * ((p[y]).mean() + (~p[~y]).mean())


CAL_SCALED = ("centroid", "hf_frac")      # strongly separated: scale by the speaker's own S-SH distance
CAL_ZSCORED = ("spread", "fric_frac", "level_db")  # z-score against the speaker's enrolment hiss frames
CAL_COLS = tuple(f"{c}_cal" for c in CAL_SCALED + CAL_ZSCORED)


def enrolment_stats(known_targets: pd.DataFrame) -> dict:
    """Per-speaker calibration from that speaker's enrolment clips only (known S/SH frames there).
    On ARCTIC the enrolment is 20 read sentences (~60-90 s, labeled by forced alignment), a longer and different setup
    than a short 'say sss... now shhh' step; on self-recordings it is take 1."""
    st = {}
    for spk, d in known_targets.groupby("speaker_id"):
        s, sh = d[d.seg_label == "s"], d[d.seg_label == "sh"]
        st[spk] = {
            "anchors": Anchors(float(s.centroid.median()), float(sh.centroid.median())),
            **{c: (float((s[c].median() + sh[c].median()) / 2), float(s[c].median() - sh[c].median())) for c in CAL_SCALED},
            **{c: (float(d[c].mean()), float(d[c].std() + 1e-9)) for c in CAL_ZSCORED},
            "n_frames": {"s": len(s), "sh": len(sh)},
        }
    return st


def add_calibrated(df: pd.DataFrame, stats: dict) -> pd.DataFrame:
    """Columns *_cal: each frame's measurements re-expressed relative to its own speaker's enrolment."""
    df = df.copy()
    for c in CAL_COLS:
        df[c] = np.nan
    for spk, idx in df.groupby("speaker_id").groups.items():
        if spk not in stats:
            continue
        st = stats[spk]
        for c in CAL_SCALED:
            mid, dist = st[c]
            df.loc[idx, f"{c}_cal"] = (df.loc[idx, c] - mid) / dist
        for c in CAL_ZSCORED:
            mu, sd = st[c]
            df.loc[idx, f"{c}_cal"] = (df.loc[idx, c] - mu) / sd
    return df


FEATURE_SETS["lr_cal"] = CAL_COLS


@dataclass
class Fold:
    test: str
    tune: str
    train: list[str]
    gate: Gate
    anchors: Anchors
    chosen: dict  # feature-set name -> chosen C and tuning balanced accuracy


def loso(ac: pd.DataFrame, speakers: list[str]) -> tuple[pd.DataFrame, list[Fold]]:
    """ac needs a boolean 'enrol' column marking each speaker's enrolment clips.
    Returns the test speakers' non-enrolment rows with fold-specific columns: known, position (population rule),
    position_cal (enrolled rule), p_lr, p_lr_bands, p_lr_cal; plus the fold records."""
    out, folds = [], []
    for k, test in enumerate(speakers):
        tune = speakers[(k + 1) % len(speakers)]
        train = [s for s in speakers if s not in (test, tune)]
        gate = fit_gate(ac[ac.speaker_id.isin(train)])
        known_all = gate.known(ac.level_db.values, ac.fric_frac.values)
        enrol_targets = ac[ac.enrol & known_all & ac.seg_label.isin(["s", "sh"])]
        stats = enrolment_stats(enrol_targets)
        sub = add_calibrated(ac[ac.speaker_id.isin(speakers)], stats)
        sub["known"] = gate.known(sub.level_db.values, sub.fric_frac.values)
        tgt = sub.known & sub.seg_label.isin(["s", "sh"])
        tr_known = sub[tgt & sub.speaker_id.isin(train)]
        tu_known = sub[tgt & (sub.speaker_id == tune) & ~sub.enrol]
        anchors = fit_anchors(tr_known)
        te = sub[(sub.speaker_id == test) & ~sub.enrol].copy()
        te["position"] = np.where(te.known, anchors.position(te.centroid.values), np.nan)
        te["position_cal"] = np.where(te.known, stats[test]["anchors"].position(te.centroid.values), np.nan)
        chosen = {"enrolment_anchors": stats[test]["anchors"].__dict__, "enrolment_frames": stats[test]["n_frames"]}
        for name, cols in FEATURE_SETS.items():
            scores = {C: _bal_acc(_fit_lr(tr_known, cols, C), tu_known, cols) for C in (0.01, 0.1, 1.0, 10.0)}
            C = max(scores, key=scores.get)
            model = _fit_lr(pd.concat([tr_known, tu_known]), cols, C)  # refit on train + tune with the chosen C
            te[f"p_{name}"] = np.where(te.known, model.predict_proba(te[list(cols)].values)[:, 1], np.nan)
            chosen[name] = {"C": C, "tune_bal_acc": round(scores[C], 4)}
            if name in ("lr", "lr_cal"):
                clf = model[-1]
                chosen[name]["weights"] = dict(zip(cols, np.round(clf.coef_[0], 3).tolist()))
        out.append(te)
        folds.append(Fold(test, tune, train, gate, anchors, chosen))
    return pd.concat(out), folds


def fit_for_new_speaker(arctic: pd.DataFrame, new: pd.DataFrame, C: dict[str, float]) -> tuple[pd.DataFrame, dict]:
    """Self-recording evaluation. Population parts (gate, anchors, lr, lr_bands, lr_cal) are fit on ALL ARCTIC
    speakers, so the new speaker is fully unseen. The new speaker's 'enrol' rows (their first take) supply the
    calibration and the personal smoke-test model; results are returned for the other takes only.

    The gate's loudness threshold is shifted by (your enrolment hiss level - ARCTIC's), because absolute dBFS depends
    on microphone gain, which ARCTIC cannot tell us about."""
    if new.speaker_id.nunique() != 1:
        raise ValueError("self-test expects one speaker per manifest; split the manifest by speaker")
    gate = fit_gate(arctic)
    a_known = gate.known(arctic.level_db.values, arctic.fric_frac.values)
    a_tgt = arctic[a_known & arctic.seg_label.isin(["s", "sh"])]
    # compare like with like: S/SH frames that pass the hiss-share test only, in both corpora (the level test is the
    # thing being re-estimated, so it must not filter either side)
    n_ref = new[new.enrol & new.seg_label.isin(["s", "sh"]) & (new.fric_frac >= gate.fric_frac_min)]
    a_ref = arctic[arctic.seg_label.isin(["s", "sh"]) & (arctic.fric_frac >= gate.fric_frac_min)]
    shift = float(n_ref.level_db.median() - a_ref.level_db.median()) if len(n_ref) else 0.0
    new_gate = Gate(gate.level_min_db + shift, gate.fric_frac_min)
    new = new.copy()
    new["known"] = new_gate.known(new.level_db.values, new.fric_frac.values)
    stats = enrolment_stats(pd.concat([arctic[arctic.enrol & a_known & arctic.seg_label.isin(["s", "sh"])],
                                       new[new.enrol & new.known & new.seg_label.isin(["s", "sh"])]]))
    a_cal = add_calibrated(a_tgt, stats)
    new = add_calibrated(new, stats)
    anchors = fit_anchors(a_tgt)
    spk = new.speaker_id.iloc[0]
    te = new[~new.enrol].copy()
    te["position"] = np.where(te.known, anchors.position(te.centroid.values), np.nan)
    te["position_cal"] = np.where(te.known, stats[spk]["anchors"].position(te.centroid.values), np.nan) \
        if spk in stats else np.nan
    for name, cols in FEATURE_SETS.items():
        model = _fit_lr(a_cal if name == "lr_cal" else a_tgt, cols, C.get(name, 0.01))
        te[f"p_{name}"] = np.where(te.known, model.predict_proba(te[list(cols)].values)[:, 1], np.nan)
    own = new[new.enrol & new.known & new.seg_label.isin(["s", "sh"])]
    if own.seg_label.nunique() == 2:
        m = _fit_lr(own, BASE, 1.0)
        te["p_lr_personal"] = np.where(te.known, m.predict_proba(te[list(BASE)].values)[:, 1], np.nan)
    info = {"gate": new_gate.__dict__, "gain_shift_db": round(shift, 2), "population_anchors": anchors.__dict__,
            "enrolment_anchors": stats[spk]["anchors"].__dict__ if spk in stats else None,
            "enrol_frames": stats.get(spk, {}).get("n_frames")}
    return te, info
