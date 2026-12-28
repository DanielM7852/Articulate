# A larger speaker test

The [Speech Commands paper](https://arxiv.org/abs/1804.03209) describes a collection of 105,829 recordings, 35 word labels and 2,618 speakers. We inspected **only** the filename column of [Google’s v0.02 validation split at this revision](https://huggingface.co/datasets/google/speech_commands/tree/a751309c0fd613e8a5d30d77900f30e8b42bc2da/v0.02). We did not train on it.

The 9,982 paths include one background recording. We excluded it and counted the other 9,981 filenames by the speaker ID preceding `_nohash_` and by word directory. This yielded 256 distinct IDs and 35 word labels. The counts describe the validation split alone. They establish filename coverage. Audio quality and speaker identity still need verification.

| Word set | IDs with at least one take of each | IDs with at least three takes of each |
| --- | ---: | ---: |
| All 35 words | 1 | 0 |
| Ten commands | 48 | 33 |
| Ten digits | 46 | 39 |
| “go” and “no” | 115 | 46 |
| “tree” and “three” | 69 | 1 |

**Next pilot.** Use “go”, “no”, “on”, “off”, “up”, “down”, “left”, “right”, “yes” and “stop”. The 33 validation IDs meeting the three-take threshold could supply 990 clips in a balanced subset. Check the training and test partitions for sufficient speakers and overlap before fitting any model. Assign entire speaker IDs to separate partitions. Use different recordings for references and queries. Report the “go” and “no” contrast separately. Keep the test set sealed until the model choice is fixed.

[Full coverage counts](Speech-commands-coverage.csv) · [Counting script](command_coverage.py). To reproduce, run `python command_coverage.py /path/to/validation-00000-of-00001.parquet` with PyArrow installed. The inventory used PyArrow 25.0.1 and read only metadata and the file column.
