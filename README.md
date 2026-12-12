# Blender²

A miniature 3D modeler running on a monitor inside Blender. **Tier A1** means that Blender's own click-aware node tools commit edits to a real mesh. Geometry Nodes also project, shade and pick the model. The file works with Python auto-run disabled.

[Open the scene](dist/Blender2.blend) · [Watch the live-window demonstration](dist/demo.mp4) · [See the pixel renderer](dist/pixels.png) · [Review the tests](reports/test-results.json)

![Default monitor, rendered from the shipped scene](dist/preview.png)

## First extrusion

1. Open **dist/Blender2.blend** in [Blender 4.5.17 LTS](https://download.blender.org/release/Blender4.5/). Use the file's saved UI. On the build Mac you can double-click **Open Blender2.command**. Dismiss Quick Setup if Blender shows it.
2. Keep **B2_State** as the only selected outer object, in **Object Mode**. Put the pointer over the 3D View. Press **F3** (Fn + F3 on some Macs), type **B2 Click**, and press Return. Click the cube's top face once. It should turn orange, with white handles.
3. Press **F3**, then **Return** if B2 Click is still highlighted. Click **Extrude**. The statistics change from 8 vertices and 6 faces to 12 and 10. Repeat to extend the same cap.
4. Arm B2 Click again and use **Orbit >**. Only the inner camera turns. Drag with the middle mouse button in the outer viewport to see the monitor and stand from the side.
5. Use Blender's normal Undo and File → Save As. The edited mesh, current selection, move axis and camera settings travel with the file.

**Arm the tool before every click.** A bare click belongs to outer Blender and can deselect the carrier. Recover by selecting B2_State in the outer Outliner. Esc cancels a pending click. F3 search also exposes individual commands, including B2 Add Cube, B2 Extrude, B2 Select Object and B2 Select Face. The last two have an ID input in Adjust Last Operation. A short guide is embedded as START HERE.txt.

For the intended appearance use Solid shading, Flat lighting, Material color, overlays off. If the view is lost, use the outer camera (Numpad 0) or align to the top (Numpad 7) and frame the scene with Home. Keep the screen facing you. The display lies in XY with its front toward +Z. Hit testing is most precise straight on.

## Controls

| Control | Effect |
| --- | --- |
| Add Cube, Add Sphere, + Plane | Add a 2-unit cube, a radius-1 icosphere or a one-sided 2 × 2 quad. Assign a fresh ID and select the new object. |
| Click a surface | Pick the nearest front-facing face under the cursor and activate its owner. A miss preserves selection. |
| Mesh row | Activate that ID and clear face selection. The first eight live IDs appear in ascending order. |
| X, Y, Z and Move ± | Choose the axis in the header, then move the active object by 0.5. The orange underline marks the axis. |
| Rotate, Scale ± | Turn 15° around Z or multiply by 1.2 or its inverse around the active object's mean vertex position. |
| Extrude | Move one selected face outward by 0.6 along its normal. Keep the top selected. No face means no change. |
| Subdivide | Split all edges on the active object once and clear the face. A fresh cube becomes 26 vertices and 24 quads. |
| Duplicate | Copy the active mesh, including earlier topology edits, and offset it 2.4 along X. |
| Delete | Remove the whole active object, even with a face selected. Select another row or surface to continue. |
| Orbit, Tilt, Zoom | Change yaw by 15°, pitch by 10° (±80° limit) or camera distance by 1 (4 through 24). The target is the inner origin. |
| Reset | Restore one cube, X movement, original camera, selection and ID allocator. |

The face index is zero-based across the current model. It can change after topology edits. Object IDs survive edits and deletion gaps. Objects use a repeating 4 × 4 placement grid and can overlap. Zoom out to find new objects. Commands exceeding **16 objects, 2,000 model vertices or 4,000 faces** leave the previous state intact. Move and scale are discrete object transforms. There are no continuous drag gizmos or vertex and edge editing modes.

## Two renderers and export

Select B2_State and open its wrench tab. **Pixel Preview** switches from projected vector polygons to 136 × 100 triangle scan conversion. Nodes test pixel centers, interpolate reciprocal depth and keep one winner per covered cell. The grid and text stay vector. Picking still uses the analytic ray, so a boundary pixel can differ slightly. Above 400,000 candidate fragments the display falls back to vector rendering. See [pixel tests](reports/pixels.log).

For an ordinary mesh, duplicate B2_State with Shift + D, then right-click to cancel the offset. On the independent copy turn on **Model Only**, apply its Screen modifier, and isolate the copy or export selected objects. This removes the state point and bypasses UI and projection. The resulting mesh contains all inner objects as separate islands. Unlock the duplicate's transforms if needed. **Leave the original modifier unapplied.** Applying the normal display would bake the screen in place of the editable model.

## Reproduce

Tested on Apple M5 and macOS 26.6 with Blender **4.5.17 LTS**, build **2f5ec98689b8**. Other hosts and versions have not been tested. The generator checks that version. For the convenience commands, use system Python 3 and run from this repository. Set the BLENDER environment variable to the executable if it is outside the build workspace, /Applications/Blender.app and PATH. No pip packages are required. On Windows use python in place of python3.

| Command | Result |
| --- | --- |
| `python3 scripts/project.py build` | Rebuild dist/Blender2.blend from factory startup. This replaces that path. Save personal edits elsewhere. |
| `python3 scripts/project.py test` | Build a temporary copy, evaluate all 20 cases on both fresh and shipped files, then run stress and pixel tests. Does not save over dist. |
| `python3 scripts/project.py open` | Launch the scene with auto-run disabled. |
| `python3 scripts/project.py gui` | Run real foreground Blender windows with simulated mouse and keyboard input. Save an edited fixture, reopen, edit again and measure latency. Leave the windows alone during the run. |
| `python3 scripts/project.py gates` | Regenerate the API report and three feasibility fixtures. Requires a GUI. |
| `python3 scripts/project.py benchmark` | Time native command and projection evaluation over seven fixtures. |
| `python3 scripts/project.py preview` | Render both PNGs with Workbench. |
| `python3 scripts/project.py capture` | Capture GUI screenshots from the actual tools and cut them into a short demonstration. Requires a GUI and FFmpeg with libx264. |

The demonstration is an edited sequence of Blender window captures. It condenses repeated searches and holds individual edits for readability. The host view moves during the monitor reveal. No playback asset is read by the scene.

## Inspect the engine

Use a Geometry Nodes editor with B2_State active. Start at **B2_Display**, press Home to frame the graph and Tab to enter a selected group. For editing logic inspect the B2 Click asset in Tool mode. [Display graph](reports/B2_Display.png) · [Renderer](reports/B2_Render.png) · [Commands](reports/B2_ApplyCommand.png)

- **B2_Command_Read** separates a loose state vertex from the unprojected mesh. Point attributes hold owner IDs. A face attribute identifies the current selection. B2_Command_Write restores a single state point carrying active ID, count, next ID, axis, yaw, pitch and distance.
- **B2_Pointer** unprojects the host mouse using inverse projection and view matrices. **B2_Dispatch** maps monitor coordinates to buttons, rows or the inner ray. **B2_Pick** samples the original face index after backface filtering. The button renderer and decoder share [one layout](config/ui_layout.json).
- **B2_ApplyCommand** dispatches pure node operations. Topology edits isolate the owner and explicitly restore IDs before the budget check. The node tool replaces the original carrier with the accepted result. The display modifier never commits geometry.
- **B2_Render** computes an orbit basis, shades original faces, clips cyclic boundaries against five planes, projects them and builds triangle fans and strokes. Blender draws these polygons using depth based on reciprocal camera distance. This assumes convex faces. Thin biased wires can show slight overlaps at intersections, and nearly edge-on outer views can show separation between layers. Back faces, including the underside of a plane, are culled. **B2_Pixels** resolves triangle depth in nodes.
- **B2_UI** builds real text geometry from statistics before projection. The physical monitor, fixed labels and buttons are static meshes. No external font, image, second scene, custom shader code, runtime Python or add-on is required.

[Feasibility](reports/feasibility.md) · [Feature status](reports/feature-status.json) · [Audit](reports/runtime-audit.md) · [Background performance](reports/benchmark.md) · [GUI measurements](reports/gui-benchmark.json) · [Original brief](SPEC.md)

[Command IDs, attributes and projection conventions](reports/commands.md)
