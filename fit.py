"""Native, carrier-local panel primitives and independent fit checks.

7 adds a base, 8 adds the X pair and 9 adds the Y pair. The source's AABB
is measured each time. Geometry is the separate workpiece, never the source.
"""

import bpy
from cpu import G
from eyes import size, statistic, supported

T = 0.1
EPS = 2e-5
GEO = "GEOMETRY"
SCALAR = "FLOAT"
VEC = "VECTOR"
BOOL = "BOOLEAN"


def xyz(g, vector):
    return tuple(g.node("ShaderNodeSeparateXYZ", {0: vector}).outputs)


def bounds(g, mesh):
    box = g.node("GeometryNodeBoundBox", {"Geometry": mesh, "Use Radius": False}).outputs
    return box["Min"], box["Max"]


def minimum(g, field, threshold):
    return g.cmp("GREATER_EQUAL", field, threshold, SCALAR)


def maximum(g, field, threshold):
    return g.cmp("LESS_EQUAL", field, threshold, SCALAR)


def limits():
    g = G("AG Fit Limits", dict(Scope=GEO, Clearance=SCALAR), dict(Valid=BOOL))
    scope, clearance = g.i["Scope"], g.i["Clearance"]
    low, high = bounds(g, scope)
    extents = xyz(g, g.vec("SUBTRACT", high, low))
    counts = size(g, scope)
    valid = g.both(
        g.call("AG Mesh Limits", {"Geometry": scope}).outputs["Valid"],
        g.cmp("LESS_EQUAL", counts["Face Count"], 4096),
        g.cmp("LESS_EQUAL", counts["Face Corner Count"], 16384),
        minimum(g, clearance, 0.01),
        maximum(g, clearance, 0.5),
        *(minimum(g, d, 0.05) for d in extents)
    )
    return g.finish(dict(Valid=valid))


def panels():
    g = G(
        "AG Panels",
        dict(Geometry=GEO, Scope=GEO, Opcode="INT", Clearance=SCALAR),
        dict(Geometry=GEO),
    )
    work, scope, op, gap = (g.i[k] for k in ("Geometry", "Scope", "Opcode", "Clearance"))
    low, high = bounds(g, scope)
    w, d, h = xyz(g, g.vec("SUBTRACT", high, low))
    x, y, _ = xyz(g, g.vec("SCALE", g.vec("ADD", low, high), 0.5))
    z = xyz(g, low)[2]
    add = lambda a, b: g.math("ADD", a, b)
    mul = lambda a, b: g.math("MULTIPLY", a, b)
    inside = add(w, mul(2.0, gap))
    width = add(inside, 2 * T)
    depth = add(d, mul(2.0, add(gap, T)))
    rise = g.math("MINIMUM", 0.8, g.math("MAXIMUM", 0.12, mul(h, 0.35)))
    middle = add(z, mul(0.5, rise))

    def box(part, dimensions, center, title):
        mesh = g.node("GeometryNodeMeshCube", {"Size": g.xyz(*dimensions)}, title).outputs["Mesh"]
        placed = g.node(
            "GeometryNodeSetPosition", {"Geometry": mesh, "Offset": g.xyz(*center)}
        ).outputs[0]
        return g.store(placed, "ag_part", part)

    plate = box(1, (width, depth, T), (x, y, add(z, -T / 2)), "Base")
    sides, ends = [], []
    for i, sign in enumerate((-1.0, 1.0)):
        sx = add(x, mul(sign / 2, add(width, -T)))
        ey = add(y, mul(sign / 2, add(depth, -T)))
        sides.append(box(2 + i, (T, depth, rise), (sx, y, middle), "X rail"))
        ends.append(box(4 + i, (inside, T, rise), (x, ey, middle), "Y rail"))
    chosen = g.switch(GEO, g.eq(op, 8), g.join(*ends), g.join(*sides))
    chosen = g.switch(GEO, g.eq(op, 7), chosen, plate)
    count = g.sel(g.eq(op, 7), 8, 16)
    supported_scope = g.call("AG Fit Limits", dict(Scope=scope, Clearance=gap)).outputs["Valid"]
    allowed = g.both(
        supported_scope,
        g.any(*(g.eq(op, i) for i in (7, 8, 9))),
        g.cmp("LESS_EQUAL", g.add(size(g, work)["Point Count"], count), 40),
    )
    return g.finish(dict(Geometry=g.switch(GEO, allowed, work, g.join(work, chosen))))


def part_check():
    """Test actual tagged coordinates and topology against permitted corners."""
    g = G("AG Panel Check", dict(Geometry=GEO, Part="INT", Low=VEC, High=VEC), dict(Pass=BOOL))
    low, high = g.i["Low"], g.i["High"]
    part = g.node(
        "GeometryNodeSeparateGeometry",
        {"Geometry": g.i["Geometry"], "Selection": g.eq(g.attr("ag_part"), g.i["Part"])},
        "Isolate tagged component",
        domain="POINT",
    ).outputs["Selection"]
    metrics = size(g, part)

    def every(condition, domain, label):
        return minimum(g, statistic(g, part, condition, label, domain=domain)["Min"], 1.0)

    absdiff = lambda a, b: g.vec("ABSOLUTE", g.vec("SUBTRACT", a, b))
    residual = g.vec("MINIMUM", absdiff(g.pos, low), absdiff(g.pos, high))
    near_corner = maximum(g, g.vec("LENGTH", residual), EPS)
    neighbors = g.node("GeometryNodeInputMeshVertexNeighbors").outputs
    nearest = g.node("GeometryNodeIndexOfNearest", {"Position": g.pos}).outputs["Index"]
    other = g.node(
        "GeometryNodeFieldAtIndex",
        {"Value": g.pos, "Index": nearest},
        data_type="FLOAT_VECTOR",
        domain="POINT",
    ).outputs[0]
    unique = minimum(g, g.vec("DISTANCE", g.pos, other), 0.001)
    corners = every(
        g.both(
            near_corner,
            unique,
            g.eq(neighbors["Vertex Count"], 3),
            g.eq(neighbors["Face Count"], 3),
        ),
        "POINT",
        "Eight distinct box corners",
    )

    edge = g.node("GeometryNodeInputMeshEdgeVertices").outputs
    dx, dy, dz = xyz(g, absdiff(edge["Position 1"], edge["Position 2"]))
    axis_count = g.add(g.add(minimum(g, dx, EPS), minimum(g, dy, EPS)), minimum(g, dz, EPS))
    incidence = g.node("GeometryNodeInputMeshEdgeNeighbors").outputs["Face Count"]
    edges = every(
        g.both(g.eq(axis_count, 1), g.eq(incidence, 2)), "EDGE", "Closed, axis-aligned edges"
    )

    center = g.vec("SCALE", g.vec("ADD", low, high), 0.5)
    normal = g.node("GeometryNodeInputNormal").outputs["True Normal"]
    dot = g.vec("DOT_PRODUCT", normal, g.vec("SUBTRACT", g.pos, center))
    degree = g.node("GeometryNodeInputMeshFaceNeighbors").outputs["Vertex Count"]
    faces = every(g.both(g.eq(degree, 4), minimum(g, dot, 0.001)), "FACE", "Outward facing quads")

    ok = g.both(
        g.eq(metrics["Point Count"], 8),
        g.eq(metrics["Edge Count"], 12),
        g.eq(metrics["Face Count"], 6),
        corners,
        edges,
        faces,
    )
    return g.finish(dict(Pass=ok))


def fit_check():
    """Recompute allowed intervals from source extremes, independent of placement."""
    g = G(
        "AG Fit Check",
        dict(Geometry=GEO, Scope=GEO, Clearance=SCALAR, Intent="INT"),
        dict(Pass=BOOL),
    )
    item, scope, gap, intent = (g.i[k] for k in ("Geometry", "Scope", "Clearance", "Intent"))
    low, high = bounds(g, scope)
    x0, y0, floor = xyz(g, low)
    x1, y1, ceiling = xyz(g, high)
    sub = lambda a, b: g.math("SUBTRACT", a, b)
    add = lambda a, b: g.math("ADD", a, b)
    left, right = sub(x0, gap), add(x1, gap)
    back, front = sub(y0, gap), add(y1, gap)
    l, r, b, f = sub(left, T), add(right, T), sub(back, T), add(front, T)
    top = add(
        floor,
        g.math(
            "MAXIMUM", 0.12, g.math("MINIMUM", 0.8, g.math("MULTIPLY", 0.35, sub(ceiling, floor)))
        ),
    )

    def check(tag, lo, hi):
        node = g.call(
            "AG Panel Check", dict(Geometry=item, Part=tag, Low=g.xyz(*lo), High=g.xyz(*hi))
        )
        node.label = "Verify part " + str(tag)
        return node.outputs["Pass"]

    plate = check(1, (l, b, sub(floor, T)), (r, f, floor))
    sides = g.both(
        check(2, (l, b, floor), (left, f, top)), check(3, (right, b, floor), (r, f, top))
    )
    ends = g.both(
        check(4, (left, b, floor), (right, back, top)),
        check(5, (left, front, floor), (right, f, top)),
    )
    shelf, tray, channel = (g.eq(intent, i) for i in (2, 3, 5))
    number = g.sel(shelf, 1, g.sel(tray, 5, 3))
    metrics = size(g, item)
    limits = g.call("AG Fit Limits", dict(Scope=scope, Clearance=gap)).outputs["Valid"]
    clean = [
        g.eq(next(s for s in size(g, item, kind) if s.enabled), 0)
        for kind in ("POINTCLOUD", "CURVE", "GREASEPENCIL", "INSTANCES")
    ]
    ok = g.both(
        limits,
        g.any(shelf, tray, channel),
        g.eq(metrics["Point Count"], g.mul(number, 8)),
        g.eq(metrics["Edge Count"], g.mul(number, 12)),
        g.eq(metrics["Face Count"], g.mul(number, 6)),
        *clean,
        plate,
        g.switch(BOOL, shelf, sides, True),
        g.switch(BOOL, tray, True, ends)
    )
    return g.finish(dict(Pass=ok))


def build():
    if "AG Mesh Limits" not in bpy.data.node_groups:
        supported()
    limits()
    panels()
    part_check()
    return fit_check()
