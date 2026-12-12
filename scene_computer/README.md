# Blender² Scene Computer 0.4

Ask for changes to selected meshes in your own words. A local Qwen model proposes the work and chooses tools. Blender’s Geometry Nodes computer runs the geometry program and draws the before-and-after monitor. You check the targets and decide whether to apply it.

[Executed tests](EVALUATION.md) · [Contract and limits](docs/contract.md) · [Source and licenses](PROVENANCE.md) · [Original native application](../README.md)

## Install and try it

Use **Blender 4.5.17 LTS**. Put its executable on PATH or set the environment variable `BLENDER` to the executable. From the repository root run the following in a terminal. If you received a built ZIP, skip the two build commands.

```sh
cd scene_computer
bash run.sh build_bridge.py
python3 package_extension.py
bash local_model.sh
```

Leave the terminal open. On Apple silicon the launcher fetches llama.cpp and around 2.5 GB of model weights once and checks both hashes. Set `B2_RUNTIME` to reuse an existing cache. On other platforms supply compatible binaries and the [same model](PROVENANCE.md) yourself. Only Apple silicon was tested.

```sh
llama-server -m qwen.gguf -a blender-local --host 127.0.0.1 --port 8088 -c 8192 -np 1 --jinja --reasoning off --no-webui
```

1. In Blender open **Preferences → Add-ons → Install from Disk**. Install and enable `dist/blender_squared_bridge-0.4.0.zip`.
2. In Object Mode select one to four small meshes. Open the **N** sidebar in the 3D Viewport and choose **Blender²**. Use the default `blender-local` model and port 8088.
3. Enter a request and click **Run**. Try “Move Cube up 0.35 m” in a default file. With several meshes try “I need a 12 cm thick shelf matching the full footprint of the selection. Allow 30 cm of air between its underside and the tallest piece.”
4. Check the interpreted owners, preserved inputs, offsets and sizes. **Program and CPU** shows the accepted instructions, bindings, cycles and measured vertex counts. The latest calls also include failed attempts. Toggle **Show monitor** to inspect the wire preview in the scene.
5. Choose **Apply**, **Discard**, or enter a follow-up with **Update preview**. Use Undo after applying. A pending preview saved in this version can be replayed with **Restore preview** after reopening. Replay runs without a language server. To generate a new plan start the server again.

## What runs where

```text
Selected meshes → GN sensor → raw request + evidence → local Qwen
                                 ↑                        ↓
                       measured tool result ← VM ← checked effect plan
                                                ↓
                    world-space checks → preview → consent → replay → mesh
```

[The host](extension/planner.py) asks for typed steps, checks them against the selection, then asks the model which remaining action to take after each result. [The VM](build_bridge.py) can inspect, measure, transform, create, join and repair geometry. [The bridge](extension/bridge.py) compares the evaluated result against the approved constraints and rechecks the scene revision. Only an explicit Apply writes mesh data.

The model can still misinterpret a request. Read the proposal, especially on multi-object edits. Unsupported operations include destructive joins, bevel, modifier authoring, rotation and arbitrary scripting. This extension uses Python and local inference. The earlier native transformer is a separate research build.
