# Execution and limits

## Request and permissions

The extension sends the raw request, recent turns and selected-object records to a local model. The [legacy grammar](../tests/regex_baseline.py) is only a test fixture. The installed extension excludes it. The proposal is a bounded list of typed effects. Each effect describes its write permission, read dependencies, units and required result. Other objects must stay unchanged.

| Effect | Scope and postcondition |
| --- | --- |
| move, scale | One target. Compare every world vertex against an offset or a uniform factor about its bounds centre. Preserve connectivity. |
| align | One target and an immutable reference. Translate on one axis so the near face of the axis-aligned bounds ends at the requested signed clearance. Keep both orthogonal coordinates. |
| copy | One new allocation per source and offset. Verify original connectivity and displacement. |
| box | One allocation above a named anchor, the combined bounds or each selected input. Fit the footprint or use equal sides. Check the bottom gap, centre, dimensions and corners. |
| join | Create a separate mesh. Check both original inputs and compare the union of vertex, undirected edge and oriented face multisets. Overlapping parts remain separate. |
| prune, weld | Remove points outside faces or merge coincident points. Check the face surface and requested cleanup. Use on surface assets only. |
| match | Compare against a selected reference. Split, snap and weld where measured evidence permits. Native Verify and an independent world-space correspondence and connectivity check must both pass. |
| inspect, measure | Read topology and bounds or calculate separation of two bounding boxes. The host computes axis gaps from native bounds. These distances are not closest surface distances. |
| ask | Stop with a message and no edit. |

The same contract accepts new combinations of independent effects. A target cannot simultaneously be a protected dependency. Conflicting writes require a follow-up. On a read/write conflict, the model can retry with a single allocation or ask. [Request checks](../extension/proposal.py) veto explicit contradictions such as unsupported operations, protected names, conflicting signs, counts, units or relative placements. These lexical checks do not emit a program. A second inference checks a nonempty pending plan for semantic agreement. It uses the same weights and can be wrong. On retry the checker can see resolved descriptions of the proposed effects.

## Execution

Stable integer handles are assigned in name order within a revision. A new handle becomes available only after successful allocation. AABB centres and bounds are in world metres. The source transform is captured separately in Blender units. Up is +Z, right is +X. Leftmost and rightmost use X centres, with ties rejected. A unique previous Apply can bind a follow-up when the selected result still matches its name, geometry and transform fingerprint. Names and fingerprints cannot distinguish identical replacements after reopening.

Each inference selects an operation and goal alias. A deterministic constraint solver calculates the arguments and reduces available actions to unsatisfied effects plus inspection, refusal and completion. Sometimes there is only one useful next edit. The model sees actual tool returns, measurements and errors. The initial reference verification is a diagnostic probe. A mismatch does not enter the committed program. The model receives the failed VM row and can choose a different operation from the new options. Unchanged repeated calls stop. Rejected outputs get a bounded correction. A turn allows ten tool decisions and one failed native action before stopping.

Wire format B2/1 uses the existing opcode, target, other, XYZ and scalar fields. Opcode 18 adds non-destructive Join. The VM reads selected inputs through Object Info. The extension issues typed calls and reads evaluated geometry and CPU attributes. It separately checks results, expected allocation counts, protected inputs and the accepted program digest. Apply replays the program and compares its mesh and trace before writing. Host work includes coordinate conversion and isolating material slots and data layers after shared transport. There is no alternate host mesh builder.

## Boundaries

Use one to four selected meshes with faces. Evaluated inputs are limited to 4,096 vertices and faces each and 16,384 corners. There are up to six proposal steps, eight resolved goals and sixteen retained instructions across preview turns. Loose edges and wire-only assets are outside the cleanup contract. Dependency-heavy inputs such as rigged, linked, parented or modified objects can be read-only. Multi-user materials, custom normals, complex attributes and all possible UV or group combinations have not been certified. Use a disposable copy for unfamiliar assets.

The model can ask an unnecessary question, propose the wrong tool or fail to reconcile a compound request. The deterministic checks cover explicit facts and supported mesh invariants. They cannot certify arbitrary instructions. Inspect the interpreted changes before applying. Reopening never runs stored requests automatically. Checkpoint version 4 requires the recorded proposal, revision, program and result digest. Discard older pending previews and plan again. Committed meshes remain ordinary Blender data.

The extension uses a loopback endpoint. Use a trusted local server. Saved files may contain prompt history, measurement records, proposals, emitted instructions and responses. Clear history in the sidebar when finished and inspect files before sharing. The launcher downloads weights separately. No cloud service is required after setup.
