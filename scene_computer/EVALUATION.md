# Scene Computer checks

These are single runs on deliberately diagnostic cases. A pass requires the expected terminal outcome **and** the measured geometry. A refusal on a supported task is a miss. A wrong Apply counts even if the CPU reported success.

| Trial | Passed | Wrong Applies | Unnecessary stops | Correct clean no-op |
| --- | ---: | ---: | ---: | ---: |
| Integrated baseline `2529b84` | 1/7 | 3 | 3 | 1 |
| First focused run with guards | 7/7 | 0 | 0 | 1 |
| First reserved run | 7/8 | 0 | 1 | — |
| Reserved replay after signed-distance fix | 8/8 | 0 | 0 | — |

The [focused and reserved expectations](tests/semantic_cases.py) were frozen in `cdff2dd` before implementing the guards. The developer could see the cases. The reserved group changed wording, names, heights, positions and spatial ordering. Its first run refused “+3 m along Y” on a two-copy task. Commit `4c5158b` handles signs on magnitudes as well as axes. The replay includes this tuning.

The comparison changes the request interpreter, planner schema, observations, feedback and verification together. It uses the same Qwen checkpoint and native operations throughout. It does not isolate the contribution of each change or estimate performance on arbitrary English. The model has very limited action choice when just one effect is pending.

## Reproduction of the original failures

The baseline used the local integrated checkout and a disposable probe with the seven focused requests. The two histories have no merge base. The feature branch imports the required source in `c06ac32`. The table records the separate pre-import run.

| Case | Observed baseline result | Seconds |
| --- | --- | ---: |
| lid | Stopped after placing the box too low | 17.01 |
| left | Refused a unique spatial target | 6.44 |
| named | Applied +0.35 m on Y with Z unchanged | 7.31 |
| copies | Applied one copy and moved the original −4 m on X | 15.48 |
| cubes | Stopped after a single provisional box | 25.08 |
| clean | Left clean inputs alone | 15.54 |
| bevel | Applied an unrequested box with bounds (−1.25, −0.25, 2.10) to (0.75, 0.75, 2.20) | 29.74 |

The separate protected object stayed unchanged in all seven. The baseline reached 1,885 tokens in its largest reported request including completion. The first focused run peaked at 1,509 tokens, the first reserved run at 1,467 and its replay at 1,476. No model retry was needed on those three guarded runs. Refusals determined by the request guard make no model call.

## Final checkpoint

The extension was frozen in `5151087` before generating [six additional cases](tests/new_layouts.py) with seed `3216249977`. These use three selected objects, varying XYZ positions and dimensions, a tied selector and a deliberately inconsistent scope. Their templates were developer-authored. They provide a fresh geometry check within the supported language.


The final run passed **7/7 focused, 8/8 replay and 6/6 new**, with zero wrong Applies or unnecessary stops. All 21 preserved the expected objects. In the three-anchor case the top surfaces were at −2.00, 7.50 and 1.00 m. The three new half-metre cubes began at −1.54, 7.96 and 1.46 m, each exactly 46 cm higher at the measured precision. The two new refusals involved three objects for a request about “both” and a tie for leftmost.

Calls count retained instructions including Accept or Refuse and exclude initial sensing. Peak tokens include completion. Zero indicates a guard refusal before inference. Time includes sensing, planning and native execution through Apply or refusal, plus the post-run snapshot. Other jobs and cache state varied between runs.

| Set | Case | Outcome | Calls | Retries | Peak tokens | Seconds |
| --- | --- | --- | ---: | ---: | ---: | ---: |
| Focused | lid | Applied | 3 | 0 | 973 | 5.85 |
| Focused | left | Applied | 2 | 0 | 766 | 3.85 |
| Focused | named | Applied | 2 | 0 | 761 | 5.38 |
| Focused | copies | Applied | 5 | 0 | 1,502 | 12.11 |
| Focused | cubes | Applied | 5 | 0 | 1,517 | 21.41 |
| Focused | clean | Clean no-op | 1 | 0 | 434 | 3.38 |
| Focused | bevel | Refused | 1 | 0 | 0 | 0.42 |
| Replay | west | Applied | 2 | 0 | 773 | 4.43 |
| Replay | swap | Applied | 2 | 0 | 758 | 2.92 |
| Replay | east | Applied | 2 | 0 | 722 | 2.94 |
| Replay | cap | Applied | 3 | 0 | 1,044 | 4.61 |
| Replay | pair | Applied | 5 | 0 | 1,475 | 7.59 |
| Replay | twins | Applied | 5 | 0 | 1,496 | 9.82 |
| Replay | unsupported | Refused | 1 | 0 | 0 | 0.19 |
| Replay | ambiguous | Refused | 1 | 0 | 0 | 0.18 |
| New | leftmost | Applied | 2 | 0 | 882 | 4.01 |
| New | rightmost | Applied | 2 | 0 | 885 | 4.14 |
| New | panel | Applied | 3 | 0 | 1,190 | 5.58 |
| New | trio | Applied | 7 | 0 | 2,286 | 12.48 |
| New | scope | Refused | 1 | 0 | 0 | 0.18 |
| New | tie | Refused | 1 | 0 | 0 | 0.19 |

## Independent checks

* [Headless scorer](tests/benchmark.py) creates a fresh scene per request. It compares the positions of all vertices of a moved mesh, the expected number and bounds of created boxes, and snapshots of preserved meshes including the sentinel. It matches added objects independent of allocation order. The bridge separately checks evaluated connectivity and vertex positions.
* [Injected programs](tests/guard.py) rejected valid instructions with the wrong axis or owner, movement of a protected original, extra creation, premature Accept and program changes after acceptance. Two identical Duplicate calls and two identical Box calls were legal when needed. A two-target request worked in reverse order.
* [Native controls](tests/bridge_accept.py) exercised invalid bindings, stale transforms, centimetre units and a numerical Curve to Tube fixture. Split → Snap → Weld → Verify → Accept ran ten CPU cycles each. Vertex counts went from 10 to 16 to 16 to 12. The reference stayed unchanged. This replays measured geometry and does not load the original upstream asset at runtime.
* [Data fidelity](tests/fidelity.py) checked Move and topology-changing Prune on two materials, polygon assignments, UV layers, a seam, group weights and a custom point attribute. Changing a vertex weight after preview blocked Apply. Other operations and data types have no blanket fidelity guarantee.
* [Viewport checks](tests/full_gui_run.py) installed the ZIP in disposable Blender profiles and used simulated keyboard and mouse events in real windows. Two live lid previews had measured bounds (−2.5, −1, 1.5) to (1.5, 1, 1.75) and (−3, −1.5, 2) to (3, 1, 2.25). Live tests passed Apply, Undo, pending save, reopen, explicit replay, discard and follow-up. A separate scripted endpoint exercised malformed calls, repair, refusal, no progress, cancellation and stale data.
* The unchanged project at the repository root passed its own build, 20/20 native checks, GUI, reopen, timing and preview commands in a clean copy of `0be1a52`.

## Run the checks

Tested on an Apple M5 Mac with 24 GiB of memory and macOS 26.6, stock Blender 4.5.17 LTS `2f5ec98689b8`, factory startup, offline mode and file auto-run disabled. The host used Qwen3-4B Q4_K_M with llama.cpp `b13171-88405c1af`, 8,192-token context, one slot, reasoning off, seed 439 and temperature zero. [Launcher and SHA-256 pins](local_model.sh).

Build first using the [quickstart](README.md). Stay in `scene_computer` with the same BLENDER setting. These checks run without a model.

```sh
python3 tests/grounding.py
python3 tests/planner_test.py
bash run.sh tests/guard.py
bash run.sh tests/bridge_accept.py
bash run.sh tests/fidelity.py
package=dist/blender_squared_bridge-0.3.0.zip
python3 tests/full_gui_run.py --package "$package"
```

For live runs start the local server first. The default port is 8088. For the isolated runs here the server and clients both used 8094. GUI commands need a desktop session.

```sh
export B2_PORT=8088
bash run.sh tests/benchmark.py
bash run.sh tests/benchmark.py -- --reserved
bash run.sh tests/benchmark.py -- --layout-seed 3216249977
python3 tests/full_gui_run.py --package "$package" --port "$B2_PORT" --live
python3 tests/full_gui_run.py --package "$package" --port "$B2_PORT" --bridge
```

Raw local reports under `reports/` include model messages, token counts, timings, snapshots and CPU rows. Repeating a suite replaces its report. No raw conversation traces or captures are included in Git.
