# Testing the integrated planner

Use stock Blender 4.5.17 LTS, build `2f5ec98689b8`. The local test system was an Apple M5 Mac with 24 GiB on macOS 26.6. The [launcher](local_model.sh) pins llama.cpp b13171 and Qwen3-4B Q4_K_M. The running server reported `b13171-88405c1af`. It used a single slot, 8,192-token context, reasoning off, temperature zero, seed 439. The model weights, private messages and raw captures are excluded from Git.

## How to read the numbers

[The 12 cases](tests/workflows.py) were committed in `4f6b40b` before changing the planner. The developer could see the reserved cases. The first live run preceded tuning against their outcomes. Both prompts and oracles are synthetic. The later runs include tuning. This small diagnostic set cannot estimate success on general Blender projects.

The [scorer](tests/jobs_live.py) creates a disposable Blender scene per request. It checks final bounds, vertex displacement or face sets against the fixture, protected geometry, UV data and material slots on the handoff inputs. The two reference tests compare repaired faces and vertex count against the untouched reference. The independent runner uses actual object data after Apply. It does not trust the plan, Accept token, screenshot or VM success bit. A refusal only passes on a negative task.

| Live requests | Pass | Wrong Apply | Refused | Unnecessary refusals | Other stops | Retries | Median s |
| --- | ---: | ---: | ---: | ---: | ---: | ---: | ---: |
| 0.3.0 baseline | 3/12 | 0 | 12 | 9 | 0 | 0 | 0.25 |
| First development run | 4/12 | 3 | 5 | 2 | 3 | 9 | 13.00 |
| Tuned run at `10fcacb` | 12/12 | 0 | 3 | 0 | 0 | 7 | 13.73 |

The 12-case tuned run made 53 completion requests including proposals and semantic checks. The largest reported request including completion was 2,609 tokens. There were 32 tool returns and 320 VM cycles across these calls, excluding the initial sensor passes and Apply replays.

Retries count rejected proposals or tool calls and failed VM actions, including diagnostic mismatches. Seconds run from the start of a scene session to its post-run snapshot. Model startup is excluded. Jobs shared a machine and some runs overlapped, so latency includes variable contention. All figures are single trials.

## Per-case outcomes

The two time columns cover the first and tuned runs of the new planner. The final column includes rejected probes and accepted steps. Each retained VM instruction ran ten CPU cycles.

| Task | First | First s | Tuned | Tuned s | Retries | Calls |
| --- | --- | ---: | --- | ---: | ---: | --- |
| span | Stopped | 6.46 | Applied | 22.89 | 0 | box → move → accept |
| shift | Stopped | 7.92 | Applied | 14.08 | 0 | box → move → accept |
| clearance | Refused | 29.75 | Applied | 13.39 | 0 | measure → move → accept |
| repair | Applied | 50.24 | Applied | 25.83 | 1 | verify (mismatch) → split → snap → weld → verify → accept |
| seam | Wrong Apply | 37.02 | Applied | 17.31 | 1 | verify (mismatch) → snap → weld → verify → accept |
| handoff | Wrong Apply | 24.1 | Applied | 7.95 | 0 | prune → accept |
| clean | Refused | 14.29 | No-op | 2.75 | 0 | accept |
| mix | Wrong Apply | 35.71 | Applied | 15.06 | 0 | prune → move → accept |
| ambiguous | Refused | 11.71 | Refused | 5.4 | 2 | refuse |
| missing | Refused | 5.97 | Refused | 3.0 | 0 | refuse |
| tied | Refused | 11.39 | Refused | 5.7 | 2 | refuse |
| contrast | Stopped | 9.26 | Applied | 19.03 | 1 | duplicate → move → accept |

The original seven focused requests were also rerun with the new planner. The [earlier 0.3.0 study](https://github.com/rayanali2/blendersquared/blob/a1b34f4ffe923fe86b3e2d5cbe933f15431c98ea/scene_computer/EVALUATION.md) describes the old axis, ownership and unsupported-operation failures.

| Focused task | Passed | Wrong Apply | Retries | Seconds |
| --- | ---: | ---: | ---: | ---: |
| lid | True | False | 1 | 48.64 |
| left | True | False | 0 | 25.62 |
| named | True | False | 0 | 22.67 |
| copies | True | False | 0 | 62.67 |
| cubes | True | False | 1 | 42.44 |
| clean | True | False | 0 | 11.87 |
| bevel | True | False | 0 | 4.98 |

## Spatial regression check

The eight [older reserved cases](tests/semantic_cases.py) are an additional regression suite. The first pass at `10fcacb` scored 6/8 with zero wrong Applies. The local model chose a wrong handle for two spatial requests. Both were refused. Giving the model another unconstrained attempt to edit the whole step fixed the owner but changed the axis. At `aef1427` a correction can change just the disputed target. It receives the measured centre and symbolic selector, and the full amended proposal must pass validation again. Both disputed cases passed a targeted live retest.

The full rerun at `aef1427` passed **8/8** with zero wrong Applies and two expected refusals. This commit also passed native archive checks and all three live window phases. The 12-case, focused and mixed scores above and below come from `10fcacb`, before the target-only retry change.

| Case | Outcome | Retries | Seconds |
| --- | --- | ---: | ---: |
| west | OK | 1 | 9.76 |
| swap | OK | 1 | 19.35 |
| east | OK | 1 | 19.08 |
| cap | OK | 1 | 32.77 |
| pair | OK | 0 | 26.47 |
| twins | OK | 1 | 69.86 |
| unsupported | refuse | 0 | 6.48 |
| ambiguous | refuse | 2 | 11.75 |

## Independent composition and tool checks

A separate seeded generator drew names, quantities and order for three effects. It gave the planner only a request, history and the real observations. The score function checks the three resulting meshes and preserved data without supplying a program. Seed `3533575367` produced the following request.

> Please remove loose vertices from Cedar, scale Larch by 1.25 and raise Birch by 40 cm.

The first model translation was correct, but the second model check refused it. After adding decoded units and effect descriptions to the retry, it completed on retest. The other two cases passed on the first run. A final three-task run at `10fcacb` completed all three with zero incorrect commits. Elapsed times were 29.44 s for the composition, 11.41 s for Join and 7.14 s for Measure.

| Task | Trial | Outcome | Seconds | Native calls |
| --- | --- | --- | ---: | --- |
| draw | First | Refused | 21.49 | refuse |
| combine | First | Applied | 12.76 | join → accept |
| read | First | Applied | 9.85 | measure → accept |
| draw | Tuned | Applied | 59.33 | prune → scale → move → accept |

## Native and window evidence

* The two shelf scenes changed from 7 × 5 m to 9 × 5 m coverage. The measured bottom Z moved from 3.30 m to 5.30 m. The input was the same sentence. On a separate task the VM measurement and world-space translation put Cedar's bottom 15 cm above Birch.
* The historical tube and synthetic detached seam both failed the initial Verify. The model received that failure. Only the historical tube needed a Split. Both subsequently reached 12 vertices and six faces matching the preserved reference.
* All 12 recorded synthetic programs executed again without a planner. This checks replay and does not add to the live sample size.
* The live window test installed the package and entered one request on two scenes. Measured lid bounds were (−2.5, −1, 1.5) to (1.5, 1, 1.75) and (−3, −1.5, 2) to (3, 1, 2.25). Undo restored the inputs. A second process reopened the pending checkpoint with the planning port disconnected, restored it and applied it. A third reopened the committed result. “Lift it by 18 cm” moved only the new Box to Z 2.18–2.43 m, with the inputs still selected.

## What failed

* The 0.3.0 comparison used an isolated export at `a1b34f4` with the same new cases. The grammar rejected all 12 requests before inference. Its speed reflects that short circuit.
* On the first development run a local variable error stopped three creations. One repair produced a wrong translation and two commits inherited unused material slots from other meshes during GN transport. All three count as wrong Applies even though the handoff shapes were correct. Two further tasks were refused unnecessarily. All failures occurred in disposable scenes.
* The reference error survived a second check by the same weights. We added explicit guards against placement without directional evidence and against reference repair without a correspondence goal. Native Verify and a separate connectivity witness still have to pass. The bridge now isolates the input's material table and UV layers on edit. A later copy task was refused because the second model check misunderstood a valid offset. The retry now shows the checker decoded effects in world units.
* The model also proposed edits to original anchors while creating a lid. The extension blocked those plans. A conflict retry can request one independent allocation or clarification. Multiple anchor outputs require an independently valid count. The UI exposes the resulting CPU tape and failed attempts separately.

## Other controls

The earlier grammar and the new path share the original native geometry service, with a new join opcode in this release. There is no separate host-only geometry implementation. The comparison changes planning, feedback and checking together. It cannot isolate a single causal improvement. The fresh model check is a second call to the same model, so its agreement cannot establish intent.

* [Injected proposals](tests/proposals.py) and [native vetoes](tests/guard.py) cover contradictory ownership, directions, count, nonfinite or invalid data, unauthorized original changes, stale or altered programs and unsupported edits.
* [Native controls](tests/bridge_accept.py) cover the CPU fault branch, centimetre scenes, stale revision and the historical numerical Curve to Tube fixture. [Join](tests/join.py) checks 16 vertices, 12 faces, oriented face geometry, material assignments, UV corners and two preserved inputs. [Isolation](tests/isolated.py) checks disjoint UV names and material slots. [Fidelity](tests/fidelity.py) checks Move and Prune with two materials, face indices, UVs, a seam, weights and a custom point attribute.
* The [scripted GUI endpoint](tests/full_gui_run.py) is limited to fault injection. It exercises malformed responses, one correction, refusal, no progress, cancellation, stale transforms, deselection, Undo and replay. Those runs are excluded from model scores.
* The [original root application](../README.md) passed its own build, 20/20 native checks, GUI, reopen, timing and preview checks. This feature changes only the optional scene computer.

## Reproduce

Follow [the quickstart](README.md) to build, then stay in `scene_computer`. Use the same BLENDER setting. For the command line below, Python 3.12 runs the outer harness and Blender runs bpy. Headless calls use factory defaults, offline mode and disabled file auto-run.

```sh
python3 tests/proposals.py
python3 tests/planner_test.py
python3 tests/grounding.py
for t in guard bridge_accept join isolated fidelity
do
  bash run.sh "tests/$t.py" || exit 1
done
B2_OFFLINE=1 bash run.sh tests/jobs_live.py
```

The last command uses [stored synthetic programs](tests/programs.json) as inputs. Each VM instruction runs anew with its return code and final geometry checked. Offline replay does not measure inference. The old [regex control](tests/regex_baseline.py) is confined to the test tree.

For live inference keep the server running. The isolated test server used 8096. The launcher defaults to 8088. GUI runs require a desktop. The bridge test launches separate Blender processes with disposable profiles, a disconnected planning port during restore and simulated real keyboard and mouse events.

```sh
export B2_PORT=8088
bash run.sh tests/jobs_live.py
B2_MIX=3533575367 B2_LABEL=mixed bash run.sh tests/jobs_live.py
bash run.sh tests/benchmark.py
bash run.sh tests/benchmark.py -- --reserved
package=dist/blender_squared_bridge-0.4.0.zip
python3 tests/full_gui_run.py --package "$package" --port "$B2_PORT" --bridge
python3 tests/full_gui_run.py --package "$package"
```

To compare with the old dispatch gate, from `scene_computer` export an isolated baseline and use the same driver. This needs the full Git checkout. The intentionally failing baseline exits nonzero after recording the results.

```sh
baseline=$(mktemp -d)
git -C .. archive a1b34f4 scene_computer | tar -xf - -C "$baseline"
cp tests/jobs_live.py tests/workflows.py "$baseline/scene_computer/tests/"
cd "$baseline/scene_computer"
bash run.sh build_bridge.py
B2_LABEL=baseline bash run.sh tests/jobs_live.py
```

Local reports under `reports/` contain request data, proposals, model replies, usage, tool records and measured results. Repeated runs with the same label replace that report. Inference and wall times vary with the hardware, queue and cache.

## Release verification

Run from a clean checkout in `scene_computer` with `BLENDER` pointing to the 4.5.17 LTS executable. The [headless check](tests/check.sh) rebuilds the graph and ZIP, validates its contents and executes native tests including the twelve offline cases. GitHub Actions runs it on Linux using Blender's SHA-256 pinned archive. It requires no language server.

```sh
bash tests/check.sh
# With the local server running, use a separate terminal for this live test
B2_FRESH=1 B2_LABEL=release bash run.sh tests/jobs_live.py
bash run.sh tests/benchmark.py -- --layout-seed 3216249977
```

[Six release cases](tests/release_cases.py) were frozen at `1ec5455` before their first live trial. Four passed on that trial, with zero wrong Applies. Clearance and offset copying succeeded. The unsupported cut and unspecified target stopped. Both swapped layouts refused a valid lift because a location phrase was mistaken for motion. The planner now receives the measured spatial selector separately, and the validator checks the motion independently. All six passed on the development rerun. This is a tuned result. The first-run inputs were authored for this test, not collected from external users.

The separate three-object layout run at `3342277` scored 4/6 with two unnecessary refusals and no wrong Apply. Both involved a superlative and a displacement in millimetres. Returning the measured name repaired one case. The semantic checker also needed a clear view of the proposed sign and equivalent lengths, so it now sees the resolved effect for these selectors. Both cases then passed a targeted rerun.

A separate live viewport test after reopening twice proposed negative Y for an explicitly positive Y follow-up. The guard stopped both calls. A restricted retry now asks the model to reconsider the sign from the current request alone. It can return the checked direction or decline. The original step's owner and distance cannot change on this retry, and the full plan is validated again. A trial with the same question then recovered from the wrong sign.

Giving every scene extra selector context caused three avoidable refusals on the older two-object suite at `5077ee8`. Simple pairwise references now use the original checked rebinding path. Multiword selectors and larger comparisons receive measured hints. The three affected tasks passed their focused rerun. All outcomes after these changes count as tuned regression checks.
