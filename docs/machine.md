# Inside the computer

![Live inspection of the held-out Sphere / Grow result](../dist/inspection.png)

## Trace one decision

Use the scene selector and choose **02 CPU inspection**. Select **Step CPU**. Set Program to 0, enable Sphere and leave Subdivide off. Change Gas in the modifier. The debug graph rebuilds a prefix from reset. It runs independently of the Modeler scene so the last committed edit stays intact.

| Gas | Inspect | Output so far |
| ---: | --- | --- |
| 24 | First DOT reads a learned row | empty |
| 84 | PC 34 executes EMIT with R11 equal to 1 | 1 |
| 168 | The primitive factor selects the sphere | 1 3 |
| 252 | The action factor selects Grow | 1 3 4 |
| 336 | End token arrives | 1 3 4 6 |
| 341 | HALT releases the parsed preview | 1 3 4 6 |

The PC is the address fetched for the displayed instruction. Registers are the post-instruction values. A short budget yields status 8, shown as Paused on the bench. Changing Gas recomputes that many steps. No history cache is required. Set Gas to 400 and switch Program to 1 for the RAM loop or 2 for squares.

## Find the logic in Blender

Open a Geometry Nodes editor, choose a group in its data-block selector, press Home to frame the graph and Tab to enter a group. The text editor contains **Firmware.asm** and **START HERE.txt**. Node tool assets such as **BC Click** appear in Tool mode. In the Outliner the monitor, static labels, editable carrier and inspector live in separate collections.

| Graph | Inspect |
| --- | --- |
| BC Program ROM | Instruction columns and seven learned weight columns on indexed geometry |
| BC CPU | A bounded Repeat Zone carrying registers, PC, status, output, trace and RAM |
| BC Cycle | Fetch, decode, validation, branch, ALU and atomic writeback |
| BC Dot 7 | Signed multiply and sum over one ROM row and R0 through R6 |
| BC Ripple 8 → BC Full Adder | Eight carry-linked Boolean stages using XOR, AND and OR |
| BC Firmware | Run the same CPU and sample its actual emission buffer |
| BC Parse and Install | Validate all four bytes and construct the primitive, binding and trace |
| BC Hit Test → BC Command | Dispatch a viewport click to a prompt, Boot or the one installed control |
| BC Run Button | Decode the stored binding, apply a guarded mesh edit and restore metadata |
| BC_Screen | Draw the live model, readouts, trace and generated control |
| BC Step Inspector | Run interchangeable ROMs and preview the parsed result at HALT |

## Instruction encoding

Each ROM point carries four integer attributes, `op d x y`. Addresses are zero-based. The assembler and independent stepper are in [machine.py](../machine.py). A register is a signed integer in the range −32767 through 32767. Intermediate arithmetic uses Blender integer nodes. DOT accepts weights from −127 through 127, so its worst-case magnitude is 29,129,863. A word result outside range traps. Debug execution routes the sequential low-byte PC increment through the gate adder, including carry. Normal Boot uses native integer addition. The arithmetic model runs above the Boolean gate level.

| Code | Assembly | Operation |
| ---: | --- | --- |
| 0 | HALT | Stop successfully |
| 1 | LI d x | R[d] gets immediate x |
| 2 | READ d x | R[d] gets RAM[R[x]] |
| 3 | WRITE d x | RAM[R[x]] gets R[d] |
| 4–8 | ADD, SUB, MUL, AND, OR d x y | Combine R[x] and R[y] into R[d] |
| 9, 13 | GT, EQ d x y | Compare R[x] with R[y], write 0 or 1 to R[d] |
| 10 | JMP d | Jump to address d |
| 11 | EMIT d | Append R[d] as an unsigned byte with PC, R10 and step |
| 12 | JNZ d x | Jump to x when R[d] is nonzero |
| 14 | DOT d x | R[d] gets the dot product of R0…R6 and weight row R[x] |

There are 16 registers, 16 writable words and four separate output slots. Validated indices protect memory operations. The 400-step budget leaves 59 steps beyond the measured 341. State is frozen after a stop. Status 0 runs, 1 halts, 2 rejects a PC, 3 rejects an opcode, 4 rejects a register, 5 rejects an address, 6 rejects a byte or a full buffer, 7 reports arithmetic overflow, 8 exhausts gas and 9 rejects a missing or invalid weight row.

## What was learned

[learn.py](../learn.py) deterministically trains an integer multiclass perceptron using seed 23711. Three four-transition sequences supply the entire corpus. Training stops after a mistake-free epoch. Weights start at zero and use integer updates, so packing requires no rounding. The exact rows and checksum are in [the model manifest](../reports/model.json). No external data or checkpoint is involved.

For each next-token prediction the firmware builds seven inputs. They are a bias, indicators for BOS, APP_BEGIN, either primitive and either action, the signed primitive bit gated by APP_BEGIN, and the signed action bit gated by either primitive. These categories deliberately share the action decision across shapes. R14 and R15 hold signed prompt values after setup. R7 holds the context, R8 indexes the candidate, R9 stores the current score, R10 and R11 retain the highest score and its ID, R12 is scratch and R13 counts remaining positions.

All seven rows compete at every step. A strict greater-than update in ascending ID order resolves ties toward the lower ID. Firmware writes each chosen ID and feeds it into the next iteration. The parser runs only after execution. It accepts exactly APP_BEGIN (1), Cube or Sphere (2 or 3), Grow or Subdivide (4 or 5), APP_END (6). BOS (0) starts inference. Any invalid stream retains the old mesh and program. The diagnostic in bc_error means unsupported prompt (1), VM failure (2), wrong count (3) or invalid grammar (4).

## Committed state

The carrier has one metadata point tagged b2_kind = 1. Geometry statistics exclude it. Application and trace attributes are constant across the carrier and restored after every modeling operation. The prompt and installed app are separate records. Only Boot calls firmware. Each generated button shares its slot rectangle with the native hit test and gets its label and action from bc_action. The display modifier draws a projection, while the native tool commits source geometry. To inspect the source directly, disable the screen modifier in a copy.
