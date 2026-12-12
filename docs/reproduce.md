# Reproduce the build

Use stock [Blender 4.5.17 LTS](https://download.blender.org/release/Blender4.5/) and keep the saved UI. The scene is standalone. To try it without any project files, copy only the .blend to another folder and use the [click guide](../guide.txt).

Run these commands from the repository root. Set BLENDER to the executable on your machine. These examples use a macOS application bundle.

```sh
export BLENDER="/Applications/Blender.app/Contents/MacOS/Blender"
"$BLENDER" --factory-startup --offline-mode -Y dist/BlenderComputer-Slice1.blend
```

## Rebuild and test

Use a fresh checkout. Rebuilding replaces the scene and reports under dist and reports. Save personal edits elsewhere. The tested environment had Python 3.12, Bash and Blender's bundled Python. Training and generation use the standard library and bpy. FFmpeg is required only to regenerate the movie.

```sh
bash accept.sh --rebuild
BLENDER="$BLENDER" python3 tests/run_gui.py --video
bash run.sh capture.py
```

The headless suite takes the following path.

1. [learn.py](../learn.py) generates the training pairs, deterministic perceptron weights and held-out report.
2. [probe.py](../probe.py) records the Blender sockets. [verify.py](../verify.py) tests gates, memory, executable ROMs, traps and full native traces against the independent integer model.
3. [build.py](../build.py) writes the application, tool and inspector to the standalone scene. The file's initial cube is created by applying the actual Boot graph to an empty carrier.
4. [audit.py](../tests/audit.py) checks the saved file for dependencies and executes both actions. [hit_test.py](../tests/hit_test.py) checks button boundaries. [readouts.py](../tests/readouts.py) tests displayed values against the committed carrier.
5. [inspection.py](../tests/inspection.py) runs the diagnostic scene at multiple budgets, switches ROMs and captures a held-out halt. [app.py](../tests/app.py) tests all prompts, malformed inputs, changes to learned weights, edit limits and save/reopen. [bench.py](../tests/bench.py) times CPU runs.

To test the existing release without rebuilding the scene run `bash accept.sh`. It refreshes the corresponding reports and inspection render. The individual headless commands are listed in [accept.sh](../accept.sh).

## Capture

The GUI runner copies the file to a temporary folder, enables Blender's simulated event input and sends F3, text, Return and mouse events to Blender. It verifies actual source-mesh changes, saves the edited scene, then launches a second Blender process to reopen and edit again. Keep these windows visible and avoid manually changing them during capture. No click coordinates or scripts are needed to use the finished scene.

The movie is an edited sequence of Blender window captures. It holds individual changes for readability, adds rings at logged click coordinates and uses a 48-frame viewport pullback. The close-up of execution is a separate run in the inspector with the held-out prompt. The modeler then runs Boot itself. The last screen shows the surrounding Blender interface. The edit uses an offline synthetic voice track and optional English subtitles in [media](../media). Those files are solely for video production. The front image uses Workbench with the saved camera. The [alternate product photograph](../dist/hero.png) uses temporary Cycles studio lighting and metallic casing materials with the same evaluated screen.

## Dependencies and attribution

- Blender is a separate [GPL-licensed application](https://www.blender.org/about/license/). The file uses its built-in font and stock nodes. No Blender binaries, Python packages, external fonts or training assets are bundled.
- The source reuses the project’s own Blender² carrier, mesh commands, monitor, projection and picking modules from the original modeler at 0be1a52. They are included locally to allow an independent build.
- The video build invokes the locally installed [FFmpeg](https://ffmpeg.org/legal.html). No encoder binary ships here. The included narration was synthesized separately with [Kokoro](https://huggingface.co/hexgrad/Kokoro-82M), voice af_heart. The speech model is unrelated to the integer model executing in the scene.
- [Two Figma](https://devpost.com/software/2-figma) inspired the emphasis on inspecting a running machine. This project implements its own instruction set and runs inside Blender.

[Release checksums](../reports/SHA256SUMS) cover the delivered scene, media, weights and key test records. A fresh Blender save may serialize differently. Use the trace and mesh assertions for behavioral reproducibility.
