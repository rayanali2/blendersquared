# Blender² Scene Computer

Ask for an edit on selected meshes, check its measured effect on the Blender² monitor, then apply or discard it. A local Qwen model chooses actions. The Geometry Nodes computer runs them.

This optional extension builds separately from [the native application at the repository root](../README.md). [Test results and limitations](EVALUATION.md) · [Source and licenses](PROVENANCE.md)

## Try it

Use **Blender 4.5.17 LTS**. From the repository root, put the Blender executable on your PATH or set `BLENDER` to its absolute path. The first two commands after changing directories compile the node groups and bundle the extension.

```sh
cd scene_computer
bash run.sh build_bridge.py
python3 package_extension.py
bash local_model.sh
```

Leave the last command running in its own terminal. On Apple silicon it downloads and checks llama.cpp and about 2.5 GB of model weights on first use. Set `B2_RUNTIME` to reuse an existing cache. On other systems supply a compatible llama-server and the [same model](PROVENANCE.md) yourself. Only Apple silicon was tested here.

```sh
llama-server -m qwen.gguf -a blender-local --host 127.0.0.1 --port 8088 -c 8192 -np 1 --jinja --reasoning off --no-webui
```

1. In Blender, open **Preferences → Add-ons → Install from Disk**. Choose `dist/blender_squared_bridge-0.3.0.zip` and enable Blender² Scene Computer.
2. Start a new General file. In Object Mode, select only the default Cube. Open the 3D Viewport sidebar with **N** and choose **Blender²**.
3. Enter **Move Cube up 0.35 m** and click **Run**. Check that the preview says **+0.35** on world Z. Try **Scale Cube by 2** with **Update preview** to extend the pending program.
4. **Discard** leaves the inputs alone. **Apply** commits the evaluated mesh. Use Blender Undo to undo the commit. Save a pending preview and choose **Restore preview** after reopening to replay it with revision checks.

For a second example select two boxes with different heights. Try **Fit a 0.4 m thick cover flush on top of both selected objects, spanning their combined footprint.** The bottom of the cover should meet the higher top surface. Change that object's height and run again.

## How a request becomes a mesh

```text
selection → native measurements → request constraints → permitted actions
                                      ↑                       ↓
                             measured result ← GN VM ← local Qwen choice
                                      ↓
                         independent checks → monitor → Apply and replay
```

* [Intent](extension/intent.py) resolves a bounded English vocabulary against measured objects before inference. It fixes allowed owners, count, offsets, anchors and protected inputs. Leftmost and rightmost use world X bounds centres. Up is world +Z. Distances use metres, cm or mm.
* [Planner](extension/planner.py) asks the loopback model to pick an operation and a goal alias from the pending effects. It can inspect, refuse or propose completion. Numeric arguments come from measured geometry and the request. Repeating an allocation is legal when it serves a new goal. An unchanged observation and repeated call stop the turn.
* [Bridge](extension/bridge.py) sends typed instructions to the [node computer](build_bridge.py). It reads evaluated meshes and execution attributes after each call. Before accepting it checks world vertices, topology, ownership and goal-specific postconditions. Apply validates the scene revision and program digest, reruns the program and compares output to the reviewed preview before writing.
* [Panel](extension/__init__.py) shows the proposed changes and execution evidence. The extension runs Python for orchestration and commits. Language inference runs in llama.cpp. The modifier executes the geometry operations.

## Scope

Use one to four small meshes with faces. Each evaluated input is limited to 4,096 vertices, 4,096 faces and 16,384 corners. Edit plain local meshes. Objects with parents, modifiers, linked data, shape keys or other dependencies can be read-only. The preview holds up to 16 instructions across turns. Each turn allows up to ten model replies. Old preview formats need to be discarded and run again.

Supported forms include named and spatial moves, uniform scale, two offset copies, covers, cubes above anchors, loose-point cleanup, coincident-point weld and constrained matching against a reference. Some independent edits can share a request. See the [exact test sentences](tests/semantic_cases.py). Ambiguous phrasing can lead to refusal. Bevel, join and modifier authoring remain unsupported. Review the resolved change before applying.

Use a trusted local service. The model receives request text, selected object metadata, measurements and recent turns on loopback. Saved scenes may retain requests, history, traces and pending programs. Keep private scenes and raw reports out of version control.
