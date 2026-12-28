# Ranking on 36 UCLA syllables

**1,024 → 16 had the highest 36-way accuracy at 88.61%.** The best four-value model was 64 → 4 at 76.25%. Directly matching the full WavLM features scored 77.78% on these held-out queries.

[All 90 runs](CVC-width-runs.csv) · [Summary](CVC-width-summary.csv) · [27 contrasts per design](CVC-width-pairs.csv) · [Slides](Articulate-Progress.pdf)

## Which of the 36 syllables did the other person say?

Higher accuracy is better. A random choice would be correct 2.8% of the time. Each cell averages both directions of the speaker swap and five random starts.

| Input | 4 outputs | 8 outputs | 16 outputs |
| --- | ---: | ---: | ---: |
| 32 | 75.97% | 82.50% | 85.42% |
| 64 | 76.25% | 82.22% | 85.83% |
| 1,024 | 75.69% | 86.11% | 88.61% |

## Which first consonant did the other person say?

The two choices have the same written vowel and ending, as in “puk” and “tuk”. Chance is 50%. Across 27 contrasts, 1,024 → 16 had the highest average at 96.11%. Full WavLM scored 90.28%. Each pair has just eight comparisons per start. Individual pair percentages can move substantially with a single recording.

| Input | 4 outputs | 8 outputs | 16 outputs |
| --- | ---: | ---: | ---: |
| 32 | 93.06% | 94.35% | 95.19% |
| 64 | 93.24% | 94.07% | 95.56% |
| 1,024 | 92.04% | 94.54% | 96.11% |

## How consistent were the 36-way results?

The two voice columns average five starts per held-out speaker. Speed columns average both speakers. The last two columns show the lowest and highest seed means across the two voices.

| Model | Voice 1 | Voice 2 | Fast | Slow | Lowest start | Highest start |
| --- | ---: | ---: | ---: | ---: | ---: | ---: |
| 32 → 4 | 79.2% | 72.8% | 69.7% | 82.2% | 69.4% | 78.5% |
| 32 → 8 | 84.2% | 80.8% | 78.9% | 86.1% | 80.6% | 84.7% |
| 32 → 16 | 84.4% | 86.4% | 83.9% | 86.9% | 83.3% | 88.2% |
| 64 → 4 | 75.8% | 76.7% | 69.7% | 82.8% | 70.1% | 83.3% |
| 64 → 8 | 83.9% | 80.6% | 78.1% | 86.4% | 79.2% | 86.1% |
| 64 → 16 | 85.8% | 85.8% | 81.4% | 90.3% | 83.3% | 88.9% |
| 1,024 → 4 | 78.1% | 73.3% | 68.3% | 83.1% | 74.3% | 77.8% |
| 1,024 → 8 | 86.4% | 85.8% | 81.4% | 90.8% | 81.9% | 89.6% |
| 1,024 → 16 | 90.6% | 86.7% | 86.1% | 91.1% | 86.1% | 91.0% |

## What changed from the digit test?

With four outputs, using all 1,024 standardized features instead of 32 PCA values changed accuracy by -0.28 percentage points on syllables and +11.99 points on [digits](Width-comparison.md). The two experiments differ in vocabulary, speakers, training examples and sampling.

- Each UCLA fold used 216 training clips from a single speaker, with three takes per prompt and speed. Ranking learned from different takes of that speaker. Half the training triples explicitly contrasted syllables differing only in the first consonant. The remaining triples used randomly selected alternatives. The digit models could learn matches between five training voices.
- Each UCLA fold reserved 72 reference clips from the training speaker and 72 queries from the other speaker. We swapped speakers, reusing the same 144 evaluation recordings. Both the 36-way and paired tests used the other voice at the query speed, with ties sharing credit. Repeating training does not create more independent speakers.
- The model used a 16-unit GELU hidden layer, Adam at 0.001, 500 reconstruction updates and 500 ranking updates. Standardization and PCA were fitted on each training voice alone. Wider inputs add weights and change the reconstruction target. All ten earlier 32 → 4 score records reproduced exactly.
- This is an exploratory model comparison on previously studied recordings. Testing more speakers on similar words is necessary before choosing a scoring model or changing the live cursor.
