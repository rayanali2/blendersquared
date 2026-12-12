# Reproduce the agent

## Studio with your own meshes

Use **Save As** to keep the original. In **02 Studio**, put two ordinary meshes in the scene. Use meters, keep the Agent Studio carrier at its original transform and assign the meshes to **Object A** and **Object B** in its modifier. They may be hidden in the viewport using the Outliner eye. Keep their collection enabled. The displayed colors follow socket order. Stay within 4,096 combined vertices, 4,096 faces and 16,384 corners and ±30 m of the carrier.

Type one [supported request](requests.md). Try changing **Clearance** from 0.12 to 0.20 or moving the rightmost object in X. The preview updates with the dependency graph. Inspect **View** in the modifier.

| View | Evaluated output |
|---|---|
| 0 | Monitor and readouts |
| 1 | Checked geometry or clean result. Refusal and failure leave only the carrier point |
| 2 | Five call rows. Use the Spreadsheet to inspect Phase, Delta, Unique, action, result and step |
| 3 | Input scope. Fitting ignores points outside faces |

Look for `ag_status` 1 before applying an edit. Status 2 refuses, 3 blocks and 4 indicates a clean input. `ag_reason` 1–4 explains grammar errors and 5 means missing faces or too many input vertices. Inspect `ag_steps` and `ag_call1` through `ag_call5`. A request rejected before inference has zero calls.

**Apply only in View 1 on a verified copy**. This replaces Agent Studio's monitor with a normal editable mesh. It leaves both sources alone. The panel index is `ag_part`. Cleanup returns a single mesh with `ag_asset` ownership values. Use Edit Mode or Separate by Loose Parts if appropriate. Reopen your original file to restore the live workflow.

## Reference repair with your own meshes

In the supplied file, put a **duplicate** of a small mesh and its reference in the same scene. Keep one Blender unit equal to one meter and apply scale. Select the duplicate and add a Geometry Nodes modifier using **AG Compare and Preview**. Assign the other object to **Reference**. Inspect the evaluated mesh in a Spreadsheet editor.

| View mode | Output |
|---|---|
| 0 | Original mesh with ag_hit point markers |
| 1 | Verified proposal or retained input |
| 2 | Five call rows, including pre-action measurements and results |
| 3 | Sixteen RAM words and bounds |
| 4 | Forty-two instructions of the diagnostic CPU with full registers |

The numeric status appears in ag_status. Inspect ag_call1 through ag_call5. Apply the modifier **only in mode 1**, on the duplicate, after checking status 1 and the preview. Applying a diagnostic mode would replace the mesh with the records. The monitor's own Apply button operates on B2_State and performs a stale check. The general modifier uses Blender's normal evaluated modifier workflow. The [audit](../reports/audit.log) applied a verified proposal to a duplicate and checked the original.

## Historical input

The archived [historical comparison](../provenance/tube-missing.difference.blend) was produced by the separate regression suite in stock **5.3.1**, build **6dba84d904e6**. It contains the evaluated old and fixed meshes and both Curve to Tube graphs. The original graphs were from [fd26937c](https://projects.blender.org/blender/blender-assets/commit/fd26937c79842726b843953d8293d34c148dc653) and [d14ab62a](https://projects.blender.org/blender/blender-assets/commit/d14ab62af57d0901f3fc80ed95b48e27bdcecde8), corresponding to [issue 160113](https://projects.blender.org/blender/blender/issues/160113) and [PR 84](https://projects.blender.org/blender/blender-assets/pulls/84). The original regression project recorded CC0 on both assets.

The two uncapped triangular profile splines share an edge in the older result. The new result preserves a 0.18-unit gap. [Extraction](../extract.py) copies world-space vertex coordinates and faces from the two evaluated meshes into [fixtures.json](../fixtures.json). The runtime repairs that output mesh. It does not patch the original generator. The old and fixed Blender graphs only require 5.3.1 when reproducing extraction.

```sh
"$BLENDER53" -b --factory-startup --offline-mode -Y provenance/tube-missing.difference.blend --python-exit-code 1 -P extract.py
```

## Run the release

Run commands from the repository root. Install stock **4.5.17 LTS** separately. Verify checksums before writing new results. Use a working copy for the suite.

```sh
export BLENDER="/Applications/Blender.app/Contents/MacOS/Blender"
shasum -a 256 -c reports/SHA256SUMS
"$BLENDER" --factory-startup --offline-mode -Y dist/BlenderAgent-Studio.blend
bash accept.sh
python3 tests/run_gui.py
python3 tests/film_studio.py
```

Each of the last two commands needs a desktop and uses two separate Blender sessions with event simulation. Allow their windows to finish. To check just the isolated scene, use the following probe. The test script imports only bpy.

```sh
tmp=$(mktemp -d)
cp dist/BlenderAgent-Studio.blend "$tmp/"
"$BLENDER" -b --factory-startup --offline-mode -Y "$tmp/BlenderAgent-Studio.blend" --python-exit-code 1 -P tests/audit.py
```

## Rebuild

Use Python 3.12.4 and the CPU training packages below. A fresh rebuild executes the teacher tools on four-sided profiles, trains the decoder, compiles the node graphs and runs all headless acceptance checks.

```sh
python3.12 -m venv .venv
. .venv/bin/activate
python -m pip install torch==2.15.0 numpy==2.5.5
bash accept.sh --rebuild
shasum -a 256 weights.json
```

To build with the existing weights use `bash run.sh build.py`. The [clean rebuild](../reports/rebuild.log) matched the recorded trajectories, exported weights, Studio jobs and parity report byte for byte on the test machine. Other hosts may differ in floating-point training. Blender file serialization can also vary.

## Capture the display

```sh
bash run.sh tests/still.py
python3 tests/film_studio.py --video
python3 tests/narrate.py dist/studio-silent.mp4
```

The first command compares readouts with evaluated geometry and renders the monitor. The film uses FFmpeg with libx264. The last command attaches the supplied synthetic narration and English subtitles. [Shot list](../reports/studio-gui-cues.json)

The earlier repair-only build is archived as `dist/BlenderAgent.blend`. Its older captures live in `reports/gui/`. For the new scene, see [the fresh GUI trace](../reports/reference-gui.json) and [reopen trace](../reports/reference-resume.json). The capture scripts write reports, so work from a copy.
