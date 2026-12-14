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
