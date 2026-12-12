# Native feasibility and acceptance

**Tier A1** on Blender 4.5.17 LTS, Apple Silicon, build 2f5ec98689b8. The workspace originally had no Blender executable. The Apple Silicon DMG was obtained from the [official 4.5 archive](https://download.blender.org/release/Blender4.5/) and verified with its SHA-256 manifest. Blender.app runs from the workspace, with no system installation or input bridge.

From the repository root, `python3 scripts/project.py gates` recreates the three gate fixtures. `python3 scripts/project.py gui` exercises the integrated file and reopens its edited copy. These use actual host windows for the pointer tests. See [API introspection](api.log) for tool flags, operator and socket identifiers.

| Gate | Result | Method and evidence |
| --- | --- | --- |
| 1 · Projection | Pass | [projection.blend](../tests/fixtures/projection.blend) flattens a rotated cube and stores integer proof = 9. Changing yaw to 0.75 moved vertex zero from (1, 1, 0) to (0.05005, 1.41333, 0). Reload gave identical output. [Log](gates.log) |
| 2 · Persistent edit | Pass | Invoked the native Step tool twice in an overridden 3D View context. The original vertex moved from X = 1 to 1.5 to 2. The integer counter survived reload at 2. [step.blend](../tests/fixtures/step.blend) · [Log](gates.log). Undo verified separately in the GUI. |
| 3 · Click dispatch | Pass | [buttons.blend](../tests/fixtures/buttons.blend) receives real native F3 tool invocation from the Blender event simulator. Two buttons, center target, four near-corner probes and an outside point matched the expected result. Local hits were within 0.004 units of their targets. [Log](gate3.log) |
| Full GUI | Pass | [GUI log](gui.log) and [reopen log](resume.log) show the menu, repeated invocation, face pick, transformations, extrusion, internal orbit, native undo, outside click, tilted perspective interaction, sphere, Z motion, plane, reset, save and fresh-process continuation. [Saved fixture](../tests/fixtures/gui-edit.blend) |
| Physical human input | Unverified | The GUI harness feeds mouse and keyboard events into Blender's own window queue. It does not replace or register a tool, inject hit results, change the model or compute projection. A person did not manually operate the test sequence. |

## How the click works

The 4.5.17 API uses is_tool, is_mode_object, is_type_mesh and use_wait_for_click. B2 Click is an asset in the local file. F3 invokes it once per edit. Mouse Position supplies region-relative X/Y and region dimensions. Viewport Transform supplies the projection and model-view matrices. Two points at clip-space Z of −1 and 0.5 are transformed through the inverse product with homogeneous division. The local ray must point toward the screen and reach Z = 0 at a nonnegative parameter. Backside and nearly parallel rays are rejected.

The dispatch group recognizes 22 controls from the same rectangles used by the interface, eight row bounds and the viewport. It ignores misses. The integrated harness verified all button centers and four inset corners per rectangle, with face and row hits and outside misses in addition. For angled outer views the body of the buttons sits slightly above the hit plane. Choose the center of a control or return to the front for precision.

## Evidence and timing

[Initial viewport](open.png) · [Add](add.png) · [Face selection](pick.png) · [Extrusion](extrude.png) · [Inner orbit](orbit.png) · [Outer reveal](reveal.png) · [Reopened and extruded again](reopened.png).

The [GUI sample](gui-benchmark.json) measures a native Orbit click in a tilted view from mouse event submission through a changed carrier and evaluated display. It includes event queue and polling time and excludes F3 search, aiming and the final monitor refresh. The [background benchmark](benchmark.md) measures command and projection graphs separately, with raw measurements in [benchmark.log](benchmark.log). A short [demonstration](../dist/demo.mp4) uses real GUI stills with edited timing, as recorded in [capture.log](capture.log).
