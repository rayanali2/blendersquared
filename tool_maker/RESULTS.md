# Tool Maker checks

Blender 4.5.17 LTS (2f5ec98689b8), Apple M5, offline with script auto-run disabled.

## Rail coverage

The old graph passed when two sites relied on the same tip. The new graph marks that case Needs review, including across objects. Six focused cases passed. Distinct tips on one rail work in either direction, two candidates require review, and an unmatched site fails. The wider geometry suite passed 16 rail and 17 clearance cases. Limit the input collection to eligible rails. Proximity alone cannot establish ownership.

## Fixed Geometry Nodes comparison

Both graphs use the same spatial kernels. All 28 paired checks agreed on status, finding records and overlay geometry across seven cases and four workloads. The direct graph was faster in all four. Use a fixed graph for a single familiar check when latency matters. The VM lets the authoring tool supply different programs. No independent artist trial measured setup time or usability.

Median / p95 update time in milliseconds, monitor off, six warmups and 40 timed updates per row per implementation. N counts objects in each collection. These are single-machine observations.

| Check | N | Fixed nodes | VM |
| --- | ---: | ---: | ---: |
| Clearance | 1 | 0.770 / 1.146 | 3.465 / 4.089 |
| Clearance | 8 | 2.983 / 4.361 | 6.648 / 9.316 |
| Rail | 1 | 0.745 / 1.021 | 4.226 / 5.610 |
| Rail | 8 | 2.638 / 3.035 | 5.396 / 6.123 |

## Equipment access

Rebinding the unchanged clearance program to a service zone and cart produced Fail inside, Pass outside and Needs review for a missing binding. The saved file reopened in Fail and cleared after moving the cart. A separate oriented-box intersection test confirmed a false alarm at a vacant corner of a zone rotated 45°. The regression deliberately records that limitation. Use axis-aligned proxy boxes and inspect warnings before acting. This check cannot certify safe access.

## Reproduce from the repository root

Set BLENDER to the Blender 4.5.17 executable. The first command runs the automated geometry and extension tests. The second runs the comparison separately so CI does not depend on timing.

```sh
bash tool_maker/tests/check.sh
"$BLENDER" -b --factory-startup --offline-mode -Y --python-exit-code 1 -P tool_maker/tests/benchmark.py -- benchmark.json
```
