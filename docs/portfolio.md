# Demo kit

[36-second film with English narration and captions](../dist/demo.mp4) · [Silent cut](../dist/demo-silent.mp4) · [Studio still](../dist/hero.png) · [CPU view](../dist/inspection.png) · [Blender reveal](../reports/gui/reveal.png)

## Suggested post

I trained a 1,536-parameter transformer to write tiny modeling programs inside Blender. Geometry Nodes runs attention, feeds each byte back in, then binds two buttons to real meshes. Watch the sphere change from 80 to 240 faces and the cube keep growing after reopening.

Inspired by [Two Figma](https://devpost.com/software/2-figma) by Leila Maleki, Eric Chen, Aum and Nathan Yan.

## Live demo

Start on preset one. Grow the cube and subdivide the sphere. Select preset two and pause before Boot so the first app stays visible. In the inspection scene set Prompt to 1 and change Gas through 8, 16, 112, 224 and 227. Switch back, boot the second app and show the reversed control targets. Save As, reopen and grow B again. Pull back to show the physical monitor. The film uses edited Blender captures, simulated input events and synthetic narration.

## Engineering contributions

- Compiled a 1,536-parameter causal transformer into Geometry Nodes with five vector opcodes and a 19-row firmware ROM. Generated 14 bytes in 227 instructions at a median 170 ms on Apple M5.
- Validated all 224 token predictions against an independent implementation. Measured a maximum absolute error below 0.000005 across 24,864 numeric comparisons.
- Built an atomic bytecode installer for two editable models. Tested 170 malformed inputs, 562 hit-test cases and viewport edits across save and reopen.

[Benchmarks, scope and evidence](results.md)
