# What ran

The saved release contains 66 node groups and 5,386 nodes. Tests used stock Blender 4.5.17 LTS, build 2f5ec98689b8 on Apple M5, 24 GiB unified memory, arm64, macOS 26.6. Blender ran with factory settings, online access disabled and script auto-execution disabled. The test harness explicitly invokes Python to send events, evaluate nodes and inspect results. Interactive use needs only the .blend.

## Why the bytes matter

**Change the feedback.** A diagnostic ROM forced a single first byte of 5 instead of 1, leaving the prompt and weights alone. The model predicted 6 instead of 5 at position four. The next thirteen predictions and all 143 logits agreed with the scalar reference within 0.000003. This intervention creates an invalid prefix for testing only. The production ROM generates every byte. [Trace and intervention](../reports/parity.log)

**Change the weights.** Zeroing all 144 query coefficients made attention uniform at a prefix of eight and changed the emitted program. Swapping output rows 8 and 9 exchanged the two actions on the same prompt and changed the actual edits. Zeroing all 132 output weights emitted fourteen zeros. Boot rejected that program and retained the current app. Each test restored the weights. [Installer tests](../reports/app.log)

**Change the geometry.** Blender received simulated F3, keyboard and viewport mouse events. The native tool applied the edits. With preset one, A grew from width 2 to 2.4 and B went from 42 vertices and 80 faces to 242 vertices and 240 faces. Preset two reversed the targets. The untouched object's geometry hash stayed fixed on each edit. A second process reopened the edited file and grew B from 2.4 to 2.88. [GUI events](../reports/gui.json) · [Reopen](../reports/resume.json) · [After reopening](../reports/gui/reopened-edited.png)

## Numerical checks

| Comparison | Result |
|---|---|
| [Training](../reports/training.json) | 14 examples × 14 targets, 196 correct. Two complete combinations excluded |
| [Reloaded PyTorch checkpoint](../reports/checkpoint.log) | 2,464 logits vs independent scalar implementation, max absolute error 0.00000303 |
| [Native numerical parity](../reports/parity.json) | 24,864 comparisons including all eleven logits at each of 224 generated positions. Max absolute error 0.000004585, tolerance 0.0001 |
| [Native attention](../reports/parity.log) | Both held-out paths at prefix lengths 5–18. Max probability error 0.000000146. Future weights zero |
| [VM](../reports/parity.log) | All 227 instructions and 16 registers on both holdouts. Correct RAM and squares ROMs. Five trap cases |
| [Installer](../reports/app.log) | 16 directed edits, 170 malformed cases, binding reordering, pending selection, over-budget guard and save/reopen |
| [Presentation](../reports/readouts.log) | 27 metrics over 25 states, [562 hit tests](../reports/hit-test.log) and [15 inspector runs](../reports/inspection.log) |
| [Isolation](../reports/audit.log) | 265 datablocks inspected. No linked dependencies, Python texts, drivers or bakes. Isolated Boot and both edits passed |

The stage checks cover input sums, RMS outputs, Q/K/V, scaled scores, probabilities, weighted values, residuals, ReLU activations and logits. The full-prefix comparisons include the same held-out logits again. The 24,864 figure counts numerical comparisons. The holdouts test recombination within a tiny closed domain. All four factors already appeared during training.

## Headless measurements

Each row uses 4 warmups followed by 20 measured runs. Times are milliseconds. P95 uses the nineteenth sorted observation. The small sample makes tail estimates noisy.

| Path | Median | P95 |
|---|---:|---:|
| RAM loop, 37 instructions | 13.782 | 17.078 |
| Squares, 21 instructions | 8.038 | 9.326 |
| 14-byte generation, 227 instructions | 170.368 | 296.890 |
| Generation with debug trace | 188.138 | 197.249 |
| Boot and copy installed mesh | 322.772 | 326.635 |
| Edit and copy mesh | 7.463 | 11.256 |

[CPU samples](../reports/bench.json) include depsgraph evaluation and output read. [App samples](../reports/app.log) include evaluation and mesh copying, excluding setup, UI and redraw. These are separate runs, so do not add the rows. [Peak resident memory](../reports/bench.log) was 376,143,872 bytes for the whole Blender benchmark process, including instrumentation. Model-only memory was not isolated.

## Boundaries

The four UI presets select from 16 combinations. This model has no text tokenizer or free-form generation. Both held-out programs pair cube with Grow and sphere with Subdivide, with opposite target IDs. The two additional presets demonstrate two cubes with subdivision and two spheres with growth. Geometry shares a 2,000-vertex and 4,000-face edit budget. Each click needs a new invocation. Repeated growth can eventually exceed the framing.

The compiler fixes one width-12 head, 18 input positions, seven projection banks and eleven output classes. It has no general public-checkpoint loader, multilayer execution or KV cache. The optional stories260K model was not ported or benchmarked. Its resource requirements cannot be inferred from these measurements. This small export uses floating point throughout.
