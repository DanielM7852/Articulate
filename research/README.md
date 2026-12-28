# Speech trajectory research

Offline experiments on whether a compact, learned speech path can guide pronunciation practice. Nothing here is connected to the app.

- [Research walkthrough](Articulate_Progress/Articulate-Progress.md) covers the findings, limits and next steps.
- [trajectory/](trajectory/README.md) holds the code, tests and reproduction commands.
- [Articulate_Progress/](Articulate_Progress/) holds the reports, aggregate tables, slides and the scripts that build them.
- [Roadmap](Articulate_Roadmap.md), [datasets](Articulate_Datasets.md) and [experiment plan](Articulate_Experiment_Plan.md) record the original planning.
- [live-feedback/](live-feedback/README.md) is a separate set of studies on what can be shown while someone speaks. [How the two fit](live-feedback/BRIDGE.md).

## Not included

Audio, model weights, feature caches and per-speaker predictions stay in ignored local storage. The four browser replays (`Adaptive.html`, `Components.html`, `Smoothness.html` and `Speak.html`) embed speech recordings, so links to them work only where they have been generated locally.

`Articulate_Progress/Trajectory-smoothness-8h.md` and `Articulate_Progress/Adaptive-protocol.md` are frozen protocols whose hashes are recorded with the results. Do not edit them. The first one keeps links written for an earlier folder layout, where `../Articulate/research/trajectory/` is now `../trajectory/`.

`trajectory/adaptive_run.py` is also hash-locked and unchanged. It looks for `Articulate_Progress/Adaptive-protocol.md` beside the repository folder, so copy the report folder there before rerunning that study in a fresh clone.

The two cluster job files linked from the autoencoder report are not included.
