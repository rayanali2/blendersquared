# Evidence and boundaries

Tested on Apple M5 with 24 GiB unified memory, arm64, macOS 26.6, stock Blender **4.5.17 LTS** build **2f5ec98689b8**. The released scene contains 53 node groups and 5,021 nodes. Tests explicitly invoked Python as a harness. The [isolated-file audit](../reports/audit.log) confirmed offline mode and disabled auto-run, checked 257 datablocks and exercised a complete repair without importing project code. It found no linked files, drivers, executable text, actions or bakes.

## One request, five inputs

| Input | Measured evidence | Native calls | Result |
|---|---|---|---|
| [Historical tube](../reports/gui/tube-preview.png) | One branch edge, two marked points, 90 mm maximum offset | Inspect → Split → Snap → Weld → Accept | 1 island becomes 2, 10 vertices become 12 |
| [Synthetic gap](../reports/gui/gap-preview.png) | Two inset tips, 160 mm | Inspect → Snap → Accept | Both tips realign |
| [Fixed tube](../reports/gui/clean-preview.png) | No deviation, no duplicate points | Inspect → Accept | Clean, Apply blocked |
| [Synthetic detached face](../reports/gui/recovery-preview.png) | 120 mm, three islands | Inspect → Snap → Weld → Accept | Snap gives zero offset but duplicates remain. Weld restores two islands |
| [Overlapping reference](../reports/gui/ambiguous-preview.png) | Reference contains coincident vertices | Inspect → Refuse | Apply blocked |

The model proposed Accept on a **miswired face with unchanged vertex positions**. AG Verify found a mismatch and returned status 3. The input survived intact. This is a model miss and a successful veto. There is no operator for reconstructing arbitrary face connectivity. [Negative case and test construction](../tests/field.py)

## Independent field comparison

The [trial log](../reports/field.log) and [full results](../reports/field.json) include translations, rotation, permutation, relocated damage, an unrelated open triangle, unseen pentagonal profiles, an excessive offset, invalid coordinates and the miswired face. Python inspected the resulting vertex bijection and polygon cycles up to orientation. A successful outcome means a matching repair, correct no-op, appropriate refusal or the expected veto with original geometry preserved.

| Controller | Expected outcomes | Successful repairs |
|---|---:|---:|
| Single Snap baseline | 7 / 16 | 2 / 10 |
| Handwritten rules | 16 / 16 | 10 / 10 |
| Trained policy | 16 / 16 | 10 / 10 |

No advantage over rules was demonstrated. The learned controller also had two clean outcomes, three refusals and one blocked failure. No unintended changes were observed on the six non-repair cases. Only the original tube failure is historical. No external artist pilot was conducted.

## Does the model depend on the mesh?

Holding weights and the source fixed, the harness replaced measured RAM at the focused step. Tube → gap changed Split to Snap. Gap → clean changed Snap to Accept. Clean → tube changed Accept to Split. Tube → overlap changed Split to Refuse. Zeroing all output weights caused an illegal call and blocked the edit. Restoring the weights restored the original trace. [Interventions and faults](../reports/parity.log)

The [stage report](../reports/parity.json) contains 6,352 numerical comparisons across all 16 decisions in the five monitor runs, with maximum absolute difference 0.00001128 against independent scalar math, below 0.0001. All 16 action IDs matched. [43 independent geometry checks](../reports/eyes.log) cover units, limits, empty inputs, reorder, exact cutoffs and moved sites. The [standalone probe](../reports/probe.log) checked indexed reads of real observations. [Gate tests](../reports/gates.log) exhausted 131,072 input pairs and carry states. The scalar ROMs, traps and seven malformed opcode or handle combinations also passed.

## Cost

[Headless samples](../reports/bench.json) use four warmups and twenty forced evaluations per path. Times include the dependency graph and a result read. P95 uses observation 19 in sorted order. The [process peak](../reports/bench.log) was 333,463,552 bytes including Blender and instrumentation. These small samples are sensitive to other work on the machine.

| Path | Median ms | P95 ms |
|---|---:|---:|
| Historical quick summary | 0.118 | 0.226 |
| Historical focused scan | 0.325 | 0.506 |
| Focused records and one policy call | 18.741 | 19.927 |
| Full tube loop | 110.692 | 173.793 |
| Full gap loop | 113.104 | 298.834 |
| Full clean loop | 45.011 | 53.772 |
| Full recovery loop | 106.547 | 113.015 |
| Full refusal loop | 44.963 | 59.035 |

Observation timings are separate [geometry microbenchmarks](../reports/eyes.log) with five warmups and twenty changes to the object transform. The full loop excludes viewport presentation. In the [GUI session](../reports/gui.json) and [second process](../reports/resume.json), measured click-to-observed-change was 209–334 ms for Run and 238–385 ms for successful Apply, including the input queue and polling. The harness used simulated keyboard and viewport mouse events. It verified the 16 display values, working geometry, undo, reapply, save, reopen and all ten fixture hashes. The audit additionally changed the source, target and candidate between preview and Apply. All three were blocked.

## What remains

There is one fixed intent and one scoped mesh pair per run. The current policy does not parse free text, create fitted assemblies, run a batch handoff job or use a public language checkpoint. The tool set supports local junction splitting, vertex alignment and merging under a supplied reference. It cannot infer design intent from an unfamiliar mesh. Vertex distance is not a surface error bound. Use duplicates and inspect the result, particularly around intentional overlaps or seams. See [the machine contract](machine.md) for thresholds and non-geometric exclusions.
