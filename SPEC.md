# Blender² — Build Blender Inside Blender

**Autonomous implementation brief / single-prompt coding-agent challenge**

**Project:** Blender² (Blender inside Blender)  
**Goal:** Deliver a real miniature 3D modeling application, rendered as geometry on a monitor inside a Blender scene, with its modeling, selection, camera, and rendering logic executed by Geometry Nodes.  
**Audience:** An autonomous coding agent with terminal, filesystem, and ideally a GUI-capable Blender installation.  
**Priority:** Working artifact > technically honest native execution > visual polish > optional complexity.

---

## 0. Your instructions (read this before writing code)

You are the implementation agent, not a consultant. Build the actual product now in the current workspace. Do not return a proposal, pseudocode-only answer, or a list of things the human should implement. Inspect your environment, create the repository, implement, execute tests, fix failures, generate the `.blend` deliverable, and leave clear run instructions. Work within the actual execution limits of your environment. Do not promise background work after the session ends.

The human is deliberately testing how far one high-reasoning coding agent can go with one Markdown prompt and minimal intervention. Do not ask product-preference questions. Make reasonable technical decisions and document them. If subagents are available, optionally delegate independent reference tests, node API research, and visual QA; you remain responsible for integration. Do not require another model, paid service, or a second chat. Avoid unnecessary orchestration.

This is a technically absurd engineering demo, not a startup or a useful modeling product. The target is a convincing, technically inspectable public demo and strong engineering portfolio project. The single sentence should be: **“We built Blender inside Blender using Geometry Nodes.”** Only make that claim with the qualifications supported by the actual build.

Run the native interaction feasibility gate first. Do not spend the whole execution budget on a beautiful shell with no working inner engine. If a strict capability proves impossible, use the fallback tiers below, preserve all working components, and report the limitation explicitly. Never fabricate test results, screenshots, native execution, or a usable `.blend` file.

### 0.1 Core deliverables

- `dist/Blender2.blend`: a self-contained, inspectable, runnable Blender scene. Open it in the documented Blender version and find a monitor displaying the inner modeling interface.
- A Python **build-time** generator that produces the scene, Geometry Nodes groups, materials, tool assets, demo geometry and documentation from source.
- A native Geometry Nodes runtime implementing independent inner scene state, projection, selection and actual mesh editing.
- Automated tests, actual test logs and a brief machine-readable feature-status report. A native test must evaluate Blender's nodes, not merely the Python reference model.
- `README.md`, exact build/test commands, version compatibility, controls and demo steps.
- A screenshot or rendered still from the actual artifact if the environment can produce it. An optional short demo recording is welcome only if captured from actual working behavior.

### 0.2 Definition of a successful demo

Open the `.blend`, view a modeled monitor in the outer Blender scene, and see a distinct inner Blender-style application. Add or select an inner cube, move or scale it, select part of its mesh, extrude a face, and orbit the **inner** camera without moving the outer camera. The new geometry and its statistics must change in response to actual user actions. Save, reopen and observe committed state. Inspect the node graph to see the underlying computations.

This is a miniature modeler, not a port of Blender's C/C++ source or a promise to implement all of Blender. Do not bundle or launch a second Blender process as the inner application.

---

## 1. Rules of the challenge

### Strict native runtime (Tier A)

Allowed at generation time: Python, `bpy`, shell scripts, templates, external tests, procedural fonts, compiled static assets, and node-generation libraries. Allowed at runtime: Blender's built-in Geometry Nodes, node-based tools, modifier controls, built-in asset/menu invocation, static materials, and ordinary Blender viewport drawing of our generated geometry. Native built-in mesh operations such as Extrude Mesh are legitimate primitives; state must not be secretly edited with Python.

Forbidden: embedded browser, external renderer running the inner scene, custom shader code doing the main engine, a separate Blender instance, an externally rendered video or screenshot, Python callbacks/handlers/drivers that execute inner commands, external computation of projection or mesh edits, and precomputed animations masquerading as interaction. No custom Python driver expressions, auto-run scripts, or add-on installation required to operate Tier A.

**The inner screen must be generated from current scene state by nodes.** An outer object that simply looks like a monitor with a rendered texture is not sufficient. An outer Blender camera pointed at a separate ordinary Blender scene is not an independent inner renderer.

### Fallback tiers (explicitly label the actual result)

| Tier | Runtime | Honest description |
|---|---|---|
| A1 | Nodes + native click-aware node tools; persistent edits | Blender inside Blender, Geometry Nodes runtime, native screen interaction |
| A2 | Nodes + explicit native tool/menu invocations and modifier inputs; no custom runtime Python | Blender inside Blender, Geometry Nodes runtime, host-native command controls |
| B | Optional thin Python input bridge sends command ID and scalar/mouse values, invokes nodes; no geometry/projection logic in Python | Geometry Nodes modeler inside Blender, with a Python input adapter |
| C | Generator/reference implementation plus incomplete native prototype | Experimental prototype; not a complete modeler |

Prioritize A1, then A2. A2 is a legitimate MVP if it supports real persistent edits; don't throw it away to chase mouse perfection. B may be offered as a separate optional demo mode, but do not silently introduce Python or downgrade the strict deliverable. Keep runtime bridge code physically separate from build scripts and the node implementation. If a tool cannot run in the target host, report it rather than simulating success.

---

## 2. Environment and native feasibility gate

Choose Blender 4.5 LTS or another installed stable version with node-based tools, mouse position and viewport transform support. Pin the exact tested version in the README and generator. Prefer 4.5 LTS if starting from scratch; do not assume the newest version's API matches the installed one. Do not install large dependencies or download executables from unofficial sources. If Blender is missing, use an official distribution where permitted, checking platform, disk and executable availability. Do not modify system settings or bypass permissions.

Useful starting references (verify against the installed version):

- Node-based tools: https://docs.blender.org/manual/en/4.5/modeling/geometry_nodes/tools.html
- Alternate version: https://docs.blender.org/manual/en/5.0/modeling/geometry_nodes/tools.html
- GeometryNodeTree API: https://docs.blender.org/api/4.5/bpy.types.GeometryNodeTree.html
- Geometry Nodes manual: https://docs.blender.org/manual/en/4.5/modeling/geometry_nodes/index.html
- Blender command-line arguments: https://docs.blender.org/manual/en/4.5/advanced/command_line/arguments.html

Use runtime introspection of `bpy.app.version`, node `bl_idname`, socket names/identifiers and RNA properties. Never blindly trust generated API guesses. Some node tools require a real 3D View context; background evaluation of a modifier is not proof that a UI tool works. `wait_for_cursor`, `is_tool`, mode/type flags and asset presentation must be verified in the chosen version before use.

### Gate 1: native geometry and projection

Generate a cube, store a named integer or boolean attribute, run a Geometry Nodes modifier that projects a nontrivial mesh onto a plane, evaluate the result using Blender's dependency graph, and save/reopen a minimal `.blend`. Confirm coordinates change when changing a virtual camera parameter. Do this before producing detailed UI.

### Gate 2: persistent native operation

Create a node tool that moves selected carrier geometry or changes a scalar state attribute using actual nodes. Set appropriate tool flags for the chosen context, invoke it in Blender and inspect the *original* carrier mesh after the operation. Confirm that the operation is committed, not just visible in the evaluated modifier output. Invoke twice, save/reopen, confirm the second change persists, and test undo where available. Test preservation of named attributes.

### Gate 3: mouse dispatch

Create two large visible buttons in the display geometry and a native click-aware tool. Obtain mouse coordinates and viewport transform via node-tool inputs. Unproject the mouse to a local ray, intersect the known screen plane, and dispatch a different persistent edit for each button. Validate the screen corners, both buttons, a viewport selection and a click outside the monitor. Use a deliberately fixed front view to simplify the first test. If arbitrary-view transforms fail, use fixed-view A1 and document the limitation. If native click-aware tools cannot be invoked correctly, implement A2 commands first.

If the environment is headless, implement native command groups as modifier-testable pure state transitions and test via evaluated meshes. Wire tool assets based on verified APIs, but mark UI invocation and mouse interaction **unverified** until executed in a real viewport. Do not fake a UI acceptance test with a scripted substitute. Continue with the rest of the useful build rather than blocking on unavailable GUI access.

Record gates in `reports/feasibility.md` with version, commands, observations, pass/fail/unverified, and selected tier. Preserve any small gate fixture files.

---

## 3. Product design

### 3.1 The visual

A real 3D monitor or simple laptop in the outer scene. Its display contains a dark mini-modeler with a toolbar, 3D viewport, outliner, properties, and status bar. The outer scene starts from a front-facing view where the interface is legible; the user can orbit outside it for the reveal. Keep monitor, environment and display separate from the editable state carrier.

```text
 OUTER BLENDER VIEWPORT
 ┌──────────────────────────────────────────────────────────┐
 │            ┌────────────────────────────────┐            │
 │            │ Blender² | Scene   Object Mode │            │
 │            ├─────┬─────────────────┬────────┤            │
 │            │ Sel │                 │ Scene  │            │
 │            │ Add │     +-------+   │ > Cube │            │
 │            │Move │    /       /|   │ Sphere │            │
 │            │Rot  │   +-------+ |   ├────────┤            │
 │            │Scale│   |   ●   | +   │ Mesh   │            │
 │            │Ext  │   |       |/    │ V: 8   │            │
 │            │Sub  │   +-------+     │ F: 6   │            │
 │            ├─────┴─────────────────┴────────┤            │
 │            │ Perspective | Selected: Cube   │            │
 │            └────────────────────────────────┘            │
 │                        Monitor stand                     │
 └──────────────────────────────────────────────────────────┘
```

Use an original UI inspired by Blender, not a screenshot or exact copyrighted asset copy. Dark neutral surfaces, orange selection edges, axis accents, consistent typography. Text can be native String to Curves where available or static glyph meshes generated at build time. Dynamic text (counts, tool, selected ID) must be derived from native state, not baked at generation time. If dynamic text is expensive, use digits from a fixed glyph atlas. All generated text and screen elements must be legible against the background and have a deliberate layer ordering. The monitor and UI should look like a product, not a random node graph.

### 3.2 Supported controls (MVP)

| Command | State change | Required? |
|---|---|---|
| Reset | Restore default cube, camera and selection | Yes |
| Add Cube | Append real cube mesh, assign object ID | Yes |
| Select | Select object and/or face in inner viewport | Yes |
| Move | Translate selected object or selected geometry by a fixed step | Yes |
| Rotate | Rotate selected geometry about pivot by 15° step | Yes |
| Scale | Scale around pivot by a factor | Yes |
| Extrude | Extrude selected face(s) along normal | Yes |
| Subdivide | Subdivide selected object or faces using native mesh nodes | Yes |
| Delete | Delete selected object or face | Yes |
| Orbit | Change virtual yaw/pitch independent of outer view | Yes |
| Zoom | Change virtual distance/focal length | Yes |
| Undo | Native host undo of committed node-tool edits | Target; verify |
| Duplicate | Copy selected object with fresh ID | Stretch |
| Sphere | Add second primitive type | Stretch |
| Drag / gizmos | Interactive continuous transforms | Stretch |

Prefer discrete buttons and explicit native tool commands over a complex modal interaction system. A command must work on arbitrary current state within its documented scope, not just on the default cube. If face picking is blocked, native explicit face selection by ID/index is acceptable for A2, but preserve actual extrusion. Document which commands work with which selection modes.

---

## 4. Architecture and state representation

```mermaid
flowchart TD
    A[Outer viewport input or native tool command] --> B[Screen hit test / command decoder]
    B --> C[Native state transition node group]
    D[(Persistent carrier mesh + named attributes)] --> C
    C -->|Commit using native node tool| D
    D --> E[Geometry Nodes display modifier]
    E --> F[Virtual camera / projection]
    F --> G[Clipping, ordering, shading, selection overlay]
    G --> H[Inner UI + monitor screen geometry]
    D --> I[Native mesh statistics and outliner]
    I --> H
```

### 4.1 Carrier: single source of truth

Use one real mesh object `B2_State` with ordinary mesh topology for the inner model and metadata stored using named attributes. The display modifier consumes the *unprojected* original carrier, then outputs only projected screen/UI geometry. Never commit the display geometry back to the state mesh. Native node tools must operate on source geometry, not on modifier output. Keep the carrier object's outer transform fixed (identity preferred) and lock it if practical. The monitor is separate and should not be modified by an inner edit.

Suggested schema (adapt only after testing attribute behavior):

| Attribute | Domain/type | Meaning |
|---|---|---|
| `b2_kind` | point / INT | 0=model, 1=state sentinel; if using sentinel, isolate from model ops |
| `b2_object` | point + face / INT (use distinct names if necessary) | Stable logical object ID |
| `b2_selected` | point or face / BOOLEAN | Independent inner selection, not outer Blender selection |
| `b2_face_id` | face / INT | Unique picking ID, if persistent face IDs prove feasible |
| `b2_material` | face / INT | Small palette material ID |
| `b2_active_object` | sentinel / INT | Currently active object |
| `b2_mode` | sentinel / INT | Object/face selection mode |
| `b2_next_id` | sentinel / INT | Next logical object ID |
| `b2_yaw`, `b2_pitch`, `b2_distance` | sentinel / FLOAT | Independent camera state |
| `b2_target` | sentinel / FLOAT_VECTOR | Inner camera look-at point |

A reserved isolated vertex can hold state metadata: separate it at the beginning of every modeling operation, read it by explicit index from the separated state stream, and join it back at the end. Never use the sentinel in face or bounding-box calculations. If the chosen Blender node-tool context discards loose vertices/attributes, use another verified representation, such as a reserved tagged triangle or state encoded on a dedicated connected component. Do not assume metadata can persist in a modifier. Do not use a second object as writable state unless native tool behavior demonstrably supports it.

Mesh attributes on new geometry need explicit verification and repair, especially integer IDs and selection after Extrude/Subdivide/Join Geometry. Use top/side selections from Extrude Mesh to propagate object IDs and assign new face IDs or clear stale selection. It is acceptable for face indices to be regenerated after topology edits if the pick system uses the same current mesh and selection is cleared/recomputed safely. Never treat interpolated integer attributes as automatically stable identifiers.

Set bounded limits initially: 16 logical objects, 2,000 model vertices, 4,000 faces, explicit safeguards against accidental repeated subdivision. Keep constants in a single config file or group. Increase only after profiling.

### 4.2 Command encoding and transition groups

Implement `B2_ApplyCommand` as a pure reusable node group taking Geometry, command enum, scalar args, selection/pick args, returning Geometry. It should be usable as a modifier in tests and as the computational core of native node tools. Example commands: 0=NOOP, 1=RESET, 2=ADD_CUBE, 3=SELECT_OBJECT, 4=SELECT_FACE, 5=MOVE, 6=ROTATE, 7=SCALE, 8=EXTRUDE, 9=SUBDIVIDE, 10=DELETE, 11=ORBIT, 12=ZOOM.

Use Switch/Index Switch or separate command tools as supported; avoid evaluating every expensive branch unnecessarily. For edit operations:

- Separate metadata and model streams.
- Resolve selected objects/faces via attributes, not external host selection unless explicitly used as A2 input.
- Calculate selection pivot from selected points only, with empty-selection guards.
- Move `p' = p + delta`, rotate `p' = pivot + R(p-pivot)`, scale `p' = pivot + s(p-pivot)`.
- For extrusion, use Extrude Mesh in face mode, select the newly created top, propagate owner/material, and clear or reassign other selection.
- Subdivide selected object by separating it from other objects if required. Join afterward. Document topology behavior and protect geometry budgets.
- Delete selected logical object/face, update active object, and safely render empty scenes.
- Allocate new object IDs deterministically and keep them unique. Never reuse an ID without intentional reset.
- State commands mutate only metadata; inner camera changes cannot move model vertices.

Generate small, named subgroups rather than one unreadable mega-network. Label frames, inputs, outputs and domains. Use node groups such as `B2_State_Read`, `B2_State_Write`, `B2_Edit_Transform`, `B2_Edit_Extrude`, `B2_Pick`, `B2_Project`, `B2_Clip`, `B2_Shade`, `B2_UI`, `B2_Display` and `B2_ApplyCommand`.

---

## 5. Independent renderer: the main engineering flex

The model coordinates are stored in the inner scene's frame. The outer geometry modifier must explicitly compute the inner camera transform and projection, then output screen-space polygons/lines. Do not simply use the outer camera to render another Blender scene.

### 5.1 Camera math

Use a consistent right-handed convention and positive forward depth. Given camera position `C`, target `T`, world-up `U0`, calculate:

```text
F = normalize(T - C)
R = normalize(cross(F, U0))
U = cross(R, F)
q = p - C
x = dot(q, R)
y = dot(q, U)
z = dot(q, F)
u = cx + focal * x / z
v = cy + focal * y / z
```

Choose world-up to match Blender Z-up; clamp pitch to avoid singular camera basis. Keep screen coordinates in local units, with a known viewport rectangle within the monitor. Add aspect-ratio correction if using normalized coordinates. Use `z > near` guards before division. Start with orthographic as a quick correctness gate, then perspective as the required target. Orbit yaw/pitch and zoom independently of the host camera.

### 5.2 Geometry projection and visibility

Compute per-face original normal and camera depth before overwriting positions. Triangulate a temporary render copy if necessary, never the persistent model unless the operation requires it. Separate/disconnect faces or use per-face instances so each face can have a distinct screen depth for ordering. Project the vertices to screen-space geometry; use depth-derived layering to let the outer GPU draw the flattened geometry. Preserve perspective depth information for pick tests. Use backface culling for closed meshes where appropriate; allow wireframe/edit mode to see edges.

For the MVP, discard faces crossing the near plane and guard camera distances, then explicitly document this clipping limitation. If possible implement Sutherland–Hodgman clipping in camera/screen coordinates, with a bounded per-face vertex count, or use a verified native geometry clipping technique. Prevent model geometry from spilling across toolbar and outliner. A conservative reject-wholly-outside/partially-outside policy is acceptable initially if documented and zoom bounded; true clipping is preferred. Test zoom extremes. Don't call simple average-depth painter sorting a true z-buffer: intersecting triangles may produce incorrect ordering. A genuine per-pixel depth buffer or exact visibility is stretch work.

Use a simple native diffuse lighting calculation in inner coordinates, `brightness = ambient + diffuse * max(0, dot(normal, lightDir))`, mapped to a palette or material attribute. Use emission materials on the screen to prevent the outer lighting from changing the apparent inner lighting too drastically. Render selected edges and vertices as thin screen-space curves or glyphs. Build a ground grid and axes using separate inner geometry, projected through the same camera. Do not render model wireframes through front faces unless X-ray mode is explicitly selected.

### 5.3 Optional software rasterizer (only after MVP)

At a 96×64 resolution, evaluate triangle coverage using barycentric/edge tests, interpolate reciprocal depth, and select the closest fragment per pixel; use Geometry Nodes repeat zones, bounded tile bins or other verified primitives. Output one colored quad per pixel or instances. Limit memory and profile before increasing resolution. This is technically impressive but not required. Keep vector projection path as default if software rasterization is slow. Never claim rasterization was implemented if the host GPU merely draws the projected polygons.

---

## 6. Native interaction and picking

Use fixed monitor-local coordinates for UI, viewport and hitboxes. Store button IDs and rectangles in a canonical layout definition generated at build time. Both rendering and dispatch must consume that same definition. Provide large clickable regions with no overlap; clicks outside return NOOP.

### 6.1 Mouse to screen coordinates

Inspect Mouse Position and Viewport Transform node outputs for the actual installed version. Determine coordinate origin, region dimensions, matrix semantics and object transforms experimentally. Use the inverse view-projection transform to unproject near/far points from viewport coordinates, divide homogeneous coordinates if needed, convert ray to carrier-local space, and intersect the known screen plane:

```text
ray(t) = origin + t * direction
t = dot(screenOrigin - origin, screenNormal) / dot(direction, screenNormal)
hit = origin + t * direction
u = dot(hit - screenOrigin, screenRight)
v = dot(hit - screenOrigin, screenUp)
```

Reject parallel rays, negative `t` and out-of-bounds coordinates. If full matrix transforms are missing or unreliable, a verified front orthographic fixed-view mapping is a valid constrained A1. Do not hardcode window pixel dimensions without documenting the limitation. Store exact setup instructions for the view. Use native click-wait tool behavior and show users how to invoke the tool each time; arbitrary mouse event listeners are not assumed available. A menu or hotkey invoking a node tool before click is acceptable.

### 6.2 Inner viewport selection

When the click lies in the inner viewport, reverse the inner perspective transform to make an inner ray. In camera coordinates the direction is proportional to `F + R*(u-cx)/focal + U*(v-cy)/focal`. Raycast against the unprojected model mesh. Capture hit position, hit normal, owner ID and current face ID/index using a verified Raycast attribute or a consistent face-domain lookup. Test overlapping geometry: front face should be selected, not whichever vertex is closest in 2D. If native Raycast cannot return stable IDs directly, use a validated surface-sampling or explicit per-face distance approach. If no ray hit, clear selection or NOOP according to documented behavior. Exclude sentinel geometry.

Outliner can select by ID directly using a bounded visible row list. A2 commands should expose `Object ID` and `Face ID/Index` in native redo/tool inputs if mouse picking is unavailable. Provide practical discoverable controls, not commands requiring code editing.

---
## 7. Build pipeline and repository

Use the current workspace. Do not make unrelated changes to existing projects. A suggested structure:

```text
blender2/
  AGENTS.md                    # invariants and build/test workflow
  README.md                    # controls and reproducibility
  SPEC.md                      # copy of this brief or derived implementation notes
  config/
    defaults.json              # limits, dimensions, palette, camera defaults
    ui_layout.json             # canonical button IDs and hitboxes
  scripts/
    build.py                   # bpy generator entry point
    inspect_api.py             # version/socket/tool capability discovery
    render_preview.py          # optional build/test-only render driver
  src/
    node_builder.py            # safe typed socket/link helpers
    state.py                   # native state groups
    commands.py                # native editing groups
    camera.py                  # native projection and orbit groups
    picking.py                 # native hit tests and node tool dispatch
    display.py                 # screen geometry, shading, layer ordering
    ui.py                      # native UI and static assets
    tools.py                   # native tool asset generation
    scene.py                   # monitor, staging, default viewport
  reference/
    model.py                   # conventional test oracle; never runtime
    projection.py              # numerical reference
  tests/
    test_reference.py
    test_native.py             # launched by Blender, actual node evaluation
    test_persistence.py
    fixtures/
  reports/
    feasibility.md
    test-results.json
    feature-status.json
    benchmark.md
    runtime-audit.md
  dist/
    Blender2.blend
    preview.png                # actual render or screenshot if possible
  optional/
    input_bridge/              # only if needed, clearly labeled Tier B
```

Python source can generate the nodes in any sensible abstraction; it must not be imported or executed to operate the strict artifact. Avoid dependencies where Blender's bundled Python suffices. Build a small node builder with functions for group interfaces, typed links, named attribute operations, switches, vector math and layout. Use identifiers or explicit socket lookup with assertion checks. Some nodes have repeated names and inactive sockets; handle those explicitly. Fail on invalid nodes or links instead of silently continuing. Set fake users/asset flags and pack resources where needed. Do not depend on files outside the delivered artifact for runtime fonts/materials.

Suggested commands (adapt to actual environment, expose platform equivalents):

```sh
blender --version
blender -b --factory-startup --python scripts/inspect_api.py
blender -b --factory-startup --python-exit-code 1 --python scripts/build.py -- --out dist/Blender2.blend
blender -b --factory-startup --python-exit-code 1 --python tests/test_native.py
blender -b dist/Blender2.blend --python-exit-code 1 --python tests/test_persistence.py
blender dist/Blender2.blend
```

Use `--python-exit-code` to ensure script failures are reflected in the process exit status. Ensure the scripts don't accidentally modify the deliverable during tests; use temporary fixture copies. The exact commands in README must actually work on the tested environment, not merely be plausible examples.

## 8. Ordered implementation milestones

Treat each as a vertical slice with runnable artifacts and tests. Commit/checkpoint locally if git is available. Do not publish remotely without explicit authorization.

| Order | Slice | Exit criterion |
|---:|---|---|
| 0 | Environment inspection | Exact Blender version and availability of CLI/GUI recorded |
| 1 | Gates 1–3 | Native projection, state transition and persistence evidence; input tier chosen |
| 2 | State engine | Real add/select/move/rotate/scale/delete/reset; object IDs and attributes survive |
| 3 | Topology | Face selection, extrude and subdivide actual geometry; budgets enforced |
| 4 | Renderer | Independently controlled camera, projected mesh, visibility and selection overlays |
| 5 | Native controls | User can invoke commands without editing source; A1 click path if feasible |
| 6 | Product UI | Monitor, title, buttons, dynamic counts, outliner, status and axis indicator |
| 7 | Integration | Save/reopen, undo (if supported), interaction demo and native regression tests |
| 8 | Polish | Readable screen, useful default view, actual screenshot/render, clear README |
| 9 | Stretch | Additional primitives, rasterizer, nested inner monitor, node editor only if core is done |

If execution budget is short, prioritize slices 0–5 over polished UI, then deliver the highest-quality runnable artifact possible. Do not leave all work to a future session. If no native Blender executable is available and obtaining one is infeasible, still create a coherent generator and reference implementation, but label the build unexecuted, omit fake `.blend` files, and give exact verification instructions.

## 9. Acceptance tests — what counts as done

### 9.1 Native automated tests

Run tests under Blender with a real depsgraph. Evaluate the actual generated Geometry Nodes groups, inspect mesh positions, attributes and topology, and compare with reference calculations. Testing a pure Python replica alone is insufficient. A build-time harness may create fixtures and apply modifiers to evaluate commands; it must clearly distinguish this from proving native tool invocation. Use tolerances for floats (e.g. absolute 1e-5 or a justified value) and exact checks for integer IDs/counts.

| ID | Test | Expected behavior |
|---|---|---|
| T01 | Initial state | One inner cube, 8 model vertices, 12 edges, 6 quad faces; sentinel excluded from stats |
| T02 | Add cube twice | 3 logical objects with unique IDs; previous geometry unchanged |
| T03 | Move one object | Selected object shifts by expected vector; others and metadata remain unchanged |
| T04 | Rotate selected object | Vertex positions agree with pivot-relative rotation oracle |
| T05 | Scale | Distances to pivot scale by the expected factor; nonselected objects unchanged |
| T06 | Select face | Valid face selection belongs to active object; invalid ID yields safe no-op |
| T07 | Extrude one cube face | For a conventional connected cube face-region extrusion: 12 vertices and 10 quad faces; displacement matches normal/offset; verify actual native topology semantics |
| T08 | Extrude again | New top face can be selected/edited; no stale owner IDs or corrupted attributes |
| T09 | Subdivide a default cube | For one-level all-edge quad subdivision: 26 vertices and 24 quad faces; verify chosen node semantics |
| T10 | Delete | Selected object removed; other objects intact; empty scene renders safely |
| T11 | Reset | Default state restored regardless of preceding valid edit sequence |
| T12 | Orbit/zoom | Projected coordinates change, source geometry unchanged; outer camera unchanged |
| T13 | Projection oracle | Known points map to expected screen coordinates under at least 3 camera orientations |
| T14 | Clipping | Near-plane and extreme zoom cases produce no NaN/infinite geometry or visible spill into UI |
| T15 | Pick | Front-most object/face hit wins for overlapping objects; miss behaves as documented |
| T16 | UI stats | Dynamic model counts/selection ID change after actual edits; sentinel and screen meshes excluded |
| T17 | Persistence | Native tool edits survive save/reopen, then remain editable |
| T18 | Guardrails | Empty selection, invalid IDs, zoom limits and repeated subdivision handled safely |
| T19 | Runtime audit | No script auto-run, Python handlers/drivers, external execution or runtime file dependencies for strict tier |
| T20 | Reproducibility | Fresh build generates a valid artifact, test suite can run from documented commands |

If an alternative native operation has different legitimate topology semantics, document them and test its exact expected counts rather than forcing arbitrary counts. Include a regression case where an object has non-default topology and an edit does not rely on hardcoded cube vertices. Include multi-operation sequences and save/reopen after a topology edit.

### 9.2 Manual GUI tests

A real viewport is necessary for this section. If unavailable, mark UNVERIFIED, supply reproducible instructions, and do not claim full GUI acceptance.

1. Open deliverable with script auto-run disabled, no optional adapter loaded. Confirm monitor is visible and UI legible.
2. Use documented native controls to add a second cube and select it. Its outline and active ID change.
3. Transform the selected object, select a face, extrude, and observe geometry and statistics update.
4. Orbit the inner camera while outer scene remains fixed. Orbit the outer view separately to reveal the physical monitor.
5. If A1 claimed: trigger the native click tool, click different buttons, pick visible faces, click outside the monitor and test several supported outer views. Confirm correct hit behavior.
6. Undo a committed edit if supported, save, reopen, continue editing. Verify no Python script is necessary for strict tier.
7. Inspect native node groups and confirm core operations are implemented there.

### 9.3 Performance and robustness

Measure actual dependency-graph evaluation and, if GUI is available, end-to-end command latency. Use warmups and multiple repetitions; report median and p95, exact hardware/version and fixture sizes. Test initial cube, 8 objects, and progressively subdivided scenes up to documented limits. Set an aspirational target of <250 ms median for basic small-scene command evaluation and avoid long viewport stalls, but report measurements even if targets are missed. Headless evaluation time is not GUI interaction time. Do not invent benchmarks. If performance is poor, reduce face limit, simplify projected overlays and cache static UI geometry. Prefer reliable interactivity over huge scenes.

---

## 10. UX and final demo design

The first screen should immediately communicate “Blender inside Blender.” Have a default cube visible, obvious toolbar and clear control instructions in the README and preferably a nonintrusive scene text object or a Blender Text datablock. Make the outer monitor visually recognizable with a bezel and stand; do not cover the screen with decorative objects. Set the outer viewport's initial framing during build if feasible. If scene opens in an unexpected view, provide a deterministic shortcut or camera view instruction.

Use a clean default palette (e.g. background #202329, panel #2B2E34, viewport #383D45, selection #FF9A48). Use original or permitted fonts/assets, no copied screenshots as UI. Keep dynamic statistics visually aligned. A working native outliner can be capped at 8 visible objects, with scrolling optional. If native text rendering is unreliable, choose stable glyph meshes and dynamic digit geometry.

### Demo sequence (capture from actual working application)

- Start on a full-frame close-up of the inner Blender UI. It looks like a minimal modeler.
- Add a cube, select a face, extrude, and rotate it. Show the actual change in count and geometry.
- Orbit the inner model, then orbit the outer Blender viewport to reveal the entire monitor in 3D.
- Briefly show the Geometry Nodes graph implementing the commands and renderer.
- End on the monitor and a link to the reproducible source/artifact (if the human later publishes it).

If GUI recording is not possible, leave a shot list and an actual rendered still if available, not a fabricated demo video. Do not present a generated mockup as a screenshot.

Possible post, only after appropriate acceptance tests:

> built blender inside blender. the inner blender has its own scene, selection, mesh editing and perspective renderer. the whole engine is geometry nodes. python only generated the nodes. here it is extruding a cube inside a monitor inside blender.

If A2 is the best result, add “controlled via native node tools.” If B is used, add “a small Python input adapter forwards commands; modeling and projection run in nodes.” If only a prototype exists, say “prototype” and list the demonstrated operations instead of claiming a finished modeler.

Resume bullet template (replace placeholders with actual measured facts):

> Designed a self-contained 3D modeler running in Blender Geometry Nodes, implementing persistent mesh operations, virtual-camera projection, native picking and a geometry-rendered GUI; validated [actual test count] native regression cases and [actual performance metric] on [actual version/hardware].

---

## 11. Stretch goals in order of actual value

Only begin these after the core acceptance tests pass or are explicitly blocked and the artifact is preserved.

1. Add sphere/plane primitives and duplication, with stable object IDs.
2. Improve near-plane and viewport clipping and depth ordering.
3. Native mouse-driven gizmos or repeated discrete click transforms, if supported. Do not assume a node tool can act as a full modal operator.
4. Implement an actual per-pixel triangle rasterizer with depth testing and a measured resolution.
5. Export the inner model as ordinary Blender geometry using a native tool or documented separate export workflow.
6. Add a miniature node editor that stores a small node graph in native state and interprets a fixed set of mesh commands. Validate acyclic graph evaluation. This is a separate interpreter project, not required for v1.
7. Render a virtual monitor inside the inner model that displays a second calculator/modeler instance using the same pipeline. Be precise about whether it is a second independent instance, a shared view, or true self-hosting. Do not claim recursive self-hosting merely because an image is nested.

The final flex is not how many nodes were generated. It is how much real independent computation is running inside them.

## 12. Final handoff format

At the end, report succinctly:

- Path to the actual `.blend` and exact Blender version.
- One command to rebuild, one to run tests, and instructions to operate the inner UI.
- Tier achieved, supported features, failures and unverified items.
- Native test results and actual benchmark data, clearly distinguished from reference-only tests.
- Whether the GUI was tested, whether Python is required at runtime, and any limitations of visibility/picking/persistence.
- Location of actual preview media if produced.

Write `reports/feature-status.json` with entries containing `feature`, `status` (`pass`, `fail`, `unverified`, `not_implemented`), `evidence`, and `tier`. Include command output or fixture references for passes. A complete product cannot have unresolved core native state transitions or be represented by a visual-only scene. Do not conceal blockers. Do not imply continued work after the current execution session. Leave the project in a state another engineer can run, inspect, and extend immediately.

**Start implementing now. Inspect the actual environment first, then run the native feasibility gates. Produce files and test results, not another plan.**
