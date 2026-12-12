# Curve to Tube · an uncapped endpoint was welded

[Issue #160113](https://projects.blender.org/blender/blender/issues/160113) describes a multi-spline profile that changes when Caps is enabled. [Asset PR #84](https://projects.blender.org/blender/blender-assets/pulls/84) separates the decisions for the start and end. It checks each realized custom cap for faces before enabling welding. It also corrects cap order. This is a reduced fixture built from first principles, using both upstream graphs without editing their internal nodes.

[Live fixture](../fixtures/tube.blend) · [Editable difference](../differences/tube-missing.difference.blend) · [Exact evaluation log](tube.log) · [Generator](../scripts/tube.py)

## Source identity

Both sources use `work/bundled/nodes/geometry_nodes_essentials.blend`. Blender reports CC0 – Public Domain on both assets. The generator checks each commit's Git LFS pointer against the size and SHA-256 below, downloads the media through the Blender project API and verifies the bytes before appending the group. The local ID names distinguish the two revisions. The source graphs remain editable.

| Revision | Nodes | Bytes | SHA-256 |
| --- | ---: | ---: | --- |
| [Parent fd26937c79842726b843953d8293d34c148dc653](https://projects.blender.org/blender/blender-assets/commit/fd26937c79842726b843953d8293d34c148dc653) | 617 | 887489 | `271744b2e20dd6ba0b9428ddd3acc61c4319695548aa7f3acd174ec1c950e402` |
| [Merged d14ab62af57d0901f3fc80ed95b48e27bdcecde8](https://projects.blender.org/blender/blender-assets/commit/d14ab62af57d0901f3fc80ed95b48e27bdcecde8) | 650 | 889640 | `ff740f8f0b756c8b50da90ea4375320f217f78d43dc115e4c9dfb440c37fe512` |

## Minimal input and objective result

Use Blender 5.3.1, build `6dba84d904e6`, with scripts disabled. A straight poly spline runs from (0,0,0) to (0,0,2). Its custom profile contains two closed triangles in the XY plane. The left triangle uses (−1,−0.5), (−0.09,0), (−1,0.5). The right uses (1,0.5), (0.09,0), (1,−0.5). The profile scale is 1. Resample and UV Map are off.

Open **Path • missing** in the modifier tab. Caps and Caps Merge are on. Caps Type is Custom, and both cap objects are empty. There are no cap faces to weld. Switch between the two Curve to Tube groups, or open the saved difference.

| Measurement | Parent | Fixed |
| --- | ---: | ---: |
| X coordinates near the axis at Z = 0 | 0 | −0.09 and +0.09 |
| X coordinates near the axis at Z = 2 | 0 | −0.09 and +0.09 |
| Connected components | 1 | 2 |
| Vertices / edges / faces | 10 / 17 / 6 | 12 / 18 / 6 |
| Endpoint gap | 0 | 0.18 |

The parent collapses the two inner tips into one vertex at each end. The fixed version retains the two independent surfaces. Bounds are identical. The sampled directed distances are approximately 0.09000 before → after and 0.04025 after → before. The component and coordinate checks use actual mesh data and do not depend on sampling.

## Cap controls and additional probes

Use the Outliner eyes to isolate one Path object at a time. The paths share a location. The modifier exposes the upstream Caps toggle, type, input sources and merge controls. Each side is tested on freshly loaded data.

- **Off** gives 12 vertices, 18 edges, 6 faces and two components on both revisions. **Flat** gives 12, 18, 10 and two components on both.
- **Valid** supplies two triangular faces per end, with inner tips at ±0.4 so the two pieces stay separate. Both outputs have ten faces. The sampled surfaces agree within 3.1 × 10⁻⁷. Connectivity differs, with six components before and two after. This is deliberately a surface-only control. Enable the components check if joining seams matters to the asset.
- **Start** and **End** supply only the named cap. The fixed output has two additional faces at the requested end and preserves the 0.18 gap at the other end. Both differ from the parent, which also reverses cap placement. The [probe manifests](../tests/probes) preserve these observations.
- **Round** exposed an additional difference with a circular profile, eight profile points, scale 1 and merging enabled. The parent has 66 vertices and 72 faces. The merged revision has 34 vertices and 40 faces. Maximum bounds delta is about 0.06766. This observation is separate from the three documented historical failures. It warrants review and is **not** scored as a passing round-cap control or attributed to a specific internal cause.

## Replay

From the regression folder, with the pinned binary on PATH, run the following commands. The first rebuilds the fixture over the network and asserts the endpoint measurements. The other commands work offline. A detected change returns 2.

```sh
blender -b --factory-startup -Y --python-exit-code 1 --python scripts/tube.py
python3 gn.py run cases/tube-missing.json --out runs/tube
python3 gn.py run tests/probes --out runs/probes
python3 gn.py run differences/tube-missing.difference.blend --out runs/replay
```

To rebuild offline from cached original source files, append `-- --source-dir /path/to/cache` to the first command and supply old.blend and new.blend with the pinned digests.
