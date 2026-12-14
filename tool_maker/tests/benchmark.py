"""A fixed-node comparator with identical collection extraction and pair kernels."""

import sys, statistics, json
from pathlib import Path

sys.path[:0] = [str(Path(__file__).resolve().parents[2]), str(Path(__file__).parent)]
from scene import *
from tool_maker.runtime import Kernel, compile_tool
from tool_maker.contract import EXAMPLES, OPS


def fixed(p, a, b):
    g = Kernel(
        "Fixed spatial check",
        {"Geometry": "GEOMETRY", "A": "COLLECTION", "B": "COLLECTION"},
        dict(Geometry="GEOMETRY"),
    )
    x, y, test = [OPS[k] for k in p["code"][:3]]
    left, lbad = g.feature("A", x)
    right, rbad = g.feature("B", y)
    rows = g.compare(left, right, test, 1.0, p["tolerance_m"])
    status = g.sel(g.any(lbad, rbad), 2, g.peak(rows, g.attr("tm_status")))
    failures = g.geo("SeparateGeometry", {0: rows, "Selection": g.eq(g.attr("tm_status"), 1)})
    highlight = g.evidence(failures, g.eq(test, OPS["overlap"]), 1.0)
    output = g.join(
        g.switch("GEOMETRY", g.eq(status, 1), g.empty(), highlight),
        rows,
        g.columns(g.line(1), tm_status=status),
    )
    tree = g.finish(dict(Geometry=output))
    ob = add(C.scene.collection, bpy.data.meshes.new("Fixed"))
    ob.modifiers.new("Fixed", "NODES").node_group = tree
    bind(ob, a, b)
    return ob


for kind, p in zip(("clearance", "rail"), EXAMPLES):
    for backend in (fixed, compile_tool):
        bpy.ops.wm.read_factory_settings(use_empty=True)
        a, b = inputs(kind)
        start = perf_counter()
        ob = backend(p, a, b)
        if backend == compile_tool:
            setport(ob, "Monitor", False)
        build = (perf_counter() - start) * 1000
        samples = []
        for i in range(46):
            obj = b.objects[0]
            t = perf_counter()
            if kind == "rail":
                obj.data.splines[0].points[-1].co.x = 2.6 if i % 2 else 3.0
            else:
                obj.location.x = 3.5 if i % 2 else 4.6
            C.view_layer.update()
            m = ob.evaluated_get(C.evaluated_depsgraph_get()).data
            result = m.attributes["tm_status"].data[0].value
            samples.append(1000 * (perf_counter() - t))
            assert result == i % 2 and bool(m.polygons) == bool(result)
        print(
            "PROFILE",
            kind,
            backend.__name__,
            dict(
                build_ms=round(build, 2),
                median_ms=round(statistics.median(samples[6:]), 3),
                nodes=sum(len(g.nodes) for g in bpy.data.node_groups),
            ),
        )
