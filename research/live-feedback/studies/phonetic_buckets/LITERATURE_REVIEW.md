# Literature review: cues, lip-reading and visual feedback for each sound category

**What this is.** The references behind the phonetic-bucket report ([REPORT.md](REPORT.md)). It's a focused review, not a
systematic one. It covers what each category's acoustic cue is, what a lip-reader can already see, how deaf and
hard-of-hearing speakers' production differs, and what is known about visual feedback.

**How each reference was checked (2026-12-20).**

- Every DOI below was resolved against Crossref by `scripts/verify_citations.py`. Title, authors, year and journal
  matched, and the output is in `results/citation_verification.json` (50 of 50 resolved).
- Abstracts came from Crossref or PubMed (43 of 50 retrieved; not included here). A claim marked **(abstract)** is taken from that abstract.
- Seven abstracts were not available. Claims about those papers are marked **(secondary)** and name the source used, or
  **(well known)** where the paper is a textbook landmark. Treat those with more caution.
- Papers already reviewed in detail by the normalization study are marked **(see SN review)**. Their full entries are
  in [../speaker_normalization/LITERATURE_REVIEW.md](../speaker_normalization/LITERATURE_REVIEW.md).

**Population tags:** `TH-adult` typical-hearing adults, `TH-child`, `D` deaf, `HoH` hard of hearing, `CI` cochlear
implant users, `ASR` engineering, `cog` cognitive psychology.

**The big caveat.** Almost no acoustic-cue study below used deaf speakers. The deaf-speaker studies are mostly small,
single-case or decades old. Nothing here tests a ribbon-style display.

---

## 1. What a lip-reader can already see (visemes)

A **viseme** is a group of sounds that look the same on the face. If a sound is visible, a deaf learner can check it
in a mirror. The ribbon is most useful for what the face hides.

1. **Fisher, C. G. (1968).** Confusions among visually perceived consonants. *JSHR* 11(4), 796–804.
   https://doi.org/10.1044/jshr.1104.796 — `TH-adult` (18)
   - **Finding (abstract, from the publisher's page; not in our PubMed fetch):** lip-read consonant confusions fall
     into mutually exclusive classes, which Fisher named *visemes*.
   - **Exact groups (secondary):** Files et al. 2015 (PMC4499841) list Fisher's initial-consonant visemes as
     /p b m d/, /f v/, /k g/, /hw w r/ and /ʃ t n l s z h dʒ tʃ/. Other secondary tables list Fisher's groups
     differently, so I rely only on the point they agree on: lip and lip-teeth places (/p b m/, /f v/) and lip
     rounding (/w/) are visible, while places behind the teeth mostly merge.
   - **Use here:** /p b m/, /f v/ and /w/ can be checked in a mirror. /t d n s z l/ and /k g ŋ/ largely can't be told
     apart by eye.
2. **Binnie, C. A., Montgomery, A. A., & Jackson, P. L. (1974).** Auditory and visual contributions to the perception
   of consonants. *JSHR* 17(4), 619–630. https://doi.org/10.1044/jshr.1704.619 — `TH-adult`
   - **Finding (abstract):** in noise, voicing and nasality survived best auditorily, while place was hurt most. The
     visual channel reduced *place* errors.
   - **Use here:** what the eyes give is mostly *place*. Voicing and nasality are invisible, so a deaf learner gets
     them only from feedback such as the ribbon.
3. **Walden, B. E., Prosek, R. A., Montgomery, A. A., Scherr, C. K., & Jones, C. J. (1977).** Effects of training on
   the visual recognition of consonants. *JSHR* 20(1), 130–145. https://doi.org/10.1044/jshr.2001.130 — `HoH` adults
   (31)
   - **Finding (abstract):** after 14 h of speechreading training, more visemes were recognized consistently. Most of
     the change came in the first few hours.
   - **Use here:** viseme boundaries are not fixed; trained viewers see more. Visibility differs by person.
4. **Bernstein, L. E., Demorest, M. E., & Tucker, P. E. (2000).** Speech perception without hearing. *Perception &
   Psychophysics* 62(2), 233–252. https://doi.org/10.3758/BF03205546 — `TH-adult` (96), severe–profound `D` (72)
   - **Finding (abstract):** the impaired-hearing group was *more* sensitive to visual phonetic information.
5. **Auer, E. T., & Bernstein, L. E. (2007).** Enhanced visual speech perception in individuals with early-onset
   hearing impairment. *JSLHR* 50(5), 1157–1165. https://doi.org/10.1044/1092-4388(2007/080) — early-onset `D/HoH`
   (112), `TH` (220)
   - **Finding (abstract):** speechreading accuracy was 43.6% words correct in the early-onset group, significantly
     above the hearing group.
   - **Use (4, 5):** many of Articulate's learners are expert lip-readers. The ribbon should not spend its channels on
     what they already see well.

## 2. Acoustic cues per category (typical speakers)

### Vowels

6. **Hillenbrand, J., Getty, L. A., Clark, M. J., & Wheeler, K. (1995).** Acoustic characteristics of American English
   vowels. *JASA* 97(5), 3099–3111. https://doi.org/10.1121/1.411872 — `TH-adult`, `TH-child` (139)
   - **Finding (abstract):** a replication of Peterson & Barney with 45 men, 48 women and 46 children in h-V-d
     syllables, with formant contours measured from LPC spectra. It found many differences from Peterson & Barney's
     averages.
   - **Use:** the reference that Articulate's vowel mapper already uses. Its men/women/child differences are the
     vocal-tract-scale problem.
7. **Peterson, G. E., & Barney, H. L. (1952).** Control methods used in a study of the vowels. *JASA* 24(2), 175–184.
   https://doi.org/10.1121/1.1906875 — **(see SN review)**.
8. **Nearey, T. M., & Assmann, P. F. (1986).** Modeling the role of inherent spectral change in vowel identification.
   *JASA* 80(5), 1297–1308. https://doi.org/10.1121/1.394433 — `TH-adult`
   - **Finding (abstract):** formants change significantly during the vowel, not only for the diphthongs /e/ and /o/
     but also for some "monophthongs". Listeners made more errors when the natural nucleus-to-offglide order was
     removed (32–38% vs 14%).
   - **Use:** "dot for steady vowels, path for moving ones" is a simplification. Most English vowels carry some
     movement that listeners use.
9. **Lee, S., Potamianos, A., & Narayanan, S. (2014).** Developmental acoustic study of American English diphthongs.
   *JASA* 136(4), 1880–1894. https://doi.org/10.1121/1.4894799 — `TH-child`, `TH-adult`
   - **Finding (abstract):** diphthong durations, F0, F1–F3 trajectories and transition rates were measured by age and
     gender, including how far onsets and offsets sit from nearby monophthongs.
   - **Use:** Articulate's game research already cites it for "diphthong endpoints are not the held monophthongs".
10. **Lobanov, B. M. (1971).** Classification of Russian vowels spoken by different speakers. *JASA* 49(2B), 606–608.
    https://doi.org/10.1121/1.1912396 — **(see SN review)**. Per-speaker z-scoring of formants.
11. **Lammert, A. C., & Narayanan, S. S. (2015).** On short-time estimation of vocal tract length from formant
    frequencies. *PLOS ONE* 10(7), e0132193. https://doi.org/10.1371/journal.pone.0132193 — **(see SN review)**.

### Fricatives and voicing

12. **Jongman, A., Wayland, R., & Wong, S. (2000).** Acoustic characteristics of English fricatives. *JASA* 108(3),
    1252–1263. https://doi.org/10.1121/1.1288413 — **(see SN review)**. Spectral peak, moments and amplitude
    distinguish the four places; the non-sibilants /f θ/ are the hardest pair.
13. **Stevens, K. N., Blumstein, S. E., Glicksman, L., Burton, M., & Kurowski, K. (1992).** Acoustic and perceptual
    characteristics of voicing in fricatives and fricative clusters. *JASA* 91(5), 2979–3000.
    https://doi.org/10.1121/1.402933 — `TH-adult`
    - **Finding (abstract):** voiced fricatives have glottal vibration for longer in the obstruent interval and larger
      F1 transitions. When fricatives of different voicing are adjacent, the voicing feature is heavily modified and
      sometimes fully assimilated.
    - **Use:** supports periodicity as the voicing cue, and warns that devoiced /z/ in connected speech is normal.
14. **Klatt, D. H. (1976).** Linguistic uses of segmental duration in English: acoustic and perceptual evidence.
    *JASA* 59(5), 1208–1221. https://doi.org/10.1121/1.380986 — review
    - **Finding (abstract):** in English, duration is often a primary perceptual cue to vowel length and to voicing,
      among other distinctions.
15. **Raphael, L. J. (1972).** Preceding vowel duration as a cue to the perception of the voicing characteristic of
    word-final consonants in American English. *JASA* 51(4B), 1296–1303. https://doi.org/10.1121/1.1912974 —
    `TH-adult` listeners
    - **Finding (abstract):** listeners heard final consonants as voiceless after short vowels, whatever voicing cues
      the consonant itself carried.
    - **Use (14, 15):** voicing is not one cue. A periodicity meter on the consonant misses part of what listeners use.

### Stops, flaps and glottal stops

16. **Lisker, L., & Abramson, A. S. (1964).** A cross-language study of voicing in initial stops: acoustical
    measurements. *Word* 20(3), 384–422. https://doi.org/10.1080/00437956.1964.11659830 — **(well known; abstract
    not retrieved)**. Introduced **voice-onset time (VOT)**, the delay from stop release to voicing, as the main
    voicing cue for initial stops.
17. **Stevens, K. N., & Blumstein, S. E. (1978).** Invariant cues for place of articulation in stop consonants.
    *JASA* 64(5), 1358–1368. https://doi.org/10.1121/1.382102 — synthetic-speech perception
    - **Finding (abstract):** listeners classified place consistently from formant transitions alone and from bursts
      plus transitions.
18. **Blumstein, S. E., & Stevens, K. N. (1979).** Acoustic invariance in speech production: evidence from
    measurements of the spectral characteristics of stop consonants. *JASA* 66(4), 1001–1017.
    https://doi.org/10.1121/1.383319 — `TH-adult`
    - **Finding (abstract):** the spectrum at release was matched to three gross shapes: diffuse-rising (alveolar),
      diffuse-falling (labial) and compact (velar).
    - **Use (17, 18):** stop place lives in the *shape* of the burst spectrum and in the neighbouring vowel's
      transitions. A single centroid can't separate a compact /k/ from a diffuse /p/, which is what we measured.
19. **Davidson, L. (2011).** Characteristics of stop releases in American English spontaneous speech. *Speech
    Communication* 53(8), 1042–1058. https://doi.org/10.1016/j.specom.2011.05.010 — `TH-adult`, spontaneous
    - **Finding (abstract, publisher page):** about a quarter of stops before a consonant were released. Release
      depended strongly on the stop's place and the next consonant's manner, and pre-pausal release differed between
      Black and white speakers (white speakers released about twice as often).
    - **Use:** a missing release is normal and dialect-dependent. The project's "no penalty for a quiet final t" is right,
      and it needs to cover more than final /t/.
20. **Zue, V. W., & Laferriere, M. (1979).** Acoustic study of medial /t,d/ in American English. *JASA* 66(4),
    1039–1050. https://doi.org/10.1121/1.383323 — `TH-adult` (6)
    - **Finding (abstract):** about 3,000 tokens. Realizations of medial /t d/, including flapping and glottalization,
      depend on phonetic environment, with significant differences between speakers.
21. **Eddington, D., & Taylor, M. (2009).** T-glottalization in American English. *American Speech* 84(3), 298–314.
    https://doi.org/10.1215/00031283-2009-023 — `TH-adult`
    - **Finding (abstract):** glottal stops for word-final prevocalic /t/ ("right ankle") were favoured before front
      vowels, by younger women, and by speakers from the Western US.
    - **Use (20, 21):** flapped and glottal /t/ are ordinary American English. They need a "no penalty" rule too.

### Affricates

22. **Howell, P., & Rosen, S. (1983).** Production and perception of rise time in the voiceless affricate/fricative
    distinction. *JASA* 73(3), 976–984. https://doi.org/10.1121/1.389023 — `TH-adult`
    - **Finding (abstract):** affricates have shorter rise times than fricatives, but rise time varies with the type
      of speech material, so no single value separates them.
    - **Use:** matches our result that rise time measured from frication onset carries no information on ARCTIC. The
      closure and the burst do.

### Nasals

23. **Fujimura, O. (1962).** Analysis of nasal consonants. *JASA* 34(12), 1865–1875.
    https://doi.org/10.1121/1.1909142 — `TH-adult`
    - **Finding (abstract):** nasal murmurs are described by formants *and antiformants*. The antiformant's location
      characterizes each nasal, and there are gross spectral features shared by nasals as a class.
    - **Use:** the murmur's class identity ("this is a nasal") is easy; its place is in an antiformant, which our
      all-pole LPC can't model.
24. **Kurowski, K., & Blumstein, S. E. (1987).** Acoustic properties for place of articulation in nasal consonants.
    *JASA* 81(6), 1917–1927. https://doi.org/10.1121/1.394756 — `TH-adult` (3)
    - **Finding (abstract):** /m/ vs /n/ place was carried by the *change* in band energies from murmur to release.
      Over 89% of tokens were classified correctly that way.
    - **Use:** nasal place is in the murmur-to-vowel transition, not in the steady murmur. That matches what we
      measured.

### Approximants

25. **Espy-Wilson, C. Y. (1992).** Acoustic measures for linguistic features distinguishing the semivowels /w j r l/ in
    American English. *JASA* 92(2), 736–757. https://doi.org/10.1121/1.403998 — `TH-adult` (4)
    - **Finding (abstract):** relative acoustic measures separated the features of the semivowels, though every
      property overlapped somewhat between the sounds being distinguished.
    - **Use:** /w j r l/ need *different* cues (F2 for w vs y, F3 for r), as the project's category table anticipates.
26. **Delattre, P., & Freeman, D. C. (1968).** A dialect study of American r's by x-ray motion picture. *Linguistics*
    6(44), 29–68. https://doi.org/10.1515/ling.1968.6.44.29 — **(well known; abstract not retrieved)**. American /r/ is
    made with very different tongue shapes (often grouped as "bunched" and "retroflex") that sound alike. One acoustic
    target, many tongue shapes.

## 3. Speech of deaf and hard-of-hearing speakers

27. **Monsen, R. B. (1978).** Toward measuring how well hearing-impaired children speak. *JSHR* 21(2), 197–219.
    https://doi.org/10.1044/jshr.2102.197 — `HoH/D` adolescents (37), `TH` (2)
    - **Finding (abstract):** two measures, the VOT difference between /t/ and /d/ and the F2 difference between /i/
      and /ɔ/, accounted for about 70% of the variance in intelligibility.
    - **Use:** the strongest single argument for ranking *voicing contrast* and *vowel front–back contrast* high.
      Both are contrasts (differences between two of the learner's own sounds), not single-sound values.
28. **Monsen, R. B. (1974).** Durational aspects of vowel production in the speech of deaf children. *JSHR* 17(3),
    386–398. https://doi.org/10.1044/jshr.1703.386 — `D` (12) vs `TH` (5) adolescents
    - **Finding (abstract):** deaf speakers' /i/ and /ɪ/ occupied much more restricted duration ranges, and the
      following consonant's influence on vowel duration differed.
    - **Use:** duration is part of the vowel and voicing story, and it's invisible on a formant map.
29. **Smith, C. R. (1975).** Residual hearing and speech production in deaf children. *JSHR* 18(4), 795–811.
    https://doi.org/10.1044/jshr.1804.795 — congenitally `D` children (40)
    - **Finding (abstract):** mean intelligibility 18.7%. Phoneme production errors correlated −0.80 with
      intelligibility. Prosodic errors from poor phonatory control explained much of the spread, and errors of place
      and voicing persisted.
30. **Lane, H., & Webster, J. W. (1991).** Speech deterioration in postlingually deafened adults. *JASA* 89(2),
    859–866. https://doi.org/10.1121/1.1894647 — postlingual `D` adults
    - **Finding (abstract):** more pitch variability, slower timing, and less differentiation of place of
      articulation in fricatives and plosives.
31. **Fletcher, S. G., Mahfuzh, F., & Hendarmin, H. (1999).** Nasalance in the speech of children with normal hearing
    and children with hearing loss. *AJSLP* 8(3), 241–248. https://doi.org/10.1044/1058-0360.0803.241 — profound `D`
    children (30), `TH` (30)
    - **Finding (abstract):** the deaf group had *more* nasalance when nasal consonants were absent and *less* when the
      utterance was loaded with nasal consonants. Read as limited control of nasal versus oral sound emission.
    - **Use:** the nasal problem in deaf speech is mostly *velum timing* (nasal leaking into vowels, missing in
      nasals), not nasal-consonant place. That changes what the nasal card should draw.
32. **Todd, A. E., Edwards, J. R., & Litovsky, R. Y. (2011).** *JASA* 130(6), 3969–3979.
    https://doi.org/10.1121/1.3652852 — `CI-child` **(see SN review)**. Less /s/–/ʃ/ contrast even in productions judged
    correct.
32b. **Reidy, P. F., Kristensen, K., Winn, M. B., Litovsky, R. Y., & Edwards, J. R. (2017).** *Ear and Hearing* 38(1),
    42–56. https://doi.org/10.1097/AUD.0000000000000349 — `CI-child` **(see SN review)**.
33. **Lane, H., Matthies, M. L., Guenther, F. H., et al. (2007).** Effects of short- and long-term changes in auditory
    feedback on vowel and sibilant contrasts. *JSLHR* 50(4), 913–927. https://doi.org/10.1044/1092-4388(2007/065) —
    postlingual `CI-adult` (8) **(see SN review)**. Contrasts change over months after implantation.

## 4. Visual feedback for deaf and hard-of-hearing speakers, and motor learning

34. **Ertmer, D. J., Stark, R. E., & Karlan, G. R. (1996).** Real-time spectrographic displays in vowel production
    training with children who have profound hearing loss. *AJSLP* 5(4), 4–16. https://doi.org/10.1044/1058-0360.0504.04
    — profound `D` children (2)
    - **Finding (abstract):** one child improved on all trained vowels, the other on the first target only.
35. **Ertmer, D. J., & Maki, J. E. (2000).** A comparison of speech training methods with deaf adolescents. *JSLHR*
    43(6), 1509–1523. https://doi.org/10.1044/jslhr.4306.1509 — `D` adolescents (4) **(see SN review)**. Both
    spectrographic displays and non-instrumental training improved target consonants.
36. **Pratt, S. R., Heintzelman, A. T., & Deming, S. E. (1993).** The efficacy of using the IBM SpeechViewer Vowel
    Accuracy Module to treat young children with hearing impairment. *JSHR* 36(5), 1063–1074.
    https://doi.org/10.1044/jshr.3605.1063 — `HoH` preschool children (6; 5 completed)
    - **Finding (abstract):** treatment effects for /u/ in 4 of 5 children, /a/ in 2, /i/ in 1. The module gave
      **inaccurate feedback on low-intensity, hypernasal and high-pitched utterances**.
    - **Use:** the conditions where the old system failed are typical of deaf speech. It's direct support for
      abstaining (showing "unknown") rather than drawing a confident wrong mark.
37. **Massaro, D. W., & Light, J. (2004).** Using visible speech to train perception and production of speech for
    individuals with hearing loss. *JSLHR* 47(2), 304–320. https://doi.org/10.1044/1092-4388(2004/025) — `HoH` children
    (7, aged 8–13)
    - **Finding (abstract):** an animated talking head showed the tongue, teeth and palate, plus *supplementary
      features: neck vibration for voicing and turbulent airflow for frication*. Perception and production improved
      for all 7 children and generalized to untrained words.
    - **Use:** precedent for a shared voicing symbol across sounds, and for a texture symbol for frication. It's
      the closest published design to the project's "textured line". Small, uncontrolled study.
38. **Bernhardt, B., Gick, B., Bacsfalvi, P., & Ashdown, J. (2003).** *Clinical Linguistics & Phonetics* 17(3),
    199–216. https://doi.org/10.1080/0269920031000071451 — moderate–severe `HoH` adolescents (4)
    - **Finding (abstract):** electropalatography and ultrasound feedback over 14 weeks, with targets /s/–/ʃ/, /l/ and
      /r/, and tense–lax high vowels.
39. **McAllister Byun, T., & Hitchcock, E. R. (2012).** *AJSLP* 21(3), 207–221.
    https://doi.org/10.1044/1058-0360(2012/11-0083) — `TH-child` (11) **(see SN review)**. Spectral (LPC) biofeedback
    for /r/ helped after traditional treatment failed.
40. **McAllister Byun, T. (2017).** *JSLHR* 60(5), 1175–1193. https://doi.org/10.1044/2016_JSLHR-S-16-0038 — `TH-child`
    (7) **(see SN review)**. In this single-subject randomization study, 4 of 7 responded.
41. **Hitchcock, E. R., & McAllister Byun, T. (2015; online 2014).** Enhancing generalisation in biofeedback intervention using the
    challenge point framework: a case study. *Clinical Linguistics & Phonetics* 29(1), 59–75.
    https://doi.org/10.3109/02699206.2014.956232 — `TH-child` (1)
    - **Finding (abstract):** gains from ultrasound biofeedback that had not generalized beyond words did generalize
      once task difficulty was adapted step by step.
42. **Maas, E., Robin, D. A., Austermann Hula, S. N., et al. (2008).** Principles of motor learning in treatment of
    motor speech disorders. *AJSLP* 17(3), 277–298. https://doi.org/10.1044/1058-0360(2008/025) — tutorial
    **(see SN review)**. Feedback type, frequency and timing matter. Frequent, immediate feedback can help practice and
    hurt retention.
43. **Salmoni, A. W., Schmidt, R. A., & Walter, C. B. (1984).** Knowledge of results and motor learning: a review and
    critical reappraisal. *Psychological Bulletin* 95(3), 355–386. https://doi.org/10.1037/0033-2909.95.3.355 —
    **(well known; abstract not retrieved)**. The source of the "guidance hypothesis": feedback given too often or too
    continuously becomes a crutch, and performance drops when it's removed.
44. **Sugden, E., Lloyd, S., Lam, J., & Cleland, J. (2019).** *IJLCD* 54(5), 705–728.
    https://doi.org/10.1111/1460-6984.12478 **(see SN review)**. Ultrasound biofeedback review: mostly single-case
    designs, 81% targeting rhotics.

## 5. How much a person can watch at once

45. **Luck, S. J., & Vogel, E. K. (1997).** The capacity of visual working memory for features and conjunctions.
    *Nature* 390, 279–281. https://doi.org/10.1038/36846 — `cog`
    - **Finding (abstract):** visual working memory holds about four objects at once, and each object can carry several
      features.
46. **Pylyshyn, Z. W., & Storm, R. W. (1988).** Tracking multiple independent targets: evidence for a parallel
    tracking mechanism. *Spatial Vision* 3(3), 179–197. https://doi.org/10.1163/156856888X00122 — `cog`
    - **Finding (abstract):** observers tracked up to 5 of 10 identical moving objects.
47. **Wickens, C. D. (2008).** Multiple resources and mental workload. *Human Factors* 50(3), 449–455.
    https://doi.org/10.1518/001872008X288394 — `cog`, review
    - **Finding (abstract):** a four-dimensional multiple-resource model predicts when two tasks interfere.
    - **Use (45–47):** these are lab tasks with no speaking. They bound what is plausible. A few *objects* can be held,
      and two tasks interfere less when they use different resources (seeing a spatial display vs speaking). They
      can't tell us how many ribbon channels a deaf speaker can follow while talking. That is an open experiment.

## 6. Assessment

48. **Witt, S. M., & Young, S. J. (2000).** *Speech Communication* 30(2–3), 95–108.
    https://doi.org/10.1016/S0167-6393(99)00044-8 — **(see SN review)**. Goodness of Pronunciation (GOP) scores from
    recognizer posteriors.

---

## Gaps found

- **No study tests a phoneme-category ribbon** for deaf speakers, or any multi-category continuous display while
  talking.
- **No phone-level recognizer accuracy for deaf speech.** Articulate's calibration memo cites word error rates of 52.6%
  for d/Deaf speakers vs 5.0% for hearing speakers (Zhao et al. 2024), which I did not re-verify here.
- **Latency tolerance for visual speech feedback** in deaf learners: I found no primary source. Treated as unknown.
- **Visemes for vowels** and how well lip rounding and jaw opening show vowel errors: not covered here.
