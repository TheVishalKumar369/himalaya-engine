# Visual 03A Benchmark Results

Measured performance comparison between Visual 02B (baseline) and Visual 03A (atmospheric rendering) on the Nepal Viewer.

## Hardware

| Component | Value |
|---|---|
| CPU | Intel i7-7700HQ (4C/8T, 2.80 GHz) |
| GPU | Intel HD Graphics 630 (KBL GT2, integrated) |
| Resolution | 1600x900 |
| OpenGL | 3.3 / GLSL 330 |
| OS | EndeavourOS (Arch Linux) |

## Methodology

- **Measurement:** 1000 frames measured after 120-frame warmup
- **Determinism:** Camera input and sun advancement frozen during measurement
- **Interleaving:** 3 rounds, each alternating 03A then 02B builds, to control for thermal state
- **Scene:** Preset 0 (Ghandruk Sunrise), 1600x900
- **Verification:** Raw frame timings exported to CSV; independently verified with Python (`scripts/verify_benchmark.py`)
- **Invariant:** All 12 runs confirmed min <= median <= P95 <= P99 <= max

## Results: Medium Quality

| Run | Version | Median (ms) | P95 (ms) | P99 (ms) | Min (ms) | Max (ms) | Stdev (ms) |
|-----|---------|-------------|----------|----------|----------|----------|------------|
| R1  | 03A     | 13.74       | 16.72    | 18.86    | 1.10     | 21.67    | 1.339      |
| R1  | 02B     | 13.71       | 13.88    | 14.70    | 12.63    | 17.44    | 0.367      |
| R2  | 03A     | 14.28       | 14.42    | 14.49    | 13.31    | 14.63    | 0.223      |
| R2  | 02B     | 13.71       | 13.86    | 13.94    | 12.69    | 14.52    | 0.245      |
| R3  | 03A     | 14.17       | 15.53    | 17.11    | 1.10     | 19.53    | 0.765      |
| R3  | 02B     | 12.81       | 14.84    | 16.51    | 1.10     | 19.56    | 0.806      |

**3-run average of medians:** 03A 14.06ms, 02B 13.41ms (delta +0.65ms, +4.8%)

## Results: High Quality

| Run | Version | Median (ms) | P95 (ms) | P99 (ms) | Min (ms) | Max (ms) | Stdev (ms) |
|-----|---------|-------------|----------|----------|----------|----------|------------|
| R1  | 03A     | 21.23       | 23.99    | 27.04    | 1.10     | 29.80    | 1.182      |
| R1  | 02B     | 21.50       | 21.68    | 22.67    | 19.63    | 24.38    | 0.321      |
| R2  | 03A     | 22.12       | 22.26    | 22.35    | 20.32    | 22.82    | 0.239      |
| R2  | 02B     | 21.49       | 21.64    | 21.75    | 19.74    | 24.17    | 0.266      |
| R3  | 03A     | 21.18       | 23.94    | 26.80    | 1.10     | 34.21    | 1.313      |
| R3  | 02B     | 21.78       | 24.32    | 26.86    | 1.10     | 35.97    | 1.696      |

**3-run average of medians:** 03A 21.51ms, 02B 21.59ms (delta -0.08ms, -0.4%)

## Observations

1. **Run-to-run variance is significant.** Standard deviation ranges from 0.22ms to 1.70ms across runs of the same version. Anomalous low min values (~1.1ms) in Rounds 1 and 3 suggest GPU clock state transitions during early measurement frames.

2. **Round 2 is the most stable** (lowest stdev for all 4 runs). In that round:
   - Medium: 03A 14.28ms vs 02B 13.71ms (+0.57ms, ~4.2%)
   - High: 03A 22.12ms vs 02B 21.49ms (+0.63ms, ~2.9%)

3. **At Medium quality, the 3-run average shows 03A approximately 0.65ms slower** (~4.8%). This is consistent across rounds but is within the range of run-to-run variance observed on this hardware.

4. **At High quality, the 3-run average shows no consistent difference** (21.51ms vs 21.59ms). Individual rounds favor different versions.

5. **P99 values are not meaningful for inter-version comparison.** The P99 spread within the same version (e.g., 02B High P99 ranges from 21.75ms to 26.86ms) exceeds any inter-version difference. P99 is dominated by system-level noise on this integrated GPU.

6. **Whether the Medium quality difference is a real shader cost or a systematic measurement artifact** (e.g., GPU frequency scaling behavior differing between builds) cannot be determined from this data alone. Additional measurements on discrete GPU hardware would help isolate the cause.

## What Changed in 03A

Visual 03A adds atmospheric rendering to the terrain shader:

- **CPU side** (`engine/rendering.blood`): Pre-computes `dawnFactor`, `scatterBase`, and `glowColor` uniforms from sun color and fog color each frame
- **Fragment shader** (`shaders/terrain/terrain.fs`): Adds elevation-dependent atmospheric haze blending using the three new uniforms
- **Sky** (`engine/rendering.blood`): `draw_mountain_sky()` replaces `draw_sky_gradient()` for render mode 0, using a tuned dawn-to-daylight palette

The CPU-side uniform computation is trivial (a few multiplies per frame). The fragment shader adds per-pixel haze calculations proportional to elevation and camera distance.

## Reproducing

```bash
# Run a single benchmark
./build/nepal_viewer --benchmark --quality medium --preset 0

# Run the full interleaved suite (builds both versions)
./scripts/run_interleaved_bench.sh

# Verify benchmark logs independently
python3 scripts/verify_benchmark.py bench/*.log
```

## Raw Data

Benchmark logs with full CSV frame timings are stored in `bench/`. Each log contains 1000 raw frame times between `CSV_START` and `CSV_END` markers, plus the engine's own computed statistics.
