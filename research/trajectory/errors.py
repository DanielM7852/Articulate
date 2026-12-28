"""Speaker-grouped pilot for detecting severely mispronounced phones.

Run with OMP_NUM_THREADS=1 MKL_NUM_THREADS=1 OPENBLAS_NUM_THREADS=1.
Only aggregate statistics are written to stdout. Fixed upstream representations
have seen extra transcript-only recordings from some rated training speakers.
"""
import json
import numpy as np
from scipy.optimize import minimize
from scipy.special import expit
from sklearn.linear_model import LogisticRegression, Ridge
from sklearn.model_selection import GroupKFold
from sklearn.preprocessing import StandardScaler

from category_study import ROUTE, GROUPS
from sentence_frames import OUT as SENT
from transfer_frames import OUT
from transfer_grade import calibrate, distances

METHODS = ("ridge", "weighted_ridge", "balanced", "focal", "ordinal", "ranking", "acceptable", "two_stage", "transfer_raw")
TARGETS = (0.01, 0.05, 0.10)


def design(p, c, d):
    code = np.eye(39)[p]
    c = np.asarray(c)[:, None]
    return np.hstack((code, c, np.maximum(c - [0.05, 0.2, 0.5, 0.8, 0.95], 0), code*c,
                      d, code*d[:, :1], code*d[:, 1:2]))


def threshold(scores, y, target):
    """Largest threshold with at most target of perfect training scores flagged."""
    s = np.sort(np.asarray(scores)[np.asarray(y) == 2])
    if not len(s):
        raise ValueError("No perfect training grades")
    allowed = int(np.floor(target * len(s)))
    return float(s[min(allowed, len(s)-1)])


def features():
    with np.load(OUT / "mixed.npz") as a, np.load(SENT / "both" / "aligned.npz") as b:
        n = int(a["n"])
        p, c = a["p"][n:], a["conf"][n:]
        np.testing.assert_array_equal(p, b["p"])
        np.testing.assert_array_equal(np.array([s.removeprefix("learner-") for s in a["speaker"][n:]]), b["speaker"])
        # Upstream templates and normalisation use transcript-only audio, independent of grades.
        x = a["x"]
        mu, sd = x[:n].mean(0), np.maximum(x[:n].std(0), 1e-5)
        d = distances((x[:n]-mu)/sd, a["p"][:n], (x[n:]-mu)/sd, p)
        return design(p, c, d), b["y"].copy(), b["speaker"].copy(), b["train"].copy(), p.copy()


def logistic(x, y, weight=None):
    m = LogisticRegression(C=0.1, max_iter=500, solver="lbfgs", class_weight=weight)
    m.fit(x, y)
    return m


def fit_predict(method, x, y, z):
    if method == "transfer_raw":
        # Historical raw-template control, with rare indicators left unscaled.
        joined = np.vstack((x, z))
        return calibrate(joined[:, :39].argmax(1), joined[:, 39], np.r_[y, np.zeros(len(z))],
                         np.arange(len(joined)) < len(x), extra=joined[:, 84:86])
    scale = StandardScaler().fit(x)
    x, z = scale.transform(x), scale.transform(z)
    bad = (y == 0).astype(int)
    if method in ("ridge", "weighted_ridge"):
        weights = np.where(y == 0, 8., 1.) if method == "weighted_ridge" else None
        model = Ridge(alpha=20).fit(x, y, sample_weight=weights)
        return model.predict(z)
    if method == "balanced":
        return -logistic(x, bad, "balanced").predict_proba(z)[:, 1]
    if method == "focal":
        # Fixed gamma=2 and inverse class weights, regularized with L2 penalty.
        counts = np.bincount(bad, minlength=2)
        w = len(y) / (2 * counts[bad])
        xx = np.column_stack((np.ones(len(x)), x))
        def objective(beta):
            prob = np.clip(expit(xx @ beta), 1e-8, 1-1e-8)
            pt = np.where(bad, prob, 1-prob)
            loss = np.mean(-w * (1-pt)**2 * np.log(pt)) + 0.001 * np.dot(beta[1:], beta[1:])
            # derivative w.r.t. logits
            dpt = np.where(bad, prob*(1-prob), -prob*(1-prob))
            deriv = w * (2*(1-pt)*np.log(pt) - (1-pt)**2/pt) * dpt
            grad = xx.T @ deriv / len(y)
            grad[1:] += 0.002 * beta[1:]
            return loss, grad
        fit = minimize(objective, np.zeros(xx.shape[1]), jac=True, method="L-BFGS-B", options={"maxiter": 300})
        if not fit.success:
            raise RuntimeError(f"Focal optimization failed: {fit.message}")
        return -expit(np.column_stack((np.ones(len(z)), z)) @ fit.x)
    if method == "ordinal":
        cuts = [0, 1, 1.5]
        return sum(logistic(x, (y > cut).astype(int)).predict_proba(z)[:, 1] for cut in cuts)
    if method == "ranking":
        # Pair each zero with a perfect training phone, sampled deterministically.
        rng = np.random.default_rng(43)
        lo, hi = np.flatnonzero(y == 0), np.flatnonzero(y == 2)
        lhs = np.repeat(lo, 10)
        rhs = rng.choice(hi, len(lhs), replace=True)
        diff = x[rhs] - x[lhs]
        ranker = logistic(np.vstack((diff, -diff)), np.r_[np.ones(len(diff)), np.zeros(len(diff))])
        return z @ ranker.coef_[0]
    if method == "acceptable":
        # One-class diagonal Gaussian fitted to perfect training phones.
        good = x[y == 2]
        mu, var = good.mean(0), np.maximum(good.var(0), 0.1)
        return -np.mean((z-mu)**2/var, axis=1)
    if method == "two_stage":
        # Severity model on non-perfect grades weighted by likelihood of non-perfect.
        m = logistic(x, (y < 2).astype(int), "balanced")
        reg = Ridge(alpha=20).fit(x[y < 2], y[y < 2])
        return -m.predict_proba(z)[:, 1] * (2 - np.clip(reg.predict(z), 0, 2))
    raise ValueError(method)


def metric(scores, y, t):
    flag = scores < t
    def rate(mask):
        return float(flag[mask].mean()) if mask.sum() else None
    return {"zero_recall": rate(y == 0), "at_most_one_recall": rate(y <= 1),
            "perfect_false_alarm": rate(y == 2), "intermediate_flag": rate((y > 1) & (y < 2)),
            "zero_precision": float((y[flag] == 0).mean()) if flag.any() else None,
            "flags": int(flag.sum()), "zero_count": int((y == 0).sum()),
            "perfect_count": int((y == 2).sum()), "intermediate_count": int(((y > 1) & (y < 2)).sum())}


def paired_interval(scores, baseline, y, speaker, t, bt):
    rng = np.random.default_rng(110)
    speakers = np.unique(speaker)
    # Paired cluster bootstrap with fixed fitted models and thresholds.
    a = np.array([((scores < t) & (y == 0) & (speaker == s)).sum() for s in speakers])
    b = np.array([((baseline < bt) & (y == 0) & (speaker == s)).sum() for s in speakers])
    n = np.array([((y == 0) & (speaker == s)).sum() for s in speakers])
    sample = rng.integers(len(speakers), size=(2000, len(speakers)))
    den = n[sample].sum(1)
    dif = (a[sample].sum(1)-b[sample].sum(1))/np.maximum(den, 1)
    return np.quantile(dif[den > 0], [0.025, 0.975]).tolist()


def run():
    X, y, speaker, train, phone = features()
    if set(speaker[train]) & set(speaker[~train]):
        raise ValueError("Train/evaluation speaker overlap")
    x, yy, groups = X[train], y[train], speaker[train]
    xt, yt, st, pt = X[~train], y[~train], speaker[~train], phone[~train]
    folds = list(GroupKFold(n_splits=5).split(x, yy, groups))
    result, predictions, thresholds = {}, {}, {}
    for method in METHODS:
        oof = np.empty(len(x))
        for fit, val in folds:
            oof[val] = fit_predict(method, x[fit], yy[fit], x[val])
        thresholds[method] = [threshold(oof, yy, q) for q in TARGETS]
        predictions[method] = fit_predict(method, x, yy, xt)
        result[method] = {str(q): metric(predictions[method], yt, t) for q, t in zip(TARGETS, thresholds[method])}
        result[method]["training_oof"] = {str(q): metric(oof, yy, t) for q, t in zip(TARGETS, thresholds[method])}
        # Descriptive calibration, independent of operating-point selection.
        scaler = StandardScaler().fit(oof[:, None])
        mapping = LogisticRegression().fit(scaler.transform(oof[:, None]), yy == 0)
        prob = mapping.predict_proba(scaler.transform(predictions[method][:, None]))[:, 1]
        truth = yt == 0
        bins = np.minimum((prob * 10).astype(int), 9)
        result[method]["calibration"] = {
            "brier": float(np.mean((prob - truth) ** 2)),
            "mean_predicted": float(prob.mean()), "observed": float(truth.mean()),
            "ece_10": float(sum(abs((prob - truth)[bins == i].sum()) for i in range(10)) / len(yt))}
        t = thresholds[method][1]
        result[method]["families_at_5pct"] = {name: metric(predictions[method][ROUTE[pt] == i], yt[ROUTE[pt] == i], t) for i, name in enumerate(GROUPS)}
    for method in METHODS:
        result[method]["zero_recall_difference_vs_ridge_95pct_at_5pct"] = paired_interval(predictions[method], predictions["ridge"], yt, st, thresholds[method][1], thresholds["ridge"][1])
    return {"protocol": "Five grouped training folds; fixed transcript-only recognizer and raw templates; test speakers reused in prior work; conditional forced alignment", "train_speakers": int(len(np.unique(groups))), "test_speakers": int(len(np.unique(st))), "train_phones": len(yy), "test_phones": len(yt), "methods": result}


if __name__ == "__main__":
    print(json.dumps(run(), indent=2, allow_nan=False))
