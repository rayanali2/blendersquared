# A sign error in MolecularNodes

[Brady Johnston's MolecularNodes PR #611](https://github.com/BradyAJohnston/MolecularNodes/pull/611) fixed **Centre on Selection** on September 19, 2024. Its [upstream regression test](https://github.com/BradyAJohnston/MolecularNodes/blob/32a2ad8d09b9635530d64d45c946266f12520cda/tests/test_nodes_geometry.py) checks that each group's centroid goes to the origin. This fixture isolates that invariant using two synthetic tetrahedra. It needs neither an add-on nor upstream example data.

## What the revisions do

In the [parent revision](https://github.com/BradyAJohnston/MolecularNodes/tree/7fe5e54243a0b70b37731f6f108e7e6574127980), the captured centroid feeds the offset on Set Position directly. For a vertex at **p** in a group with centroid **c**, this yields **p + c**. The resulting centroid is **2c**. The [fix](https://github.com/BradyAJohnston/MolecularNodes/commit/32a2ad8d09b9635530d64d45c946266f12520cda) connects the negated vector to that input, yielding **p − c** and moving the centroid to the origin.

The [fixture](../fixtures/independent.blend) contains both upstream groups and their own Centroid dependencies. Each adapter forwards the input geometry and Selection, supplies the point integer attribute `chain_id` to Group ID, and returns the output geometry. Both adapters use the same identifiers for Geometry input (`Socket_0`), Selection input (`Socket_1`) and Geometry output (`Socket_2`). The upstream links remain intact. Suffixes identify the source commit on each imported node tree.

## Verified in Blender 5.3.1

The [generator](../scripts/independent.py) saved and reopened the fixture on stock Blender build `6dba84d904e6` with script auto-execution disabled. It swapped both node groups into each object's Nodes modifier and checked the evaluated vertex coordinates and centroids against the equations above to within 0.00001. Every output had 8 vertices, 12 edges and 8 faces. Counts alone miss this error. See the [run log](independent.log).

| Case and group | Input centroid | MN611 Before | MN611 Fixed |
|---|---|---|---|
| [Translated](../cases/independent.json), 1 | (3, 1, 0) | (6, 2, 0) | (0, 0, 0) |
| Translated, 2 | (−2, 0, 1) | (−4, 0, 2) | (0, 0, 0) |
| [Centred control](../cases/independent-control.json), 1 and 2 | (0, 0, 0) | (0, 0, 0) | (0, 0, 0) |

These are object-local coordinates. The control uses the very same two revisions. Its zero-centred tetrahedra have zero offset in either graph, so the comparison must pass. The control object sits five units away along world −Y for inspection.

## Rebuild and verify

From the `regression` directory with Blender 5.3.1 on PATH, run

```sh
blender -b --factory-startup --disable-autoexec --python-exit-code 1 --python scripts/independent.py > reports/independent.log 2>&1
```

This fetches two pinned Blender 4.2 libraries into a temporary directory, verifies their SHA-256 digests before appending the relevant trees, and regenerates the scene and cases. For an offline rebuild, append `-- --source-dir /path/to/cache` before the redirection, with the following inputs in that directory. Running the existing cases requires no downloads.

| Source asset | SHA-256 |
|---|---|
| [old.blend](https://raw.githubusercontent.com/BradyAJohnston/MolecularNodes/7fe5e54243a0b70b37731f6f108e7e6574127980/molecularnodes/assets/MN_data_file_4.2.blend) | `b0fddc998abeb4a3a5da601a51807dda41d46ff5789ff0936097e17b6cf10f69` |
| [new.blend](https://raw.githubusercontent.com/BradyAJohnston/MolecularNodes/32a2ad8d09b9635530d64d45c946266f12520cda/molecularnodes/assets/MN_data_file_4.2.blend) | `e1e33e396ae6118babcccc7cc13aa92657e1cdd6647f6b1f9240c329ea594bb4` |

## Attribution and source

Original 2024 Geometry Nodes groups by Brady Johnston and MolecularNodes contributors. The [upstream LICENSE](https://github.com/BradyAJohnston/MolecularNodes/blob/32a2ad8d09b9635530d64d45c946266f12520cda/LICENSE) at both revisions contains GNU GPL version 3. A [verbatim copy](../fixtures/LICENSE-MolecularNodes.txt) accompanies the editable fixture. The [package metadata](https://github.com/BradyAJohnston/MolecularNodes/blob/32a2ad8d09b9635530d64d45c946266f12520cda/pyproject.toml) also lists MIT. This fixture follows the repository's GPLv3 license file. The local changes dated December 12, 2026 consist of the extraction, tree naming, adapters, test objects and cases. The generator and editable fixture are supplied under GPLv3 without warranty.
