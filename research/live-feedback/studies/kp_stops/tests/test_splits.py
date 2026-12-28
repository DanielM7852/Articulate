"""Splits: nobody (and no sentence) is on both sides."""
import kplib as K


def test_every_speaker_is_tested_once_and_roles_never_overlap():
    F = K.speaker_folds()
    assert sorted(f.test for f in F) == sorted(K.SPEAKERS)
    for f in F:
        assert f.tune != f.test and len(f.train) == 5
        assert not {f.test, f.tune} & set(f.train)


def test_strict_split_shares_neither_speaker_nor_sentence():
    clips = [f"{s}_arctic_a{n:04d}" for s in K.SPEAKERS for n in range(1, 60)]
    seen = {s: set() for s in K.SPEAKERS}
    for f in K.speaker_folds():
        for q in range(K.N_TEXT):
            tr, tu, te = K.split_clips(clips, f, q)
            spk = lambda c: {K.split_clip(i)[0] for i in c}
            utt = lambda c: {K.split_clip(i)[1] for i in c}
            assert spk(te) == {f.test} and spk(tu) == {f.tune} and spk(tr) == set(f.train)
            assert not utt(tr) & utt(te) and not utt(tr) & utt(tu)
            seen[f.test] |= set(te)
    assert all(len(v) == 59 for v in seen.values())       # every clip gets scored exactly somewhere


def test_text_fold_depends_only_on_the_sentence():
    assert K.text_fold("bdl_arctic_a0007") == K.text_fold("slt_arctic_a0007")
