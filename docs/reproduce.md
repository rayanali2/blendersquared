# Reproduce the agent

## Bring a mesh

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
"$BLENDER" --factory-startup --offline-mode -Y dist/BlenderAgent.blend
bash accept.sh
python3 tests/run_gui.py
```

The final command needs a desktop and uses two separate Blender sessions with event simulation. Allow their windows to finish. To check just the isolated scene, use the following probe. The test script imports only bpy.

```sh
tmp=$(mktemp -d)
cp dist/BlenderAgent.blend "$tmp/"
"$BLENDER" -b --factory-startup --offline-mode -Y "$tmp/BlenderAgent.blend" --python-exit-code 1 -P tests/audit.py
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

To build with the existing weights use `bash run.sh build.py`. The [clean rebuild](../reports/rebuild.log) matched the recorded trajectories, exported weights and parity report byte for byte on the test machine. Other hosts may differ in floating-point training. Blender file serialization can also vary.

## Capture the display

```sh
bash run.sh agent_capture.py
python3 tests/run_gui.py --video
python3 tests/narrate.py dist/demo-silent.mp4
```

The capture script runs the native command and renders two stills without saving changes. FFmpeg with libx264 is required for encoding. The final command attaches the supplied synthetic voice track and English subtitles. [Shot list](../reports/video-cues.json)
