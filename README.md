# Blender² Computer

A Geometry Nodes CPU runs a tiny trained language model, emits four bytes and installs a button that edits a real mesh inside Blender.

[Watch the 39-second demo](dist/demo.mp4) · [Open the Blender file](dist/BlenderComputer-Slice1.blend) · [Inspect a live CPU run](dist/inspection.png)

[![The Blender² monitor running Cube / Grow with the emitted bytes and live mesh readouts visible](dist/preview.png)](dist/demo.mp4)

## Try it

Open **BlenderComputer-Slice1.blend** in [Blender 4.5.17 LTS](https://download.blender.org/release/Blender4.5/) with the saved UI. Keep Python auto-run off. No add-on is required.

1. Keep **B2_State** selected alone in Object Mode. Hover over the 3D View, press **F3**, search for **BC Click**, press Return and click **Sphere / Subdivide**.
2. **Arm BC Click again before every click.** Use F3 and Return if it is still highlighted. Click **Boot**. The CPU emits `1 3 5 6` and the generated control reads **Subdivide**.
3. Arm and click **Subdivide**. The icosphere changes from 42 vertices and 80 faces to 242 vertices and 240 faces. Try Undo or Save As.
4. Select **Sphere / Grow** and Boot again. This pairing was withheld during training. The third byte changes to `4`. Grow increases all three dimensions by 20% while retaining topology.

A bare click can deselect the carrier. Select **B2_State** again in the Outliner. Boot replaces the current inner model. The scene opens with a successful Cube / Grow boot already committed.

## See how the byte becomes a button

```text
Two prompt bits ──► CPU + firmware ──► 7 scores per token ──► 4 bytes
                          ▲                   │                  │
                          └── previous token ─┘                  ▼
Committed mesh ◄── native edit ◄── BC Click ◄── parsed shape + action
```

Use Blender’s scene selector to switch to **02 CPU inspection**. On **Step CPU**, open the modifier tab and set **Gas** to 84, 168, 252, 336 and 341. Each value runs the selected program from reset. Watch the output buffer fill before the final halt releases the preview. Return to **01 Modeler** for editing.

This first slice uses a 49-weight categorical model, two prompt factors, two primitives and one generated control slot. The host supplies the renderer and mesh operations. Training on three programs and testing the fourth measures a single compositional holdout.

[Machine and model](docs/machine.md) · [Rebuild and verify](docs/reproduce.md) · [Measurements and limits](docs/results.md) · [Viewport evidence](reports/gui)

The inspectable computer in [Two Figma](https://devpost.com/software/2-figma) by Leila Maleki, Eric Chen, Aum and Nathan Yan inspired the visible execution steps. Blender² supplies the physical monitor, camera projection, picking and edit engine. Tested on stock Blender **4.5.17 LTS**, build **2f5ec98689b8**, Apple Silicon.
