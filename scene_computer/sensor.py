import tensor
GEO="GEOMETRY"

def allof(g, *v):
    out = v[0]
    for x in v[1:]:
        out = g.both(out, x)
    return out


def q(g, x):
    return g.node(
        "FunctionNodeFloatToInt", {0: g.math("MULTIPLY", x, 1000.0)}, rounding_mode="ROUND"
    ).outputs[0]


def focus(g, s, t):
    return g.call("AG Scan", dict(Geometry=s, Target=t)).outputs


def summary(g, s):
    return g.call("AG Summary", dict(Geometry=s)).outputs


def objinfo(g, o):
    n = g.node(
        "GeometryNodeObjectInfo",
        {"Object": o},
        "Relative to untransformed carrier",
        transform_space="RELATIVE",
    )
    return n.outputs
