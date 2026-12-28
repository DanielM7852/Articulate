# For coding agents working in `research/live-feedback/`

The repository's root `AGENTS.md` still applies. This file adds what this folder needs.

## Reach for

- **Any claim or number:** [EVIDENCE.md](EVIDENCE.md). Cite the claim ID and carry its "Do not use it to claim" column with it.
- **Any delay:** [the delay table](EVIDENCE.md#delay-definitions). Name the start and end points.
- **Combining with `../trajectory/`:** [BRIDGE.md](BRIDGE.md). Metrics on the two sides are not comparable.
- **"Why not just…?":** [DECISIONS.md](DECISIONS.md), including the rejected ideas.
- **A word that seems ambiguous:** [GLOSSARY.md](GLOSSARY.md). *Recognizer*, *generalist* and *router* are the same model.
- **Running code:** [REPRODUCE.md](REPRODUCE.md).

## Rules

1. Describe the evidence as *typical adult speech, read aloud*. Say plainly that deaf learners were not tested.
2. "Accuracy" here is agreement with a dictionary label. Call it that. It is not pronunciation quality.
3. Keep *measured*, *simulated* and *inferred* separate when you summarize.
4. Set targets and scales from something other than the learner's unchecked sounds.
5. Hold out the test speaker **and** the test sentences. Set thresholds on other speakers and report the worst speaker.
6. Bring the [open decisions](DECISIONS.md#open-decisions-for-the-project-owner) to the project owner with options.
7. Get the project owner's go-ahead before running the recognizer on new audio or recording people.
8. Commit code and aggregate results only. Audio, weights, caches and per-sound tables stay in ignored folders.

## Layout

`fricatives/` is the shared Python package; `studies/` imports it. Study scripts find their inputs by folder depth, so moving a
study folder breaks them. `EVIDENCE.md` outranks older wording inside a study.

Before committing: `.venv/bin/python -m pytest -q` and `.venv/bin/python -m pytest -q studies/kp_stops/tests`.
