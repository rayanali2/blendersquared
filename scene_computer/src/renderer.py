from src.nodes import Graph, CFG
X0, X1, Y0, Y1 = CFG["viewport"]
GEOM = dict(Geometry="GEOMETRY")

def put(g, geo, pos, selection=True):
    return g.node("GeometryNodeSetPosition", {0: geo, 1: selection, 2: pos}).outputs[0]


def instance(g, points, shape, sel=True):
    nodes = g.node("GeometryNodeInstanceOnPoints", {0: points, 1: sel, 2: shape}).outputs[0]
    return g.node("GeometryNodeRealizeInstances", {0: nodes}).outputs[0]


def bounded(g, p):
    return g.vec("MINIMUM", (X1, Y1, 0.119), g.vec("MAXIMUM", (X0, Y0, 0.01), p))


def lines():
    """Flat capped screen-space quads with a variable width and endpoint depth."""
    g = Graph("B2_Stroke", dict(**GEOM, Halfwidth="FLOAT", Lift="FLOAT"), GEOM)
    mesh = g.node("GeometryNodeCurveToMesh", {0: g.i["Geometry"]}).outputs[0]
    edges = g.node("GeometryNodeInputMeshEdgeVertices").outputs
    geo = g.store(mesh, "b2_start", edges["Position 1"], "FLOAT_VECTOR", domain="EDGE")
    geo = g.store(geo, "b2_end", edges["Position 2"], "FLOAT_VECTOR", domain="EDGE")
    points = g.node("GeometryNodeMeshToPoints", {0: geo, 2: (0, 0, 0)}, mode="EDGES").outputs[0]
    quad = g.node("GeometryNodeMeshGrid", {2: 2, 3: 2}).outputs[0]
    quad = g.store(quad, "b2_unit", g.pos, "FLOAT_VECTOR")
    quads = instance(g, points, quad)
    x, y, z = g.node("ShaderNodeSeparateXYZ", {0: g.attr("b2_unit", "FLOAT_VECTOR")}).outputs
    a, b = g.attr("b2_start", "FLOAT_VECTOR"), g.attr("b2_end", "FLOAT_VECTOR")
    v, m = g.vec, g.math
    tangent = v("NORMALIZE", v("MULTIPLY", (1, 1, 0), v("SUBTRACT", b, a)))
    ortho = v("CROSS_PRODUCT", (0.0, 0.0, 1.0), tangent)
    pos = g.switch("VECTOR", m("GREATER_THAN", x, 0), a, b)
    for axis, component in ((x, tangent), (y, ortho)):
        move = v("SCALE", component, m("MULTIPLY", m("SIGN", axis), g.i["Halfwidth"]))
        pos = v("ADD", pos, move)
    pos = v("ADD", pos, g.xyz(0.0, 0.0, g.i["Lift"]))
    g.finish(dict(Geometry=put(g, quads, bounded(g, pos))))
