# Laptop runtime estimate

[Timing table](Architecture-sweep-timings.csv) · [Original training benchmark](../trajectory/COMPUTE.md)

This is a throughput test on the same 40 cached “puk” and “tuk” recordings. Both voices participated. These timings cannot rank models by their ability to handle new voices.

## What counts as a run

One configuration specifies an input size, the hidden layers, an activation and an optimizer. The four-dimensional output and mirrored decoder stay fixed.

- Inputs are 32 or 64 PCA scores or all 1,024 standardized WavLM values.
- The hidden layers are 16, 64, 128 → 64, 128 → 256 → 64, or 256 → 64. Each is tested with GELU and SwiGLU. The extra width-11 SwiGLU control approximately matches the parameter count of the width-16 GELU baseline at 32 inputs.
- Adam and AdamW use a learning rate of 0.001. AdamW uses weight decay of 0.01. The full grid has 3 × (5 × 2 + 1) × 2 = 66 configurations.
- A run starts with 500 shared reconstruction updates, then makes three copies for 500 further updates each. The copies train on reconstruction alone, ranking alone, or ranking plus 0.1 times reconstruction. One run therefore costs 2,000 optimizer updates. Five random seeds across all configurations imply 330 runs and 990 final branches.

## How to read the estimates

The short samples used one seed, 15 steps per phase on the Ryzen AI 9 HX 370 and 10 on the laptop RTX 5070 Ti. Both used PyTorch 2.11.0+cu128 and 16 triplets per ranking update. The GPU run synchronizes at phase boundaries and still uses CPU path selection. The CPU sample uses four parallel one-thread workers. Each CPU row is the time for that individual worker. Divide the sum of CPU seconds by four to estimate an evenly balanced queue. GPU rows run sequentially. Some CPU and GPU sampling overlapped, so treat small differences as timing noise.

For each device multiply the measured seconds by 500 divided by its sampled steps per phase. This estimates training with a resident process and cached features. Allow extra time for startup, task imbalance, laptop power and temperature, evaluation, and writing results. The combined-only column assumes the shared warm-up followed by just the combined branch. It is an alternative budget, not an additional cost.

The original 32-input deep SwiGLU trial produced infinite initial mean squared error. The timing retry divided every input representation by its own single global root mean square, preserving relative scale among coordinates. Use only training data to fit that scalar in an accuracy experiment. This change was confined to the timing harness. Finite short runs do not guarantee stability over 500 updates.
