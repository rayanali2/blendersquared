# Demo kit

[40-second film](../dist/demo.mp4) · [Silent cut](../dist/demo-silent.mp4) · [Studio still](../dist/hero.png) · [Front view](../dist/preview.png) · [Reveal](../reports/gui/reveal.png)

## Short post

I built a little computer in Blender Geometry Nodes that reads a mesh and decides which tool to use next. Watch it separate a welded tube, leave a clean mesh alone, then spot a seam that still needs welding after the points line up. The transformer runs offline in Blender.

## Engineering contributions

- Extended a node-based VM with typed observation memory, register-to-context instructions and a five-call geometry interpreter.
- Trained and compiled a 1,536-parameter causal transformer. Checked 6,352 intermediate values against an independent scalar decoder with maximum absolute error below 0.000012.
- Reproduced a historical Curve to Tube output defect and tested 16 repair, control and refusal cases. Verified stale-input rejection, viewport actions, undo and persistence on stock Blender.

The deterministic baseline matched the model in these cases. The film uses real Blender captures with held frames, simulated viewport input, logged click rings and synthetic Kokoro narration (af_heart). The studio still adds temporary lighting and chassis materials. [Two Figma](https://devpost.com/software/2-figma) by Leila Maleki, Eric Chen, Aum and Nathan Yan inspired the inspectable computer. The original Blender² and prior CPU work supplied the display, tool and VM foundations.
