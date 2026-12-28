"""The main figures in EVIDENCE.md, compared with the tracked result files. Needs no audio, weights or cache.

If a study is rerun and a number moves, this fails: update the document, not just the test."""
import json
from pathlib import Path

import pandas as pd
import pytest

S = Path(__file__).resolve().parents[1] / "studies"
SSH, NORM, CAT, CAL, KPT = (S / d / "results" for d in
                            ("s_vs_sh", "speaker_normalization", "phonetic_buckets", "calibration", "kp_stops"))


def js(p):
    return json.loads(p.read_text())


def near(value, published, places):
    assert round(float(value), places) == pytest.approx(published)


def pick(df, **where):
    for k, v in where.items():
        df = df[df[k] == v]
    assert len(df) == 1, (where, len(df))
    return df.iloc[0]


def test_s_vs_sh():
    s = js(SSH / "summary.json")
    r, fb, ro = s["recognition"], s["feedback"], s["routing"]
    assert (r["_counts"]["s"], r["_counts"]["sh"], r["_counts"]["clips"]) == (4715, 2108, 2857)
    for system, f1 in dict(gen_offline=.984, gen_live=.960, rule=.766, rule_cal=.925, lr=.749, lr_cal=.924).items():
        near(r[system]["macro_f1"], f1, 3)
    for system, worst in dict(gen_live=.93, rule=.25, rule_cal=.81).items():
        near(min(r[system]["per_speaker_f1"].values()), worst, 2)
    for system, med, p90, answered in (("gen_live", 188, 252, .18), ("rule_cal", 63, 94, .79)):
        near(fb[system]["onset_delay_ms"]["median"], med, 0)
        near(fb[system]["onset_delay_ms"]["p90"], p90, 0)
        near(fb[system]["answer_rate"], answered, 2)
    near(ro["acoustic_gate"]["false_activations_per_min_non_target"], 60, 0)
    near(s["routed_pipeline"]["false_activations_per_min_non_target"], 1.7, 1)
    near(s["routed_pipeline"]["coverage"], .96, 2)
    near(fb["rule_cal"]["within_sound_sd_median"], .13, 2)
    near(fb["rule_cal_ema"]["within_sound_sd_median"], .07, 2)
    u = js(SSH / "uncertainty.json")
    assert u["gen_live"]["ci95"] == [.946, .971] and u["gen_live_minus_rule_cal"]["ci95"] == [-.007, .083]


def test_normalization():
    v = js(NORM / "variance_decomposition.json")["share_of_variance"]
    near(v["class_only (S vs SH)"], .38, 2)
    near(v["speaker_and_speaker_x_class, beyond class"], .50, 2)
    m = js(NORM / "normalization_summary.json")["methods"]
    near(m["hiss_median"]["pooled_f1"], .902, 3)
    target_free = [x for x in m.values() if round(x["pooled_f1"], 3) == .861]
    assert len(target_free) == 1 and target_free[0]["speakers_better_than_none"] == 7
    near(target_free[0]["worst_speaker_f1"], .59, 2)


def test_categories():
    g = pd.read_csv(CAT / "generalist_by_bucket.csv").query("mode == 'live'").set_index("bucket")
    assert g.n_segments.sum() == 101222
    assert (g.display_delay_median_ms.min(), g.display_delay_median_ms.max()) == (142, 195)
    late = g.share_answer_after_sound_ended
    assert late["vowel"] == pytest.approx(.82, abs=.006)  # stored as 0.815
    near(late.drop("vowel").min(), .96, 2)
    near(late.drop("vowel").max(), .99, 2)
    c = pd.read_csv(CAT / "generalist_bucket_confusion_live.csv").set_index("bucket")
    right = [c.loc[b, b] for b in c.index]
    near(min(right), .86, 2)
    near(max(right), .97, 2)
    near(g.phone_recall_strict["vowel"], .69, 2)
    near(js(CAT / "ribbon_load.json")["phones_per_second_of_speech"], 11.45, 2)


def test_calibration():
    k = pd.read_csv(CAL / "K_rank_rule_summary.csv")
    near(pick(k, pairs="5 then 10", scenario="typical").apart_min, .99, 2)
    near(pick(k, pairs="5 then 10", scenario="typical, mic bright").apart_min, .37, 2)
    near(pick(k, pairs="5 then 10", scenario="same S, vowel").apart_max, .74, 2)
    g = pick(pd.read_csv(CAL / "J_goals.csv"), rule="rank", pairs="5 then 10")
    near(g["G2 same different"], .072, 3)
    a = pd.read_csv(CAL / "A_summary.csv").query("correction == 'none'").contrast_ratio_median
    assert (round(a.min(), 2), round(a.max(), 2)) == (.58, 1.41)
    z = pd.read_csv(CAL / "D_verdict_zones.csv")
    awb = z[z.spk == "awb"].share_of_verdicts_wrong
    assert (round(awb.min(), 2), round(awb.max(), 2)) == (.63, .65)
    assert z[z.spk != "awb"].share_of_verdicts_wrong.max() < .075


def test_stops():
    c = pd.read_csv(KPT / "place_curve.csv")
    for model, med, worst in (("MLP mel", .785, .625), ("centroid", .564, .368)):
        x = pick(c, split="strict", task="k / p / t", model=model, look_ms=30)
        near(x["median"], med, 3)
        near(x["worst"], worst, 3)
    s = pd.read_csv(KPT / "stream_summary.csv")
    t = pd.read_csv(KPT / "stronger_summary.csv")
    for df, system, cov, acc in ((s, "mlp", .190, .881), (t, "chosen", .265, .820), (s, "router", .942, .996)):
        x = pick(df, system=system, task="k_p_t")
        near(x.coverage, cov, 3)
        near(x.accuracy, acc, 3)
        assert x.n == 11078
    ff = pd.read_csv(KPT / "stream_ff_by_speaker.csv").query("system == 'mlp'")
    near(ff.n.sum() / ff.minutes.sum(), 3.9, 1)
    assert (round(ff.per_min.min(), 1), round(ff.per_min.max(), 1)) == (.8, 13.5)
    f = pick(pd.read_csv(KPT / "prompted_forced.csv"), release="causal", model="MLP mel", task="k_p_t", look_ms=30)
    near(f.accuracy, .73, 2)
    a = pick(pd.read_csv(KPT / "prompted_abstain.csv"), release="causal", model="MLP mel", task="k_p_t", look_ms=30)
    near(a.accuracy, .88, 2)
    near(a.coverage_all, .28, 2)
    r = pd.read_csv(KPT / "prompted_release.csv").set_index("label").detector_found
    assert [round(r[x], 2) for x in "kpt"] == [.92, .58, .77]
    v = pd.read_csv(KPT / "voicemodel_made_vs_expected.csv").query("who == 'router'")
    near(pick(v, letter="b d g", closure_measured="not periodic").says_voiced, .97, 2)
    near(pick(v, letter="p t k", closure_measured="periodic closure").says_voiced, .09, 2)


def test_review_ceiling():
    """REVIEW.md question 2 and 3: low coverage on the tuning speakers, and the prompted ceiling."""
    t = pd.read_csv(KPT / "stronger_thresholds.csv").query("model == 'mlp_05'").tune_coverage
    assert [round(x, 2) for x in (t.min(), t.median(), t.max())] == [.08, .16, .28]
    f = pd.read_csv(KPT / "prompted_forced.csv").query("release == 'causal' and model == 'MLP mel' and task == 'k_p_t'")
    right = (100 * f.accuracy * f.n_released / 11078).set_axis(f.look_ms)
    assert (round(right[30]), round(right[80])) == (56, 58)
