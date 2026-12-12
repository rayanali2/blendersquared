"""Composable tools. The target is read only, never substituted for the input."""

from cpu import G
from sensor import GEO, summary, focus, allof
import tensor
from eyes import statistic, size


def dispatch():
    g = G(
        "AG Tools",
        dict(Geometry=GEO, Target=GEO, Opcode="INT", Handle="INT"),
        dict(Geometry=GEO, Valid="BOOLEAN"),
    )
    s, t, op = g.i["Geometry"], g.i["Target"], g.i["Opcode"]
    n = g.node("GeometryNodeInputMeshEdgeNeighbors").outputs["Face Count"]
    cut = g.node(
        "GeometryNodeSplitEdges",
        {"Mesh": s, "Selection": g.cmp("GREATER_THAN", n, 2)},
        "Separate high-incidence edges",
    ).outputs[0]
    avg = g.node(
        "GeometryNodeBlurAttribute", dict(Value=g.pos, Iterations=1), data_type="FLOAT_VECTOR"
    ).outputs[0]
    # Break ties toward each local fan after splitting a nonmanifold junction.
    p = g.vec("ADD", g.pos, g.vec("SCALE", g.vec("SUBTRACT", avg, g.pos), 0.0005))
    near = g.node(
        "GeometryNodeProximity", dict(Geometry=t, **{"Sample Position": p}), target_element="POINTS"
    ).outputs["Position"]
    distance = g.vec("DISTANCE", near, g.pos)
    shift = allof(
        g,
        g.cmp("GREATER_THAN", distance, 0.001, "FLOAT"),
        g.cmp("LESS_EQUAL", distance, 0.250001, "FLOAT"),
    )
    snap = g.node(
        "GeometryNodeSetPosition",
        dict(Geometry=s, Selection=shift, Position=near),
        "Project marked vertices",
    ).outputs[0]
    weld = g.node(
        "GeometryNodeMergeByDistance",
        dict(Geometry=s, Distance=0.00005),
        "Coincident vertices only",
    ).outputs[0]
    edit = tensor.choose(g, GEO, op, [s, s, cut, snap, weld, s, s], "Typed geometry operation")
    ok = allof(
        g,
        g.eq(g.i["Handle"], 1),
        g.cmp("GREATER_EQUAL", op, 1),
        g.cmp("LESS_EQUAL", op, 6),
        g.cmp("LESS_EQUAL", size(g, s)["Face Count"], 4096),
        g.cmp("LESS_EQUAL", size(g, s)["Point Count"], 4096),
        g.cmp("LESS_EQUAL", size(g, s)["Face Corner Count"], 16384),
    )
    candidate = g.switch(GEO, ok, s, edit)
    ok = g.both(ok, g.cmp("LESS_EQUAL", size(g, candidate)["Point Count"], 4096))
    return g.finish(dict(Geometry=g.switch(GEO, ok, s, candidate), Valid=ok))


def verify():
    g = G("AG Verify", dict(Geometry=GEO, Target=GEO), dict(Pass="BOOLEAN"))
    s, t = g.i["Geometry"], g.i["Target"]
    a, b = summary(g, s), summary(g, t)
    scan = focus(g, s, t)
    same = [g.eq(a[k], b[k]) for k in ["V", "E", "F", "Islands", "Boundary", "Branch"]]
    # Additional face-center and edge-midpoint probes catch many wiring errors.
    for domain in ["EDGE", "FACE"]:

        def points(obj):
            return g.node("GeometryNodeMeshToPoints", {"Mesh": obj}, mode=domain + "S").outputs[0]

        pa, pb = points(s), points(t)
        for x, y in [(pa, pb), (pb, pa)]:
            d = g.node("GeometryNodeProximity", dict(Geometry=y), target_element="POINTS").outputs[
                "Distance"
            ]
            same.append(
                g.cmp(
                    "LESS_EQUAL",
                    statistic(g, x, d, "Independent " + domain + " deviation")["Max"],
                    0.001,
                    "FLOAT",
                )
            )
    ok = allof(
        g, *same, scan["Valid"], scan["Unique"], g.cmp("LESS_EQUAL", scan["Delta"], 0.001, "FLOAT")
    )
    return g.finish(dict(Pass=ok))
