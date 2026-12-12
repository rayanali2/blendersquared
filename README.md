# Blender² Agent Studio

Move either object and a tiny transformer running in Geometry Nodes builds a tray to fit the new layout, one tool call at a time.

[Watch 32 seconds](dist/studio-demo.mp4) · [Open Studio](dist/BlenderAgent-Studio.blend) · [Read the live measurements](reports/studio-jobs.json)

![Blender's Studio monitor showing the measured objects, checked tray and five executed calls](dist/studio.png)

## Try it in Blender 4.5.17 LTS

1. Open the file with auto-run off. In **02 Studio**, select **Agent Studio**. Find **Request • preview** under Modifiers.
2. Type **Make a channel**, then **Build a shelf under the selection**. Watch the action trace shorten as panels disappear. Change **Clearance** or move **Object B** in the hidden input collection.
3. Type **Clean up these meshes**. The same machine now prunes three stray points and welds the split top of the other mesh. Try **Delete everything** to see a refusal.
4. To keep a checked edit, **Save As**, set **View = 1**, inspect the mesh, then apply the modifier on that copy. View 0 contains the entire monitor. The two input objects stay separate and untouched.

The [English grammar](docs/requests.md) accepts one short request about two explicitly assigned meshes. Parsing is deterministic. The model chooses each next operation from the goal and current measurements. All of it runs offline without an add-on or runtime Python.

```text
Request → goal ───┐
Meshes → measures ┴→ RAM → VM + transformer → tool
            ↑                                  │
            └───── measure the candidate ←─────┘
                   Accept → checks → preview
```

Switch scenes to **01 Reference repair** for the historical [Curve to Tube defect](https://projects.blender.org/blender/blender-assets/pulls/84). Select only **B2_State** in Object Mode. In the 3D View invoke **F3 → AG Click → Return** before each press of **Run** or **Apply**. [Earlier repair film](dist/demo.mp4)

The model and handwritten rules each met 16/16 Studio and 16/16 repair expectations. [Tests and limitations](docs/results.md) · [Machine and training](docs/machine.md) · [Build and use your own meshes](docs/reproduce.md) · [Demo kit](docs/portfolio.md)

[Two Figma](https://devpost.com/software/2-figma) inspired the visible computer and its inspectable state.
