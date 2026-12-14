# Author a reusable check

**Receiving a tool?** In stock Blender 4.5.17, use **File → Append**, enter the shared file, open **Object** and choose **Blender² • Check**. Select it and open **Modifiers**. Bind **A** and **B** to your collections. Match **Metres per unit** to the scene unit scale and set **Tolerance m** in metres. Leave the report object at the origin with identity transforms. Change an input to see the check update. The **Monitor** switch hides the readout. Conditional highlights stay visible. For colored overlays use Material Preview or Solid with Color set to Material.

The extension shares a Blender library containing a new scene, report carrier and node dependencies. Opening the library directly can produce a Blender library warning. The carrier starts unbound with **Needs review**. Append works without installing anything, starting a server or enabling Python scripts. Save your working scene normally after binding.

## Author setup

Build from the combined source with both runtime and authoring files. Use the [Scene Computer model setup](../scene_computer/README.md) with port 8097 or change **Local port** to match your existing server.

```sh
python3 tool_maker/package.py /tmp/blender_squared_tool_maker-0.1.0.zip
llama-server -m qwen.gguf -a blender-local --host 127.0.0.1 --port 8097 -c 8192 -np 1 --jinja --reasoning off --no-webui
```

1. In Preferences, use **Install from Disk** for the ZIP. Open the 3D View sidebar with **N → Blender² → Tool Maker**.
2. Describe the feature types, roles and tolerance. For example, “Highlight required mesh vertices in A with no railing curve endpoint in B within 100 mm.” Choose **Generate with local model**. The client sends the description and instruction schema over loopback. The UI waits during inference.
3. Inspect the operations and metres before binding. Validation checks program structure. The model can still misread your intent. Revise the description if needed.
4. Pick two flat, disjoint collections. Choose **Preview in Geometry Nodes**. A new report appears and the previous preview is hidden. Move a test object and check both expected outcomes. The source meshes stay intact.
5. Choose **Share Tool** and a new filename. Collection bindings are cleared for handoff. Share an unmodified generated graph, since Blender includes dependencies of any edits you make to its nodes. Send the slot roles and units to the recipient.

## Interpretation

Each collection needs 1–8 directly linked objects and up to 64 extracted features. Avoid nested collections, instancing and shared objects between slots. The author checks membership. Geometry Nodes cannot check every ownership violation after rebinding.

- **Overlap** compares world axis-aligned mesh boxes, including containment. Supply clearance meshes yourself. A rotated or concave shape can produce a false alarm. Identical bounds require review.
- **Nearest** tests each A site against B. Sites are mesh vertices or ends of open polygonal splines. Zero matches within tolerance fail and multiple matches or one tip shared by several sites require review. This checks proximity only. Exclude unrelated candidates from B. Use plain curves without bevel geometry.
- **Needs review** also covers missing or unsupported inputs. See the [result fields and numerical limits](ABI.md).

## Reproduce

Set `BLENDER` to the Blender executable. The two commands involving live generation need the local model. The ZIP test invokes the registered operators headlessly. It does not simulate human clicks.

```sh
python3 tool_maker/tests/author.py
python3 tool_maker/tests/author.py --live
python3 tool_maker/package.py /tmp/tool.zip
"$BLENDER" -b --factory-startup --offline-mode -Y --command extension validate /tmp/tool.zip
"$BLENDER" -b --factory-startup --offline-mode -Y --python-exit-code 1 --python tool_maker/tests/author_ui.py -- /tmp/tool.zip "$(mktemp -d)"
"$BLENDER" -b --factory-startup --offline-mode -Y --python-exit-code 1 --python tool_maker/tests/author_share.py -- "$(mktemp -d)"
```

The ZIP reuses the repository's GPL Scene Computer planner, assembler and graph builder. It contains no model, prompt history or sample scenes. Sample builders can opt into including trusted fixture dependencies with `share(obj, path, include_inputs=True)`. The extension always leaves this off.
