# Blender Essentials Array on a single cyclic curve

[Blender issue 158103](https://projects.blender.org/blender/blender/issues/158103) reports four copies appearing in only three distinct locations. The [upstream fix](https://projects.blender.org/blender/blender-assets/pulls/66) standardizes single-curve behavior when **Per Curve** is off. The [Blender review](https://projects.blender.org/blender/blender/pulls/158852) discusses the remaining limitations with multiple curves. This test addresses one cyclic spline only.

## Revisions and provenance

Both revisions come from `work/bundled/nodes/geometry_nodes_essentials.blend` in the Blender project’s [blender-assets repository](https://projects.blender.org/blender/blender-assets). The older commit is the direct parent of the fix. The two files identify their Array assets as CC0 – Public Domain.

| Source | Git LFS SHA-256 | Bytes | Nodes | Links |
| --- | --- | ---: | ---: | ---: |
| [Parent 5fd9e49e](https://projects.blender.org/blender/blender-assets/commit/5fd9e49e446cc79e63700bfc69509f0f1a0c8317) | `cbc6548b13c5dd140820c606ed8d8c89ea10bea2764b232744157792c797e80c` | 866397 | 360 | 491 |
| [Fix 03934af3](https://projects.blender.org/blender/blender-assets/commit/03934af3b06d68016917e0cfdac343fa6e8fdaba) | `ac31feb95c864e62a6f82d84487a12a84464e33770f7aceb3de2224f015b4da2` | 855273 | 365 | 497 |

The [generator](../scripts/third.py) verifies the pinned file size and SHA-256 before appending each upstream Array tree. It renames each tree by commit and pins it with a fake user. The original graphs run directly in the modifier without an adapter. All 36 interface sockets match in direction, identifier, data type and name.

## What the fixture tests

In [third.blend](../fixtures/third.blend), each side-0.5 cube has an Array modifier named **Nodes**. A cyclic, eight-point poly spline of radius 3 supplies the guide. Both cases use shape **Curve**, count 4, **Realize Instances** on and **Align Rotation** off. The control and its guide share a world offset of −8 along Y for visual separation. All reported coordinates are local to their respective cubes.

| Case | Setting | Before | Fixed | Expected |
| --- | --- | --- | --- | --- |
| [Cyclic](../cases/third.json) | Per Curve off | 3 distinct centers | 4 distinct centers | different |
| [Per Curve](../cases/third-control.json) | Per Curve on | 4 distinct centers | Same 4 centers | pass |

After reopening the fixture, Blender 5.3.1 (`6dba84d904e6`) evaluated 32 vertices, 48 edges, 24 quads and four disconnected components in all four runs. On the failing input, two components share the center (3, 0, 0). The other two centers are approximately (−1.4142, ±2.4142, 0). The fixed graph and both controls place one cube at each of (±3, 0, 0) and (0, ±3, 0). A component count alone misses the defect. The local X minimum changes from approximately −1.6642 to −3.25.

The generator checks connected components, cube extents and center positions within 0.00001 units. It also verifies that swapping the modifier preserves the guide object and every configured input. See [the native evaluation log](third.log).

## Rebuild

Run from the regression directory with Blender 5.3.1 on PATH. This replaces only the fixture and its two case manifests.

```sh
blender -b --factory-startup --disable-autoexec --python-exit-code 1 --python scripts/third.py
```

The default command requests both the Git LFS pointers and the corresponding media from the pinned upstream commits. For an offline rebuild, put the [parent file](https://projects.blender.org/api/v1/repos/blender/blender-assets/media/work/bundled/nodes/geometry_nodes_essentials.blend?ref=5fd9e49e446cc79e63700bfc69509f0f1a0c8317) and [fixed file](https://projects.blender.org/api/v1/repos/blender/blender-assets/media/work/bundled/nodes/geometry_nodes_essentials.blend?ref=03934af3b06d68016917e0cfdac343fa6e8fdaba) in one directory as `old.blend` and `new.blend`. Append `-- --source-dir /path/to/directory` to the command. The finished fixture is self-contained and needs neither the source directory nor a network connection to run.
