# From a mesh to a tool call

The user selects a pair of meshes. Studio maps a short [request](requests.md) to a goal. Reference repair fixes the goal to comparison. Both read objects through Object Info in relative space. AG Agent runs a maximum of five decisions. A quick summary is enough to request an inspection or decline an invalid input. After inspection and each subsequent tool, the graph scans the current candidate again. AG Policy runs the same 48-instruction ROM for each decision. The next tool depends on the last operation and current measurements.

![Saved policy graph](../reports/gui/AG-Policy.png)

## Observation ABI 2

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
| 15 | Intent | 1 reference, 2 shelf, 3 tray, 4 cleanup, 5 channel |

The table describes reference repair. Quick mode does not claim a measured Delta. It uses zero for Delta and Hits and one for Unique. Focused scans mark the exact per-vertex set with ag_hit. Point indices are local to the input and can change under permutation. The centroid is a single aggregate and can lie between separate defects. Values round to millimeters and saturate at ±32,767. A deviation up to 1 mm is encoded as zero and one just above it as at least 2. Checks use the underlying floats. Reference vertices closer than 0.1 mm are ambiguous. A missing reference, empty mesh, loose geometry, unsupported components or coordinates beyond ±30 units invalidate the scan. Both inputs are limited to 4,096 vertices. The interpreter additionally bounds source faces at 4,096 and face corners at 16,384 and rejects over-budget output.

[Studio observations](../jobs.py) reuse the same addresses. Delta counts built panels for fitting or loose vertices for cleanup. Hits counts loose vertices for cleanup and is zero for fitting. X, Y and Z are the measured extents in mm. For fitting the graph uses the input surface, ignoring stray points. Cleanup measures the candidate after each operation and checks uniqueness within each asset. Detailed measurements go to the log and geometry tools. Only six encoded features enter attention.

## Programmable computer

[abi.py](../abi.py) defines two ROMs. AG Observe ROM loads addresses 0–14 into R0–R14. At step 30, R5–R7 contain the signed site position. The short diagnostic output contains the low bytes of Branch, Hits, X, Y and Z. Inspect the full words for coordinates. AG Policy ROM reads Phase, Valid, Branch, Delta, Unique and Intent. Instruction 20, CTX, copies register d into context lane x. An unsupported register, token or lane traps. Scalar operations use Blender integer math. Debug mode increments the low PC through an eight-bit Boolean ripple adder. The ROM, output, registers, tape and observation RAM flow through a Repeat Zone.

The six tokens encode last operation, validity, presence of a branch, Delta bucket (zero, 1–250 or larger), source uniqueness and the goal. No case ID, target tool label or verification result enters the policy. The model makes a greedy choice over eleven logits, with no grammar mask. Zero is illegal and the other ten actions are checked against the goal and phase. Each decision is one next-tool prediction. The graph feeds back live measurements after the tool. It does not generate an entire program from a single prompt.

[The tensor compiler](../tensor.py) embeds a 1,536-parameter causal transformer as floating-point node coefficients. It retains the Slice 2 dimensions with one 12-wide attention head and a 16-wide ReLU feedforward layer. EMBED, RMS, PROJECT, ATTEND and ARGMAX select kernels. The last query attends to all six positions using max-shifted softmax. The residual path, projections and output head use field arithmetic. The [independent reference](../reference.py) uses scalar double precision. No runtime process reads the checkpoint.

## Tool contract

| Byte | Operation | Effect |
|---|---|---|
| 1 | Inspect | Enable the focused comparison for subsequent calls |
| 2 | Split | Separate edges with more than two incident faces |
| 3 | Snap | Move eligible vertices to the nearest target vertex. A small local-neighborhood bias resolves ties at a split |
| 4 | Weld | Merge points within 0.05 mm in the scoped candidate |
| 5 | Accept | Request verification. The verifier can veto it |
| 6 | Refuse | Keep the source |
| 7 | Base | Add a 100 mm thick support under the measured footprint |
| 8 | Sides | Add the two rails along the X limits |
| 9 | Ends | Add the pair along the Y limits |
| 10 | Prune | Remove points that belong to no face on each asset |

[AG Tools](../operations.py) takes Geometry, Target, Opcode and Handle. The same operations serve hand-authored sequences, baselines and the model. The model chooses the operation, while the interpreter supplies the scope and fixed thresholds. An invalid first action, bad handle, trapped CPU, unsupported call or expired budget prevents acceptance. [The interpreter](../agent.py) logs every measured row, selected action, result and instruction count. Unused rows are zero. Status 1 means a checked edit, 2 refusal, 3 failure, 4 clean and 5 stale in the UI.

[Studio](../studio.py) accepts two mesh inputs with faces and at most 4,096 combined vertices. [AG Panels](../fit.py) builds axis-aligned boxes in carrier coordinates. Each extent must be at least 50 mm. The rail height is 35% of measured height clamped to 0.12–0.8 m. Clearance is 0.01–0.5 m per side. AG Fit Check tests corners, face orientation, panel count and placement against the current inputs. The finished assembly has separate panel islands in one mesh.

AG Scoped Edit separates the two asset IDs before pruning or welding. AG Handoff Check requires zero loose points, vertex separation of at least 0.1 mm per owner, valid counts, no branch edges and preservation of face counts, centers and areas to 0.0001 in the corresponding units. Intentional seams and wire geometry may be lost. Use disposable copies for inspection.

AG Verify compares counts, components, boundary and branch edges, vertex separation and bidirectional nearest distances for vertices, edge midpoints and face centers. This is a sampled geometric check. It cannot guarantee exact topology, face orientation, UVs, materials or the absence of self-intersections. Apply reruns the policy, checks the trace and current candidate and checks input fingerprints based on counts and ordered coordinate moments. Those fingerprints can collide. AG Command changes only the working copy. Reset or scope selection explicitly discards that copy.

## Training

[Collection](../tests/collect.py) executes human-authored trajectories on procedural four-sided profiles using the same Blender geometry service. [Recorded rows](../trajectories.json) contain the measured words, desired tool and check result. The training script uses only encoded observations and desired actions. Six trajectories contribute 17 decisions. The detached-face trajectory is held out as a composition. Additional synthetic records cover refusal and a branch after an attempted snap. The full [training set](../reports/training.json) contains 154 rows including repeated states. Of these, 17 are measured repair decisions, 77 are synthetic repair cases and 60 are teacher states for building and cleanup. The mixed loose-point and split-seam state is reserved for evaluation. Several unseen meshes map to known feature combinations. This split tests recombination and geometry handling within a narrow vocabulary.

[Training](../learn.py) starts from seed 439 on one CPU thread. It uses 950 full-batch AdamW steps, learning rate 0.012, weight decay 0.01 and class-balanced cross entropy. The exported [checkpoint](../weights.json) has SHA-256 `dd47b0502297e0e9280d57060c9817eaca53b1030811795065e30d53eeb94211`. All 154 training decisions matched. See [field results](results.md) for actual Blender evaluations.


## Compiling another shape

[Layout.inspect](../tensor_spec.py) checks nine matrices, finite coefficients, embedding width, feedforward width, positions, vocabulary and output classes before graph construction. Pass the dictionary and prefix length to `tensor.computer(weights, context)`. [The test](../tests/shapes.py) builds a fresh graph per shape. `Layout.generate(prefix, count)` assembles CTX writes followed by one forward pass and EMIT per new token. The CPU appends its winner to the tape. The assembler limits output to 14 bytes, the available positions and 400 instructions. Use the checked assembler for generation. Custom raw ROMs are responsible for position capacity and feedback token range.

The compiler still targets one attention head, one block, three RMS stages, seven projection banks and a ReLU feedforward layer. It uses native floating-point math. Studio always uses the trained six-token decision path. The extra [dimension tests](../reports/shapes.log) exercise numerical portability on seeded synthetic matrices.
