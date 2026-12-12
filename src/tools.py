"""Native tool wrappers. No modal operator, scripts, handlers or drivers in the file."""

from src.nodes import Graph


def asset(t, desc, wait=False):
    t.is_tool = t.is_mode_object = t.is_type_mesh = True
    t.use_wait_for_click = wait
    t.asset_mark()
    t.asset_data.description = desc
    return t


def pointer():
    g = Graph("B2_Pointer", {}, dict(X="FLOAT", Y="FLOAT", Valid="BOOLEAN"))
    m = g.node("GeometryNodeToolMousePosition").outputs
    v = g.node("GeometryNodeViewportTransform").outputs
    mult = g.node("FunctionNodeMatrixMultiply", {0: v[0], 1: v[1]}).outputs[0]
    inv = g.node("FunctionNodeInvertMatrix", {0: mult}).outputs

    def ndc(i):
        return g.math("SUBTRACT", g.math("DIVIDE", g.math("MULTIPLY", 2, m[i]), m[i + 2]), 1)

    x, y = ndc(0), ndc(1)

    def point(z):
        return g.node("FunctionNodeProjectPoint", {0: g.xyz(x, y, z), 1: inv[0]}).outputs[0]

    a = point(-1)
    ray = g.vec("SUBTRACT", point(0.5), a)

    def split(v):
        return g.node("ShaderNodeSeparateXYZ", {0: v}).outputs

    dz = split(ray)[2]
    t = g.math("DIVIDE", g.math("MULTIPLY", -1, split(a)[2]), dz)
    hit = split(g.vec("ADD", a, g.vec("SCALE", ray, t)))
    valid = g.bool(
        "AND",
        inv[1],
        g.bool(
            "AND", g.cmp("GREATER_EQUAL", t, 0, "FLOAT"), g.cmp("LESS_THAN", dz, -0.000001, "FLOAT")
        ),
    )
    return g.finish(dict(X=hit[0], Y=hit[1], Valid=valid))


def rect(g, x, y, left, right, bottom, top):
    def inside(a, l, r):
        return g.bool(
            "AND", g.cmp("GREATER_EQUAL", a, l, "FLOAT"), g.cmp("LESS_THAN", a, r, "FLOAT")
        )

    return g.bool("AND", inside(x, left, right), inside(y, bottom, top))
