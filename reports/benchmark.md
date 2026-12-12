# Native evaluation timings

Blender 4.5.17 LTS (`2f5ec98689b8`) on Apple M5, 10 logical CPUs, 24 GiB, macOS 26.6 (arm64).

All values are milliseconds. Each column pair summarizes 40 trials after 6 warmups per fixture and operation. The p95 uses nearest rank. Model counts omit the metadata point.

| Fixture | Vertices | Faces | Move median | Move p95 | View median | View p95 |
| --- | ---: | ---: | ---: | ---: | ---: | ---: |
| Cube | 8 | 6 | 0.175 | 0.320 | 1.279 | 1.446 |
| 8 cubes | 64 | 48 | 0.172 | 0.212 | 1.337 | 1.482 |
| Cube subdivided 1× | 26 | 24 | 0.179 | 0.255 | 1.274 | 1.420 |
| Cube subdivided 2× | 98 | 96 | 0.177 | 0.210 | 1.396 | 1.532 |
| Cube subdivided 3× | 386 | 384 | 0.199 | 0.303 | 1.816 | 1.932 |
| Cube subdivided 4× | 1538 | 1536 | 0.344 | 0.446 | 3.773 | 4.031 |
| 7 mixed levels | 2000 | 1986 | 0.337 | 0.420 | 4.486 | 4.879 |

The **Move** test alternates commands 5 and 17 against the same source with `B2_ApplyCommand`. It checks that the active object's first vertex translates by exactly ±0.5 along X within 1e-5. The **View** test reads the carrier with `B2_Command_Read` and alternates a ±0.08 radian yaw offset before `B2_Render`. A projected triangle must change each time. This includes native clipping, projected fills, outlines and grid.

The timer starts before setting the input and ends after reading evaluated vertex and polygon counts. Each fixture runs the two node groups separately on a temporary modifier in background Blender. They exclude fixture construction, verification, persistent mesh copying, UI panels, monitor, event dispatch, undo, and GPU drawing. These results measure dependency graph evaluation only. They do not estimate end-to-end interaction latency.

Reproduce from the repository root with the pinned Blender on PATH.

```sh
blender -b --factory-startup --python-exit-code 1 --python tests/benchmark.py > reports/benchmark.log 2>&1
```
