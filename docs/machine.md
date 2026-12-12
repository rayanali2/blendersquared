# Following the program

![The second preset halfway through generation](../reports/gui/cpu-112.png)

## From prompt to token

The first preset encodes cube, sphere, grow and subdivide. Its four role-specific input IDs are 11, 14, 15 and 18. A start token of 0 follows. The other possible IDs for those fields are 12, 13, 16 and 17 respectively. The preset table in [app.py](../app.py) supplies only the four factors. The CPU translates them into the input vocabulary.

[learn.py](../learn.py) trains a single causal block with 1,536 FP32 parameters. Token and position tables contribute 19×12 and 18×12 weights. Four attention matrices contribute 4×12×12, the feedforward pair contributes 2×12×16 and the head contributes 11×12. There are no biases or learned normalization gains. [tensor.py](../tensor.py) compiles the exported values into index switches and labelled multiply sockets. The .blend is self-contained. Rebuilding from a changed export changes the graph.

The activation tape has 19 points for five inputs and fourteen outputs. The longest evaluated prefix is 18. For each byte the graph recomputes the prefix embeddings and divides each vector by the square root of its mean square plus 0.00001. It computes Q, K and V. Only the newest query needs attention because the model has one layer and only the next token is requested. Earlier keys and values still contribute.

**BC Attention** scores that query against the keys, scales by 1/√12, subtracts the selected maximum, exponentiates and divides by the selected sum. Point-domain Attribute Statistic nodes reduce over indices up to the current position. Later weights are zero. The weighted V sum feeds the output projection and residual. The remaining path is RMS, a width-16 ReLU layer, down projection with residual, final RMS and eleven logits. Only the current position's final activations are meaningful. Greedy selection uses the lowest index on ties and no grammar mask. EMIT appends the chosen byte to both the tape and the output buffer.

![The saved attention graph in Blender](../reports/gui/BC-Attention.png)

## Processor

[Assembler and firmware](../machine.py) · [Scalar execution unit](../cpu.py) · [Tensor instructions](../tensor.py)

**BC Tensor CPU** takes a point-indexed ROM of four-integer rows (opcode, d, x, y). A Repeat Zone carries a PC, 16 signed registers, 16 RAM words, a tape, 14 output rows, counters and optional trace. Gas is clamped to 1–400. The compiler specializes the matrix banks and tape width. The ROM chooses the instruction schedule. Program 1 uses the same CPU to sum 0 through 5 with RAM writes. Program 2 prints 9, 4, 1.

| Opcode | Operation | Effect |
|---|---|---|
| 0–14 | HALT LI READ WRITE ADD SUB MUL AND OR GT JMP EMIT JNZ EQ DOT | Scalar control, memory, output and legacy dot product |
| 15 | EMBED | Token plus position into x |
| 16 | RMS d | Normalize x, first residual or second residual for banks 0–2 |
| 17 | PROJECT d | Q, K, V, O, up, down or head for banks 0–6 |
| 18 | ATTEND | Causal softmax and weighted reduction |
| 19 | ARGMAX | Write the highest scoring index to R0 |

The nineteen ROM rows comprise two loads, a sixteen-instruction loop and HALT. R12 holds one, R13 counts down from fourteen. EMIT is at PC 15 and executes on steps 16, 32, …, 224. Step 227 halts. An inspection prefix ends with status 8 when the budget runs out. Archival text Firmware.asm shows the source. The live ROM is the BC Program ROM graph. Changing the text alone does not recompile it.

The host interpreter models the scalar ISA and the production tensor schedule. It calls [the independent scalar decoder](../reference.py) at ARGMAX. Native intermediate layers are checked separately by reading tape attributes in [verify.py](../verify.py). Arbitrary new tensor schedules require their own host reference.

## Application bytecode, BC2 version 2

Version 2 selects the fixed 14-byte format externally through this decoder. Byte 1 is BEGIN. There is no separate version field or automatic migration from Slice 1.

```text
BEGIN  CREATE A CUBE    CREATE B SPHERE  BIND A GROW       BIND B SUBDIVIDE  END
  1      2    3  5        2    4   6      7   3  8           7   4    9       10
  1      2    3  6        2    4   5      7   3  9           7   4    8       10
```

The second row of numbers is the second held-out prompt. **BC Decode** requires a clean halt, exact length, sentinels, two creation records and two binding records. Either pair can be reordered. Each must address IDs 3 and 4 exactly once. Only shapes 5/6 and operations 8/9 are valid. Invalid Boot changes the error flag and keeps the committed app. Codes 1–4 mean invalid preset, CPU status, length and syntax respectively.

**BC Parse and Install** creates two disconnected, ID-tagged meshes on the same B2_State carrier and stores program attributes on the geometry. **BC Run Button** selects by owner ID, then uses the installed binding. Grow scales around the object's center by 1.2. Subdivide splits faces. [BC Click](../click.py) is a native one-shot node tool. Rendering, click regions, layout and operation implementations are authored. The generated program determines shape and control assignment in those slots. The inspector is a separate execution and its preview is read-only. Use the modeler to persist edits.
