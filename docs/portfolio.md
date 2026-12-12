# Studio demo kit

[32-second demo](../dist/studio-demo.mp4) · [Silent cut](../dist/studio-silent.mp4) · [Rendered still](../dist/studio.png) · [Shot timings](../reports/studio-gui-cues.json) · [Reopened mesh](../reports/studio-gui/editable.png)

## Short post

I built a small computer in Blender Geometry Nodes. Give it two meshes and ask for a tray. Move one mesh and the tray widens. Ask for a shelf and the model stops after the base. The same transformer can also pick cleanup tools, then check what changed. I used a limited English grammar so the whole thing runs offline in stock Blender.

## Engineering contributions

- Extended a Geometry Nodes VM with indexed observation memory and a five-call interpreter shared by reference repair, fitted assemblies and mesh cleanup.
- Trained a 1,536-parameter transformer and checked 7,344 intermediate values against an independent decoder. Maximum absolute error was below 0.000006.
- Built a shape-aware compiler and tested two additional model widths on 34 autoregressive outputs. Validated 32 end-to-end geometry cases and reopened an applied 40-vertex assembly in Edit Mode.

The film uses Blender viewport captures, held frames and edited timing. The harness sent mouse and keyboard events to enter five requests. It moved Object B, changed the view, applied the modifier, saved and reopened the file through Blender's API. The narration uses Kokoro af_heart. English captions are selectable. [Capture harness](../tests/film_studio.py) · [Native checks](../reports/studio-gui.json)

[Two Figma](https://devpost.com/software/2-figma) by Leila Maleki, Eric Chen, Aum and Nathan Yan inspired the visible computer. The original Blender² and CPU work supplied the display, tool and VM foundations. [Earlier repair demo](../dist/demo.mp4) and [its scene](../dist/BlenderAgent.blend) remain available with their original model.
