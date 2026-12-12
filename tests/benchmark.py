"""Headless depsgraph latency benchmark. Run on factory startup."""
import math
import platform
from pathlib import Path
from statistics import median
import subprocess
import sys
from time import perf_counter_ns

import bpy

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))
from src import commands, renderer
from src.nodes import Graph
from tests.engine_check import Harness, attr, check, topology

WARM, REPS = 6, 40
SCENES = [
    ("Cube", [1], 8),
    ("8 cubes", [1]+[2]*7, 64),
    *[(f"Cube subdivided {i}×", [1]+[9]*i, 6*4**i+2) for i in range(1,5)],
    # 1538 + 386 + 26 + 26 + 8 + 8 + 8, hitting the vertex budget exactly.
    ("7 mixed levels", [1]+[9]*4+[2]+[9]*3+[2,9,2,9,2,2,2], 2000),
]


def host():
    if platform.system() == "Darwin":
        def sysctl(key):
            return subprocess.check_output(["sysctl", "-n", key], text=True).strip()
        chip = sysctl("machdep.cpu.brand_string")
        cpus = sysctl("hw.logicalcpu")
        ram = int(sysctl("hw.memsize")) / 2**30
        os_ver = subprocess.check_output(["sw_vers", "-productVersion"], text=True).strip()
        return f"{chip}, {cpus} logical CPUs, {ram:g} GiB, macOS {os_ver} ({platform.machine()})"
    return f"{platform.processor()} {platform.platform()}"


def projection():
    g = Graph("Benchmark viewport", {"Geometry":"GEOMETRY","Offset":"FLOAT"}, {"Geometry":"GEOMETRY"})
    read = g.call("B2_Command_Read",{"Geometry":g.i["Geometry"]}).outputs
    args = {k:read[k] for k in renderer.SCENE}
    args["Yaw"] = g.math("ADD", args["Yaw"], g.i["Offset"])
    return g.finish({"Geometry":g.call("B2_Render",args).outputs[0]})


def series(h, tree, parameter, values):
    """Modify one input on the same source, then read and validate real outputs."""
    h.mod.node_group = tree
    key = tree.interface.items_tree[parameter].identifier
    samples = []
    is_edit = parameter == "Command"
    src = h.obj.data
    if is_edit:
        active = check(src)["active"]
        point = attr(src, "object").index(active)
        center_x = src.vertices[point].co.x
    previous = None
    for i in range(WARM + REPS):
        value = values[i % 2]
        start = perf_counter_ns()
        h.mod[key] = value
        h.obj.update_tag()
        dg = bpy.context.evaluated_depsgraph_get()
        out = h.obj.evaluated_get(dg).data
        nverts, nfaces = len(out.vertices), len(out.polygons)
        elapsed = (perf_counter_ns()-start)/1e6
        # Do not time Python inspection. A cached previous result fails these checks.
        if is_edit:
            x = out.vertices[point].co.x
            assert abs(x - center_x - (0.5 if value == 5 else -0.5)) < 1e-5
            assert nverts == len(src.vertices) and nfaces == len(src.polygons)
            signature = x
        else:
            triangle = next(p for p in out.polygons if len(p.vertices)==3)
            signature = tuple(round(c,5) for c in triangle.center)
            assert nfaces > 0 and nverts > 0
        assert signature != previous, (parameter, i, signature)
        previous = signature
        if i >= WARM:
            samples.append(elapsed)
    print(parameter, "ms", " ".join(f"{x:.4f}" for x in samples), flush=True)
    return median(samples), sorted(samples)[math.ceil(.95*REPS)-1]


def main():
    print("Build", bpy.app.version_string, bpy.app.build_hash.decode(), host())
    edit = commands.build()
    renderer.build()
    render = projection()
    rows = []
    for label, steps, n in SCENES:
        h = Harness(edit)
        try:
            for cmd in steps:
                carrier = h.step(cmd)
            check(carrier)
            vertices, edges, faces = topology(carrier)
            assert vertices == n
            print(label, vertices, "V", edges, "E", faces, "F")
            move = series(h, edit, "Command", (5,17))
            view = series(h, render, "Offset", (.08,-.08))
            row = f"| {label} | {vertices} | {faces} | " + " | ".join(f"{x:.3f}" for x in (*move,*view)) + " |"
            rows.append(row)
            print(row)
        finally:
            h.close()
    report = f"""# Native evaluation timings

Blender {bpy.app.version_string} (`{bpy.app.build_hash.decode()}`) on {host()}.

All values are milliseconds. Each column pair summarizes {REPS} trials after {WARM} warmups per fixture and operation. The p95 uses nearest rank. Model counts omit the metadata point.

| Fixture | Vertices | Faces | Move median | Move p95 | View median | View p95 |
| --- | ---: | ---: | ---: | ---: | ---: | ---: |
{chr(10).join(rows)}

The **Move** test alternates commands 5 and 17 against the same source with `B2_ApplyCommand`. It checks that the active object's first vertex translates by exactly ±0.5 along X within 1e-5. The **View** test reads the carrier with `B2_Command_Read` and alternates a ±0.08 radian yaw offset before `B2_Render`. A projected triangle must change each time. This includes native clipping, projected fills, outlines and grid.

The timer starts before setting the input and ends after reading evaluated vertex and polygon counts. Each fixture runs the two node groups separately on a temporary modifier in background Blender. They exclude fixture construction, verification, persistent mesh copying, UI panels, monitor, event dispatch, undo, and GPU drawing. These results measure dependency graph evaluation only. They do not estimate end-to-end interaction latency.

Reproduce from the repository root with the pinned Blender on PATH.

```sh
blender -b --factory-startup --python-exit-code 1 --python tests/benchmark.py > reports/benchmark.log 2>&1
```
"""
    (ROOT / "reports" / "benchmark.md").write_text(report)
    print("PASS", len(rows), "fixtures", flush=True)


if __name__ == "__main__":
    main()
