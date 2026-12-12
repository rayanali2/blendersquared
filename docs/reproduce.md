# Reproduce Slice 2

Run from the repository root in a disposable copy. Verification writes reports and the inspector image. Rebuilding also replaces the scene and weights. Verify release hashes **before** running anything that writes output.

## Use the release

```sh
shasum -a 256 -c reports/SHA256SUMS
export BLENDER="/Applications/Blender.app/Contents/MacOS/Blender"
"$BLENDER" --version
"$BLENDER" --factory-startup --offline-mode -Y dist/BlenderComputer-Slice2.blend
```

Use the path to stock **4.5.17 LTS, build 2f5ec98689b8**. The interactive command has no Python entry point. The two embedded texts are a guide and assembly listing. [Click instructions](../README.md)

## Test the shipped graph

```sh
bash accept.sh
python3 tests/run_gui.py
```

The first command runs the numerical checks, isolation audit, hit tests, readouts, inspector, app tests and benchmark. The second needs a desktop. It opens isolated copies in two Blender processes with event simulation enabled, exercises the search tool and real presses, saves, reopens and edits. Leave those windows undisturbed. Explicit Python scripts are instrumentation. Auto-run remains off.

For the isolated-file audit alone, this probe imports only bpy and needs no other files beside the scene in the temporary directory.

```sh
tmp=$(mktemp -d)
cp dist/BlenderComputer-Slice2.blend "$tmp/isolated.blend"
"$BLENDER" -b --factory-startup --offline-mode -Y "$tmp/isolated.blend" --python-exit-code 1 -P tests/audit.py
```

## Train and rebuild

Tested with Python 3.12.4 and PyTorch 2.15.0 on CPU. Installing packages requires a package source. The Blender graph needs none of them at runtime.

```sh
python3.12 -m venv .venv
. .venv/bin/activate
python -m pip install torch==2.15.0 numpy==2.5.5
bash accept.sh --rebuild
shasum -a 256 weights.json
```

[Training](../learn.py) uses seed 439, a single thread, 600 AdamW updates, learning rate 0.016, weight decay 0.012 and full-batch teacher forcing. Each input uses four role-specific tokens plus BOS. The loss covers only the 14 program tokens. Inference feeds back its own choices. The bundled [checkpoint](../weights.json) has SHA-256 `d7a6e9d055063494c22512c03c24d0e17f5567f98c017eacf18e714c874d1d5c`. A [clean rebuild](../reports/rebuild.log) reproduced that hash and numerical report here. Floating point training can vary by platform. Blender saves may differ bytewise.

To recompile the exported checkpoint without retraining, run `bash run.sh build.py` and then `bash accept.sh`. The compiled node groups contain all runtime coefficients. The host files may be moved away after building.

## Recreate media

```sh
bash run.sh capture.py
python3 tests/run_gui.py --video
python3 tests/narrate.py dist/demo-silent.mp4
```

The movie requires FFmpeg with libx264. It combines real Blender captures held for readability, a 48-frame pullback and rings at the logged clicks. [Shot timing](../reports/video-cues.json) follows the UI tests. The final command muxes the supplied synthetic English voice track (Kokoro, af_heart) and [optional subtitles](../media/en.srt). The [studio still](../dist/hero.png) uses temporary lights and materials for the chassis. The [front view](../dist/preview.png) and [inspector](../dist/inspection.png) show the saved displays. [release.py](../release.py) normalizes local log paths, checks document links and writes the checksum manifest.
