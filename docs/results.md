# Evidence and boundaries

Tested on Apple M5 with 24 GiB unified memory, arm64, macOS 26.6, stock Blender **4.5.17 LTS** build **2f5ec98689b8**. The released scene contains 71 node groups and 6,377 nodes. Tests explicitly invoked Python as a harness. The [isolated-file audit](../reports/isolated-studio.log) confirmed offline mode and disabled auto-run, checked 357 datablocks and exercised a complete repair without importing project code. It found no linked files, drivers, executable text, actions or bakes.

## Studio

The [saved modifier](../tests/studio_jobs.py) ran on the two supplied meshes and unseen layouts, including rotated and nonuniformly scaled five- and seven-sided prisms. Tests measured geometry independently of the monitor. The 16 jobs include ten edits, one clean result, four refusals and one budget failure.

| Goal | Measured outcome | Calls | VM instructions |
|---|---|---|---:|
| Tray | 40 vertices, 30 faces, five panels. Moving B +0.8 m changed width from 3.3227 to 4.1227 m | Inspect → Base → Sides → Ends → Accept | 240 |
| Channel | Two rails and a base, 24 vertices, 18 faces | Inspect → Base → Sides → Accept | 192 |
| Shelf | One base, 8 vertices, 6 faces | Inspect → Base → Accept | 144 |
| Mixed cleanup | 23 to 16 vertices and all 12 faces retained | Inspect → Prune → Weld → Accept | 192 |
| Clean meshes | Input face coordinates preserved | Inspect → Accept | 96 |
| Missing mesh, conflicting goals or unsupported verb | No result faces | No inference | 0 |
| Scope outside limits | No result faces | Refuse | 48 |
| Seam offset by 0.075 mm | No result faces after four ineffective welds | Inspect → Weld × 4 | 240 |

The near seam falls between the 0.05 mm weld radius and 0.1 mm uniqueness threshold. The model repeats an ineffective action until the interpreter aborts. This remains a recovery limitation. Two perfectly overlapping owners retained 28 distinct vertices after cleanup. The [panel tests](../reports/panels.log) cover 38 geometry and refusal checks, including a moved input and deliberate damage.

| Controller | Studio outcomes | Evidence |
|---|---:|---|
| Fixed tray or weld sequence | 10 / 16 | [Fixed](../reports/studio-fixed.json) |
| Measurement-based rules | 16 / 16 | [Rules](../reports/studio-rules.json) |
| Trained transformer | 16 / 16 | [Learned](../reports/studio-jobs.json) |

The harness replaces only the decision group in a disposable process. The fixed controller always builds all five panels for fitting and always attempts one weld for cleanup. It missed shelf and channel, three jobs with strays and the explicit no-op on clean meshes. The checks blocked the five incomplete or wrong products. Status, call and independent geometry assertions run on the same inputs. No benefit over rules was established.

[Policy tests](../reports/policy.log) matched 155 decisions and 1,705 logits to independent scalar math including one held-out mixed observation. [Grammar tests](../reports/requests.log) matched 61 supported and 125 rejected expressions before and after reopening. These synthetic tests assess different things. The model receives a goal token, never raw English. [Two additional shapes](../reports/shapes.log) generated 34 new tokens over four programs with 450 logits within 0.000001 of reference using synthetic weights.

The [Studio GUI run](../reports/studio-gui.json) entered five requests through simulated native input. The harness moved the mesh, switched views, applied the modifier and saved an isolated copy. [A second process](../reports/studio-gui-reopened.log) reopened the tray in [Edit Mode](../reports/studio-gui/editable.png). [Readout checks](../reports/still.log) compare the display to real evaluated meshes and tool calls.

## Reference repair

Images in this table show the earlier repair release. The new file reran these cases with the updated weights and six-token policy.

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

The [stage report](../reports/parity.json) contains 7,344 numerical comparisons across all 16 decisions in the five monitor runs, with maximum absolute difference 0.000005161 against independent scalar math, below 0.0001. All 16 action IDs matched. [43 independent geometry checks](../reports/eyes.log) cover units, limits, empty inputs, reorder, exact cutoffs and moved sites. The [standalone probe](../reports/probe.log) checked indexed reads of real observations. [Gate tests](../reports/gates.log) exhausted 131,072 input pairs and carry states. The scalar ROMs, traps and seven malformed opcode or handle combinations also passed.

## Cost

The [clean rebuild](../reports/rebuild.log) reproduced the exported weights, trajectory data, parity results and all three Studio controller reports byte for byte. The table uses [rebuild measurements](../reports/rebuild-studio-bench.json) in milliseconds. Each row uses three warmups and 20 forced dependency graph evaluations with mesh readback. The 95th percentile is sample 19 in ascending order. The monitor column includes generating the screen mesh. Viewport drawing and user input are excluded. Peak Blender process memory was 363,806,720 bytes including the test harness.

| Job | Monitor median / p95 | Result median / p95 |
|---|---:|---:|
| Shelf | 97.4 / 101.2 | 92.1 / 94.7 |
| Channel | 101.4 / 107.8 | 95.5 / 97.4 |
| Tray | 106.9 / 151.0 | 96.8 / 100.8 |
| Cleanup | 101.6 / 107.9 | 95.6 / 99.7 |
| Unsupported | 34.5 / 35.1 | 0.9 / 1.1 |

The [original file run](../reports/studio-bench.json) overlapped other work and was slower. Its tray monitor median was 171.1 ms and one channel result took over a second. These small samples are sensitive to load.

[Reference microbenchmarks](../reports/eyes.log) measured 0.118 ms median for summary and 0.325 ms for focused scan. [Rebuilt reference runs](../reports/rebuild-bench.json) with four warmups and 20 samples measured 19.3 ms for focused records and one policy call, and 96.3 ms for the tube loop. [GUI](../reports/reference-gui.json) and [reopen](../reports/reference-resume.json) tests on the shipped Studio file measured 76–260 ms for Run and 100–301 ms for successful Apply including event polling. They checked viewport input, working geometry, Undo, reapply, save, reopen and fixture hashes. The isolated audit changed source, target and candidate between preview and Apply. All three stale edits were blocked.

## What remains

The supported English is a short grammar for an explicit pair. Arbitrary object names, open-ended instructions, public model loading, multiple transformer layers and long plans remain future work. Studio uses ordinary Blender modifier Apply. Only the reference monitor has a separate commit-time stale check. A single carrier produces one editable mesh. There is no arbitrary scene mutation or destructive batch writeback. Inspect intentional overlaps, wires and seams on duplicates. [Machine and tolerances](machine.md)
