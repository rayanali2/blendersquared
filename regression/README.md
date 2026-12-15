# Blender² · Geometry Nodes Regression

Compare two versions of a Geometry Nodes asset on the same saved scene. Keep the modifier inputs, frame and stack intact. Inspect any change in an editable Blender file. The existing monitor demo stays on its original Blender 4.5.17 runtime. Use **stock Blender 5.3.1** for this suite.

[Installable extension](gn_regression.zip) · [Open the endpoint repro](differences/tube-missing.difference.blend) · [Verification log](reports/verification.log) · [Results JSON](differences/summary.json)

![Actual Blender review scene. The cyan wire converges on the welded vertex and the two solid profile halves keep their gap.](reports/tube-review.png)

## Try it

From this directory run `python3 gn.py open` to inspect the Tube difference, or `python3 gn.py verify` for a full offline self-test. The wrapper finds the local workspace build on the test Mac. Elsewhere set **BLENDER** to the absolute executable or put the correct blender on PATH. The tested binary is **5.3.1**, build **6dba84d904e6**, macOS arm64, from the [official archive](https://download.blender.org/release/Blender5.3/). The Apple Silicon DMG was checked against its published SHA-256. Python 3.10+ suffices for the wrapper. The extension and direct command only need Blender.

```sh
python3 gn.py run
python3 gn.py run cases/tube-missing.json --out runs/tube
python3 gn.py run differences/tube-missing.difference.blend --out runs/replay
python3 gn.py verify
```

The first three commands return **2** when they catch the historical changes. Verify returns **0** when all expected outcomes, signatures and input hashes match. The runner never consults the expected field to decide an outcome. To run directly with Blender on PATH use the following command.

```sh
blender -b --factory-startup -Y --python-exit-code 1 --python extension/runner.py -- cases --out runs
```

## What the suite caught

The default suite has **three differences and eight passing controls**. Old is the broken revision. New is its upstream fix. Distances below estimate directed surface discrepancies in local Blender units. Each repro links to the original input, graph IDs and evaluated snapshots together in one file.

| Repro | Observed result | Before → after | After → before |
| --- | --- | ---: | ---: |
| [Curve to Tube](differences/tube-missing.difference.blend) · [PR 84](reports/tube.md) | Two uncapped triangular profiles were welded into one component. Fixed output restores two and a gap of 0.18. | 0.09000 | 0.04025 |
| [Array](differences/third.difference.blend) · [PR 66](reports/third.md) | Four copies on a single cyclic spline occupied three distinct centers. Fixed output has four. Both have 32 vertices and 24 faces. | 1.53073 | 2.68224 |
| [MolecularNodes Centre on Selection](differences/independent.difference.blend) · [PR 611](reports/independent.md) | Two translated tetrahedra had centroids (6, 2, 0) and (−4, 0, 2). The fix centers each on the origin. Both have 8 vertices and 8 faces. | 6.32456 | 4.98112 |

Passing controls cover caps off, flat caps, separated valid custom caps, Array Per Curve, already centered MolecularNodes input, unchanged output, reordered vertices and linear subdivision. The valid custom caps agree as surfaces but their seam connectivity changes. The [one-ended and round-cap probes](tests/probes) are separate from the scored suite. Round caps also changed under the pinned settings, an observation that still needs upstream assessment. The [endpoint log](reports/endpoints.log) records both cap positions and uncapped tip coordinates.

## Blender extension

1. In Blender 5.3.1 open Preferences → Get Extensions → menu → Install from Disk. Choose **gn_regression.zip**. Use the 3D View sidebar (N) → **GN Tests**. The tests installed it in a disposable user profile. No changes to your usual Blender extension list are required to inspect the files.
2. For the packaged suite, set **Suite** to the directory containing this README and press **Run Suite**. It compares the saved cases in a separate stock Blender process. The panel lists changed cases. Select one and use **Open Difference**. The current file stays open.
3. For your own test, append the two groups into one file with distinct names. Assign one to a static mesh-output modifier. Select the object and a new suite folder, choose a case name, modifier, before/after groups and tolerances, then **Capture Case**. The capture saves a separate fixture and JSON. It refuses an existing name. Re-capture under a new name after changing the source scene.
4. After review use **Accept Intentional Change** only for an intended difference. Confirm the checkbox in the dialog. This writes the measured signature into that case's JSON, leaving both revisions and the fixture untouched. Re-run to verify. Changed files invalidate the pending review. A different build, case configuration, input signature or evaluated mesh hash requires a fresh review. Remove accepted_signature to revoke approval.

![GN Tests sidebar after capturing a case and running the installed extension](reports/sidebar.png)

The CLI and extension both use [extension/runner.py](extension/runner.py). Extension output goes to reports/extension/ under the chosen suite. CLI output defaults to runs/. Both create summary.json plus one .difference.blend per unaccepted change. Reusing a folder replaces the corresponding output. Only the current summary identifies live failures.

## Case contract

```json
{
  "fixture": "../fixtures/tube.blend",
  "object": "Path • missing",
  "modifier": "Tube",
  "old": "Curve to Tube fd26937c",
  "new": "Curve to Tube d14ab62a",
  "frame": 1,
  "samples": 4096,
  "tolerances": {"distance": 0.00001, "bounds": 0.00001},
  "checks": ["components"]
}
```

Fixture paths are relative to the JSON. The runner opens the original file afresh for each variant with auto-execution disabled, checks unique group IDs and matching socket identifiers, names, directions, types and order, and checks the saved input properties across the swap. The target stays in its original position in the modifier stack. The comparison uses the full evaluated mesh in object-local space at the selected frame. The bundled fixtures have no add-on dependency. Keep any external dependencies available for your own captures.

**Exit codes** are 0 for clean or reviewed output, 2 for a detected change and 3 for case errors. The report distinguishes missing_dependency, incompatible_sockets, evaluation_error and invalid_case. A missing active group output and a disabled modifier are errors. A Blender startup or CLI failure can return 1 or another process code. Use a dedicated output directory.

**Comparison.** One empty mesh and one nonempty mesh differ. Two empty meshes pass. Nonempty output without any usable surface on either side is unsupported. For two surfaces the runner checks component-wise bounding-box deltas, then queries the other triangle BVH at every used vertex and at a seeded, stratified set of area-weighted barycentric samples. It repeats in reverse. The larger directed maximum is an estimate, with no guarantee of finding an arbitrarily small defect. Counts are diagnostics. Optional components compares exact edge-connected island counts, including isolated vertices. The controls exercise a preceding Array modifier, two non-default GN inputs and a change from 16 to 52 vertices without changing the surface.

**Inspection.** Cyan lines trace the old output. The solid mesh is the new output. Red and amber markers show displaced before and after corners. If only interior samples differ, the affected triangle corners provide context. Component, empty and bounds discrepancies can mark an entire mesh. The point mask gn_changed remains editable. Large displays limit markers to 400 and wire segments to 30,000. Both full mesh snapshots remain in the review collection. Unhide the input in the Outliner to edit the original stack. GN Regression • replay.json in Blender's Text Editor contains the replay case and measurements. Run the .blend through the CLI to recompute using its live groups. Editing only a baked snapshot has no effect on replay.

## Rebuild and evidence

- See [Tube](reports/tube.md), [Array](reports/third.md) and [MolecularNodes](reports/independent.md) for commit links, file digests, attribution, native tests and online or cached rebuild commands. The [MolecularNodes license](fixtures/LICENSE-MolecularNodes.txt) accompanies its editable data. The Blender Essentials groups carry CC0 metadata.
- Recreate synthetic controls with `blender -b --factory-startup -Y --python-exit-code 1 --python scripts/controls.py`. Regenerate the default reviewed examples with `python3 gn.py run --out differences` (expected exit 2).
- Rebuild and validate the add-on with `sh scripts/package.sh --gui` on macOS or Linux. Set BLENDER if needed. Omit --gui for headless testing. The script installs only in a temporary profile. [Package tests](reports/package.log) cover capture, opening a comparison in a child process, stale approvals, explicit confirmation and rerunning. [GUI tests](reports/gui.log) cover reopening a difference, capture and the asynchronous suite in a real window. Approval was exercised through the operator API. Log paths and archived summary paths are normalized for portability.
- [Verification](reports/verification.log) covers all 11 default cases, six error/empty fixtures, three additional cap probes and six independent replays of fresh and packaged failures. It checks byte-for-byte preservation of the fixtures, case files and existing repros. Signatures are specific to the tested build.

**Scope.** Static evaluated mesh surfaces only. Realize instances in the graph when needed. No simulation baking, cross-version certification, material or attribute equivalence, automatic reduction or C++ component. No external maintainer pilot has been conducted. [Pilot worksheet](reports/pilot.md) is empty.
