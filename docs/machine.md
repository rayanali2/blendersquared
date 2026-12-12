# From a mesh to a tool call

The user selects a pair of meshes. Every pair receives the same request. AG Scope reads actual objects with Object Info in relative space. AG Agent runs a maximum of five decisions. A quick summary is enough to request an inspection or decline an invalid input. After inspection and each subsequent tool, the graph scans the current candidate again. AG Policy runs the same 43-instruction ROM for each decision. The next tool depends on the last operation and current measurements.

![Saved policy graph](../reports/gui/AG-Policy.png)

## Observation ABI 1

[eyes.py](../eyes.py) contains the measurements. [sensor.py](../sensor.py) encodes 16 points with signed integer `word` values. Index is the address. The monitor uses an identity carrier, one Blender unit per meter. World transforms are included. For the separate modifier, coordinates are local to its owner. Use applied scale. Bounds are vector attributes ag_min and ag_max on the record. AG Scope also writes relative location, Euler rotation and scale as ag_location, ag_rotation and ag_scale on the mesh.

| Address | Field | Interpretation |
|---|---|---|
| 0 | Valid | Quick source eligibility or focused pair validity |
| 1 | Branch | Edges with more than two incident faces |
| 2 | Delta | Maximum nearest-vertex distance over both directions, millimeters |
| 3 | Unique | Source points separated by at least 0.1 mm |
| 4 | Hits | Source vertices over 1 mm from the nearest reference vertex |
| 5–7 | X Y Z | Mean position of those points, signed mm. Zero if Hits is zero |
| 8–10 | V E F | Vertex, edge and face counts |
| 11–12 | Islands Boundary | Components and edges with one incident face |
| 13 | Handle | Only the supplied source, handle 1 |
| 14 | Phase | 0 summary, otherwise previous tool ID |
| 15 | Intent | 1 reserved for comparison. Only one request is supported |

Quick mode does not claim a measured Delta. It uses zero for Delta and Hits and one for Unique. Focused scans mark the exact per-vertex set with ag_hit. Point indices are local to the input and can change under permutation. The centroid is a single aggregate and can lie between separate defects. Values round to millimeters and saturate at ±32,767. A deviation up to 1 mm is encoded as zero and one just above it as at least 2. Checks use the underlying floats. Reference vertices closer than 0.1 mm are ambiguous. A missing reference, empty mesh, loose geometry, unsupported components or coordinates beyond ±30 units invalidate the scan. Both inputs are limited to 4,096 vertices. The interpreter additionally bounds source faces at 4,096 and face corners at 16,384 and rejects over-budget output.

## Programmable computer

[abi.py](../abi.py) defines two ROMs. AG Observe ROM loads addresses 0–14 into R0–R14. At step 30, R5–R7 contain the signed site position. The short diagnostic output contains the low bytes of Branch, Hits, X, Y and Z. Inspect the full words for coordinates. AG Policy ROM reads Phase, Valid, Branch, Delta and Unique. Instruction 20, CTX, copies register d into context lane x. An unsupported register, token or lane traps. Scalar operations use Blender integer math. Debug mode increments the low PC through an eight-bit Boolean ripple adder. The ROM, output, registers, tape and observation RAM flow through a Repeat Zone.

The five tokens encode last operation, validity, presence of a branch, deviation bucket (zero, up to 250 mm or larger) and source uniqueness. No case ID, target tool label or verification result enters the policy. The model makes a greedy choice over eleven logits, with no grammar mask. Six values are valid actions. Each decision is one next-tool prediction. The graph feeds back live measurements after the tool. It does not generate an entire program from a single prompt.

[The tensor compiler](../tensor.py) embeds a 1,536-parameter causal transformer as floating-point node coefficients. It retains the Slice 2 dimensions with one 12-wide attention head and a 16-wide ReLU feedforward layer. EMBED, RMS, PROJECT, ATTEND and ARGMAX select kernels. The last query attends to all five positions using max-shifted softmax. The residual path, projections and output head use field arithmetic. The [independent reference](../reference.py) uses scalar double precision. No runtime process reads the checkpoint.

## Tool contract

| Byte | Operation | Effect |
|---|---|---|
| 1 | Inspect | Enable the focused comparison for subsequent calls |
| 2 | Split | Separate edges with more than two incident faces |
| 3 | Snap | Move eligible vertices to the nearest target vertex. A small local-neighborhood bias resolves ties at a split |
| 4 | Weld | Merge points within 0.05 mm in the scoped candidate |
| 5 | Accept | Request verification. The verifier can veto it |
| 6 | Refuse | Keep the source |

[AG Tools](../operations.py) takes Geometry, Target, Opcode and Handle. The same operations serve hand-authored sequences, baselines and the model. The model chooses the operation, while the interpreter supplies the scope and fixed thresholds. An invalid first action, bad handle, trapped CPU, unsupported call or expired budget prevents acceptance. [The interpreter](../agent.py) logs every measured row, selected action, result and instruction count. Unused rows are zero. Status 1 means a checked edit, 2 refusal, 3 failure, 4 clean and 5 stale in the UI.

AG Verify compares counts, components, boundary and branch edges, vertex separation and bidirectional nearest distances for vertices, edge midpoints and face centers. This is a sampled geometric check. It cannot guarantee exact topology, face orientation, UVs, materials or the absence of self-intersections. Apply reruns the policy, checks the trace and current candidate and checks input fingerprints based on counts and ordered coordinate moments. Those fingerprints can collide. AG Command changes only the working copy. Reset or scope selection explicitly discards that copy.

## Training

[Collection](../tests/collect.py) executes human-authored trajectories on procedural four-sided profiles using the same Blender geometry service. [Recorded rows](../trajectories.json) contain the measured words, desired tool and check result. The training script uses only encoded observations and desired actions. Six trajectories contribute 17 decisions. The detached-face trajectory is held out as a composition. Additional synthetic records cover refusal and a branch after an attempted snap. The full [training set](../reports/training.json) contains 94 rows including repeated states. Several unseen meshes map to known feature combinations. This split tests recombination and geometry handling within a narrow vocabulary.

[Training](../learn.py) starts from seed 439 on one CPU thread. It uses 550 full-batch AdamW steps, learning rate 0.012, weight decay 0.01 and class-balanced cross entropy. The exported [checkpoint](../weights.json) has SHA-256 `c71a4f1d01c96401672fc8935e58f16891003036b6c7a4bcf76ad1826d198ff9`. All 94 training decisions matched. See [field results](results.md) for actual Blender evaluations.
