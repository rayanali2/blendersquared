# Authoring loop and frozen trials

Base 8853e4b on draft #4 integrates #3, #5 and #6. Main contains #1 and #2. A recorded local request for a door swing warning with 1 cm tolerance yielded bounds, bounds, overlap, if_fail, highlight, report. The dispatch ROM emits the first three tokens. The predicate enables the report ROM and evaluated status went from 1 at x=3.5 to 0 at 4.5. The old schema requires two flat disjoint collections, homogeneous types, fixed extraction and predicate positions, a single distance and report output. It caps each input at eight objects and 64 sites. The author sent text only, discarded previous intent, and the exporter assumed two bindings and a monitor.

Author selects collections. Send evaluated bounds, counts, units and typed operations to the loopback model. Retain v1 reports. For geometry, v2 starts with A mesh data and folds an ordered list of bounds, translation or duplicate-and-translate operations over it, returning a separate mesh. Vector controls use metres. Save the request, program, preview measurements and feedback for each revision. Return a question or a named capability gap before compiling uncertain requests. Register each operation with a unique numeric ID, argument type, mesh input and output, native lowering, malformed-argument tests and an independent geometry oracle. The portable deliverable carries only the compiled program and controls.

## Decisions and experiments

* Reuse [Blender Geometry Nodes](https://docs.blender.org/manual/en/latest/modeling/geometry_nodes/index.html) and [bpy](https://docs.blender.org/api/current/bpy.types.Depsgraph.html) under [Blender GPL](https://www.blender.org/about/license/). Compare real evaluated vertex sets before and after rebinding. Use bpy for observation. Host-only editing would require a recipient runtime.
* Reuse [Scene Computer](../scene_computer/extension/bridge.py) and its [planner](../scene_computer/extension/planner.py) under GPL-3.0-or-later, with [llama.cpp schema constraints](https://github.com/ggml-org/llama.cpp/blob/master/grammars/README.md) under [MIT](https://github.com/ggml-org/llama.cpp/blob/master/LICENSE). Compare six frozen decisions on two layouts. The host bridge assumes edit transactions so use the planner transport and native CPU directly.
* [NodeToPython](https://github.com/BrendanParmer/NodeToPython) (GPL-3.0) converts existing graphs into add-ons. Defer unless a round trip of a ROM and modifier preserves controls and evaluated vertices more reliably than Blender library export. Stock bounds and transform nodes avoid external asset dependencies.

## Ranked queue on codex/composable-tools into codex/tool-maker-integration

1. After freezing tests/frozen.json, compile a translated envelope through the CPU. Assert all eight corners in both layouts and reject bad instructions.
2. After 1, connect selected evidence, local planning and measured revisions. Score the frozen requests including refusal and clarification, and require a changed operation sequence on revision.
3. After 2, verify packaged UI, Undo, save, clean offline append and rebind. Run check.sh and record failures and reproduction in the handoff.

## Try the extension

Use Blender 4.5.17 and install the ZIP built by `python3 tool_maker/package.py`. See [model provenance](../scene_computer/PROVENANCE.md) and [author setup](AUTHOR.md). Pick a flat collection A with 1–8 mesh objects. Add B for checks. In the Blender² sidebar type a request, generate, inspect the operations and preview. Reply or revise passes the current measured output and previous program to the local model. A question can be answered in the same field. Share Tool exports a library stripped of the author scene. Append Object → Blender² • Check, leave it at the origin, and bind A in Modifiers. Mesh steps expose XYZ offsets in metres. Use Metres per unit to match the recipient scene. Save the author scene to retain local history including unanswered questions and named unsupported operations in `scene.tm_author.history`.

The version 2 program has input A and one to four steps. The host converts literal metric lengths into control choices, constrains recognized world directions and asks the model to compose operations. The author UI currently handles one axis per movement. A revision can extend the prior stream or rebuild it. The model sees the measured scene at routing time. The host provides the validated choice set and compiles the steps. Each CPU token enables its corresponding Geometry Nodes operation. The result mesh exposes tm_token_0 and following attributes in the Spreadsheet. [Realize Instances before Bounding Box](https://docs.blender.org/manual/en/3.0/modeling/geometry_nodes/geometry/bounding_box.html) gives one envelope for the collection. Each duplicate doubles the current stream. New operations require a signature in contract.MESH_OPS, a planner choice, native lowering in runtime.mesh_tool, a trace assertion and a geometry fixture. The backend-neutral program currently targets Geometry Nodes only.

## Reproduce

Start the pinned local model from the directory containing its weights and llama.cpp executable. In another terminal run the remaining commands from the checkout. Use a desktop session for the installed extension tests.

```sh
./llama-b13171/llama-server -m qwen.gguf -a blender-local --host 127.0.0.1 --port 18097 -c 8192 -np 1 --jinja --reasoning off --no-webui
export BLENDER=/Applications/Blender.app/Contents/MacOS/Blender
bash tool_maker/tests/check.sh
bash tool_maker/tests/accept_mesh.sh
```

Set Local port to 18097 for manual use with this command. The model is Qwen3-4B Q4_K_M (Apache-2.0). The harness uses a disposable Blender profile, turns off script auto-run and exercises the installed operators. It logs model proposals, verifies both input layouts, saves an editable author scene and exports an unbound library. Separate processes reopen and move the source, append the portable graph and edit its displacement. The replay and append scripts run with no extension or model dependency.

## Failure record

The initial combined schema passed one of twelve trials. Intent errors included guessed movements, a Y/Z mixup, losing a prior operation and emitting a substitute for UV unwrap. A second classifier overused refusal. The final approach separates model intent from program construction, grounds distances in user units, and asks about output count for single-axis revisions. An early oracle counted the monitor as a warning overlay. Disabling the monitor during the assertion isolates the evidence mesh. A separate clarification test found that a model-generated question had been classified as a capability gap. The UI now routes a question ending in a question mark to the reply path. This heuristic can misclassify mixed answers. These are tuned regressions. See tests/frozen.json and tests/reply.py for the literal requests.
