# Compute budget for the 32D to 4D pilot

**Use the laptop for the current 40 clips.** The 5.3 MiB feature cache removes WavLM from the training loop. The model has 1,220 parameters. Training selects dynamic time warping paths on CPU, so allocating a GPU would still leave that step on CPU.

## Measurements on 18 December 2026

On the development laptop (Ryzen AI 9 HX 370, WSL, Python 3.12 and PyTorch 2.8 CPU), the timing harness uses all 40 clips and both speakers. Its 1,296 frames provide a workload for sizing. It does not test generalization or save a trained model. Reproduce with the [local pilot cache](README.md) from this directory, in the pilot Python environment.

```sh
OPENBLAS_NUM_THREADS=1 MKL_NUM_THREADS=1 OMP_NUM_THREADS=1 /usr/bin/time -v python cpu_bench.py --steps 500 --seed 0
```

For the reported single-core run, the process was also pinned to logical CPU 2 using `taskset -c 2`. The timer includes importing dependencies, loading the frame cache, fitting the shared PCA and creating the optimizer. Individual phase times cover optimizer updates only. Each update uses 16 matched triplets for ranking and all 40 clips for reconstruction where applicable. Adam uses a learning rate of 0.001. The budget is for comparison, with no claim that 500 steps is optimal.

| Work on one logical CPU | Seconds |
| --- | ---: |
| Shared reconstruction warm-up, 500 updates | 1.73 |
| Reconstruction control, 500 more updates | 2.17 |
| Ranking alone, 500 updates from warm-up | 21.83 |
| Ranking + 0.1 × normalized reconstruction, 500 updates from warm-up | 18.06 |
| Whole process including startup and setup | **45.45** |

Peak process RSS was 355 MiB. Three short trials (seeds 0–2, 100 warm-up steps, then 100 steps each for ranking and combined loss) took 3.43–5.63 seconds for the combined phase alone. A separate timing of the existing ABX evaluator's 400 directed 4D distances took 0.63 seconds. Longer clips can be substantially slower because the alignment grid grows with the product of the two frame counts.

A separate CPU extraction run used four logical cores and local weights with a fresh frame output directory. It took about 25 seconds for 26.5 seconds of speech across 40 recordings, peaking at 1.70 GiB process RSS. This includes model verification and startup. Extraction is already done for the current pilot.

## NRP allocation if the work grows

No resources have been created. These are estimates from local measurements. NRP scheduling, image pulls, transfers and platform overhead are unmeasured. Verify data permissions before moving any recordings or features.

| Stage | Resource requests and limits per pod | Estimated compute time |
| --- | --- | --- |
| Current 40 clips | Local, zero pods | Under a minute for the measured comparison |
| New small batch of similar clips, only if needed | One CPU Job, 4 CPUs, 3 GiB RAM, no GPU, weights staged | Roughly 1–3 minutes per 100 short clips, depending on node and duration |
| First four-speaker pilot with cached features | One CPU Job, 1 CPU, 1 GiB RAM, no GPU | Allow 30–90 minutes for the nested sweep below |

For the four-speaker plan, use 4 outer held-out speakers × (3 inner validation splits + 1 final refit) × 3 seeds = 48 comparisons. Each comparison includes the three model branches. At the measured rate that is about 36 minutes of compute before validation. Add time for scoring, variation in node speed, and increases in sequence length. This projection assumes one contrast, similar clip lengths, the same step counts and no parameter grid. The benchmark runner itself only times the two-speaker workload. The four-speaker data and evaluation runner are still needed. Fitting on both available speakers leaves no unseen voice.

Run one comparison first and replace 45.45 seconds with the measured cluster time before scheduling the rest. Keep one process and reuse the feature cache. Set parallelism and completions to 1, match requests and limits, set a two-hour deadline for the initial sweep, save checkpoints to approved storage, and exit at completion. Avoid GPU nodes for CPU work. The observed namespace default of 100m CPU could throttle this job, so specify CPU explicitly. Use a CPU-only PyTorch image. Peak RSS does not cover all container memory, so inspect actual utilization before scaling.

For substantially larger extraction tasks, first benchmark batching on a representative shard. Only consider a single GPU if throughput warrants it and utilization stays above NRP's 40% target. Recheck [cluster policies](https://nrp.ai/documentation/userdocs/start/policies/), [batch Jobs](https://nrp.ai/documentation/userdocs/running/jobs/) and [CPU-only scheduling](https://nrp.ai/documentation/userdocs/running/cpu-only/) before deployment.

## Follow-up with compiled alignment

The earlier timing above used all 40 clips. The [optimized comparison](../Articulate_Progress/Autoencoder-pilot.md) measures both implementations on the same 24 training clips with 16 reserved for validation. The full small run averaged 46.2 s with the reference implementation and 5.7 s with batched, compiled alignment. The [timing record](../Articulate_Progress/Alignment-training-timing.json) includes both trials, and accuracy was identical for each pair. Use this new comparison for the small autoencoder. Short pilot timings also include CPU contention from other experiments.
