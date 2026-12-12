from src.shell import material
from src import renderer

def setmat(g, geo, color, selection=True):
    ink = material(color) if isinstance(color, str) else color
    return g.node("GeometryNodeSetMaterial", {0: geo, 1: selection, 2: ink}).outputs[0]


def stat(g, mesh, field, select=True, vector=False):
    return g.node(
        "GeometryNodeAttributeStatistic",
        {"Geometry": mesh, "Selection": select, "Attribute": field},
        domain="POINT",
        data_type="FLOAT_VECTOR" if vector else "FLOAT",
    ).outputs


def xyz(g, p):
    return g.node("ShaderNodeSeparateXYZ", {0: p}).outputs


def wire(g, mesh, select, ink, width, lift, curves=False):
    edges = mesh if curves else g.node("GeometryNodeMeshToCurve", {0: mesh, 1: select}).outputs[0]
    shape = g.call("B2_Stroke", {0: edges, 1: width, 2: lift}).outputs[0]
    return setmat(g, shape, ink)


def dots(g, mesh, select, ink, radius, level):
    circle = g.node("GeometryNodeMeshCircle", {0: 20, 1: radius}, fill_type="NGON").outputs[0]
    geo = renderer.instance(g, mesh, circle, select)
    return setmat(
        g,
        renderer.put(g, geo, g.vec("ADD", g.vec("MULTIPLY", g.pos, (1, 1, 0)), (0, 0, level))),
        ink,
    )
