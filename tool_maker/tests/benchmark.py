"""Matched direct nodes vs VM. Compare records and every overlay face before timing."""

import sys, statistics, json
from pathlib import Path

sys.path[:0] = [str(Path(__file__).resolve().parents[2]), str(Path(__file__).parent)]
from scene import *
from tool_maker.runtime import Kernel, compile_tool
from tool_maker.contract import EXAMPLES, OPS


def fixed(p, a, b):
    g = Kernel(
        "Fixed spatial check",
        {
            "Geometry": "GEOMETRY",
            "A": "COLLECTION",
            "B": "COLLECTION",
            "Tolerance m": "FLOAT",
            "Metres per unit": "FLOAT",
        },
        dict(Geometry="GEOMETRY"),
    )
    x, y, test = [OPS[k] for k in p["code"][:3]]
    left, lbad = g.feature("A", x)
    right, rbad = g.feature("B", y)
    tol, scale = g.i["Tolerance m"], g.i["Metres per unit"]
    valid = g.both(
        g.cmp("GREATER_THAN", scale, 0, "FLOAT"),
        g.cmp("LESS_EQUAL", scale, 3e38, "FLOAT"),
        g.cmp("GREATER_EQUAL", tol, 0, "FLOAT"),
        g.cmp("LESS_EQUAL", tol, 10, "FLOAT"),
    )
    bad = g.any(lbad, rbad, g.bool("NOT", valid))
    scale = g.switch("FLOAT", valid, 1.0, scale)
    rows = g.compare(left, right, test, scale, g.switch("FLOAT", valid, 0.0, tol))
    rows = g.store(g.switch("GEOMETRY", bad, rows, g.empty()), "tm_finding", 1)
    status = g.sel(bad, 2, g.peak(rows, g.attr("tm_status")))
    failures = g.geo("SeparateGeometry", {0: rows, "Selection": g.eq(g.attr("tm_status"), 1)})
    highlight = g.store(g.evidence(failures, g.eq(test, OPS["overlap"]), scale), "tm_finding", 0)
    output = g.join(
        g.switch("GEOMETRY", g.eq(status, 1), g.empty(), highlight),
        rows,
        g.columns(g.line(1), tm_status=status),
    )
    ob = add(C.scene.collection, bpy.data.meshes.new("Fixed"))
    ob.modifiers.new("Fixed", "NODES").node_group = g.finish(dict(Geometry=output))
    bind(ob, a, b)
    return ob


def evaluate(ob, expected):
    C.view_layer.update()
    m = ob.evaluated_get(C.evaluated_depsgraph_get()).data
    assert m.attributes["tm_status"].data[0].value == expected
    assert bool(len(m.polygons)) == (expected == 1)
    return m


def signature(m):
    def xyz(i):
        return tuple(round(x, 5) for x in m.vertices[i].co)

    rows = []
    for i in range(len(m.vertices)):
        if "tm_finding" in m.attributes and m.attributes["tm_finding"].data[i].value:
            rows.append(
                (
                    xyz(i),
                    *(
                        round(m.attributes["tm_" + k].data[i].value, 5)
                        for k in ("a", "b", "status", "observed", "required")
                    ),
                )
            )
    return sorted(rows), sorted(tuple(xyz(i) for i in f.vertices) for f in m.polygons)


def trial(kind, p, n, backend):
    bpy.ops.wm.read_factory_settings(use_empty=True)
    a, b = inputs(kind)
    x, y = a.objects[0], b.objects[0]
    rail = kind == "rail"
    for i in range(1, n):
        if rail:
            mesh(a, f"site{i}", [(10 * i, 0, 0)])
            path(b, f"line{i}", [[(10 * i, 0, 0), (10 * i + 3, 0, 0)]])
        else:
            box(a, f"zone{i}", (10 * i, 0, 0), (1, 1, 1))
            box(b, f"stop{i}", (10 * i + 2, 0, 0), (1, 1, 1))
    t = perf_counter()
    ob = backend(p, a, b)
    if backend == compile_tool:
        setport(ob, "Monitor", False)
    setport(ob, "Metres per unit", 1.0)
    setport(ob, "Tolerance m", p["tolerance_m"])
    build = 1000 * (perf_counter() - t)

    def edit(fail):
        if rail:
            y.data.splines[0].points[-1].co.x = 2.6 if fail else 3.0
        else:
            y.location.x = 3.5 if fail else 4.6

    results = {}

    def record(label, want):
        results[label] = signature(evaluate(ob, want))

    edit(1)
    record("fail", 1)
    setport(ob, "Tolerance m", 0.5)
    record("changed tolerance", 0)
    setport(ob, "Tolerance m", p["tolerance_m"])
    setport(ob, "Metres per unit", 0.2 if rail else 0.02)
    record("changed scale", 0)
    setport(ob, "Metres per unit", 0.0)
    record("invalid", 2)
    setport(ob, "Metres per unit", 1.0)
    setport(ob, "B", None)
    record("missing binding", 2)
    bind(ob, a, b)
    edit(0)
    record("pass", 0)
    if rail:
        y.data.splines[0].points[-1].co.x = 0.05
        record("ambiguous", 2)
    else:
        setport(ob, "B", a)
        record("ambiguous", 2)
        bind(ob, a, b)
    timings = []
    for i in range(46):
        t = perf_counter()
        edit(i % 2)
        evaluate(ob, i % 2)
        timings.append(1000 * (perf_counter() - t))
    return results, dict(
        backend=backend.__name__,
        build_ms=round(build, 3),
        median_ms=round(statistics.median(timings[6:]), 3),
        p95_ms=round(sorted(timings[6:])[37], 3),
        samples_ms=[round(t, 4) for t in timings[6:]],
    )


summary = []
for kind, p in zip(("clearance", "rail"), EXAMPLES):
    for n in [1, 8]:
        pair = [
            trial(kind, p, n, f)
            for f in ([fixed, compile_tool] if n == 1 else [compile_tool, fixed])
        ]
        for label in pair[0][0]:
            assert pair[0][0][label] == pair[1][0][label], (kind, n, label)
        for results, metrics in pair:
            record = dict(kind=kind, objects_per_slot=n, parity=list(results), **metrics)
            summary.append(record)
            print(
                "MATCH",
                kind,
                n,
                metrics["backend"],
                metrics["median_ms"],
                metrics["p95_ms"],
                flush=True,
            )
if "--" in sys.argv:
    Path(sys.argv[-1]).write_text(json.dumps(summary, indent=2))
