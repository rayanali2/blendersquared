# Blender² Agent

A small transformer running in Geometry Nodes compares a mesh with a reference, chooses edits one at a time and checks the result before you apply it.

[40-second demo](dist/demo.mp4) · [Open the Blender file](dist/BlenderAgent.blend) · [Inspect the actual trace](reports/parity.json)

![Blender viewport after repairing a welded junction. The preview has two islands and zero measured offset.](dist/preview.png)

## Try the historical case

Open the file in stock **Blender 4.5.17 LTS** with auto-run off. Keep **B2_State** selected alone in Object Mode. No add-on, network or runtime Python is needed.

1. Hover over the 3D View. Use **F3 → AG Click → Return** and click **Run** on the monitor. Repeat the search for **every** press.
2. Compare the two top views. The welded tips separate, one island becomes two, and the maximum vertex offset drops from 90 mm to zero. **Apply** rechecks the candidate and confirms it on the working mesh. Blender Undo works.
3. Try **Detached face** and Run. Snapping lines up the points but leaves a seam. The next measurement prompts a weld. **Clean mesh** stays unchanged. **Ambiguous** refuses the edit.

Use Save As to keep a result. Reset or selecting another pair clears the working copy. The hidden inputs stay untouched. Disable the Display modifier to see the raw mesh.

```text
Mesh pair → measured RAM → VM + transformer → next tool
               ↑                                 │
               └──── measure the edited mesh ←───┘
       Accept → independent checks → preview → Apply
```

This release supports one request, **Check against reference**. Use [the reusable modifier](docs/reproduce.md) to try another pair of small meshes. The model and a deterministic policy both passed all 16 field cases. [See the failure the verifier caught](docs/results.md).

[Machine and training](docs/machine.md) · [Build and test](docs/reproduce.md) · [Evidence](docs/results.md) · [Demo kit](docs/portfolio.md)

[Two Figma](https://devpost.com/software/2-figma) inspired the visible computer. The first pair comes from the historical [Curve to Tube fix](https://projects.blender.org/blender/blender-assets/pulls/84).
