"""Cache causal features for the 2,997 clips and build the stop table with estimated release times.
Rerun: .venv/bin/python studies/kp_stops/scripts/01_features.py      (about 1 minute)

Outputs: cache/rel.npy, cache/per_decision.npy, cache/clips.parquet (not kept in git)
         results/stops.parquet        one row per labeled k p t b d g: times, context, estimated release
         results/inventory.csv        counts per speaker and context
         results/release_check.csv    our release rate vs the earlier study's stop_release.csv (should match)
"""
from multiprocessing import Pool

import numpy as np
import pandas as pd

import kplib as K


def one(args):
    cid, S = args
    x = K.read_wav(cid)
    F = K.features(x)
    rel = [K.find_release(x, r.start_s, r.end_s) for r in S.itertuples()]
    return cid, F["rel"], np.stack([F["level"], F["ref"], F["periodicity"]], 1).astype(np.float32), rel, len(x) / K.SR


def context(r) -> str:
    if r.next in K.VOWELS:
        return "after s, before vowel" if r.prev == "s" else "before vowel"
    return "before pause" if r.next in K.PAUSES else "before consonant"


if __name__ == "__main__":
    for d in (K.RES, K.FIG, K.CACHE):
        d.mkdir(exist_ok=True)
    seg = pd.read_parquet(K.BUCKETS / "results" / "segments.parquet")
    st = seg[seg.cmu.isin(list("kptbdg"))].reset_index(drop=True)
    groups = dict(list(st.groupby("clip_id")))
    jobs = [(c, groups.get(c, st.iloc[:0])) for c in sorted(seg.clip_id.unique())]
    with Pool(8) as pool:
        out = pool.map(one, jobs, chunksize=16)
    np.save(K.CACHE / "rel.npy", np.concatenate([o[1] for o in out]))
    np.save(K.CACHE / "per_decision.npy", np.concatenate([o[2] for o in out]))
    nm, nd = np.array([len(o[1]) for o in out]), np.array([len(o[2]) for o in out])
    pd.DataFrame({"clip_id": [o[0] for o in out], "m0": np.r_[0, nm.cumsum()[:-1]], "nm": nm,
                  "d0": np.r_[0, nd.cumsum()[:-1]], "nd": nd, "dur_s": [o[4] for o in out]}
                 ).to_parquet(K.CACHE / "clips.parquet")
    st = pd.concat([groups[c].assign(release_s=np.array(r, dtype=float))
                    for (c, _), (_, _, _, r, _) in zip(jobs, out) if c in groups], ignore_index=True)
    st["context"] = [context(r) for r in st.itertuples()]
    st["text_fold"] = st.clip_id.map(K.text_fold)
    st.to_parquet(K.RES / "stops.parquet")
    st["released"] = st.release_s.notna()
    inv = st.groupby(["cmu", "context", "speaker"]).size().unstack(fill_value=0)
    inv["all"] = inv.sum(1)
    inv["released_share"] = st.groupby(["cmu", "context"]).released.mean().round(3)
    inv.to_csv(K.RES / "inventory.csv")
    old = pd.read_csv(K.BUCKETS / "results" / "stop_release.csv").query("threshold_db == 6.0")
    st["ctx3"] = st.context.replace({"after s, before vowel": "before vowel"})
    new = st.groupby(["ctx3", "cmu"]).released.mean().round(3).rename("here").reset_index()
    chk = new.merge(old, left_on=["ctx3", "cmu"], right_on=["context", "cmu"])[["ctx3", "cmu", "n", "here", "release_detected"]]
    chk.to_csv(K.RES / "release_check.csv", index=False)
    print(inv.to_string()); print(chk.to_string())
    d = 1000 * (st.release_s - st.start_s)
    print(pd.concat([d, st.cmu], axis=1).groupby("cmu")[0].describe().round(0))
    print((1000 * (st.end_s - st.release_s)).groupby(st.cmu).describe().round(0))
