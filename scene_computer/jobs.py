

def faces_only(g, geo):
    # Delete stray points, retaining every point attached to at least one face.
    degree = g.node("GeometryNodeInputMeshVertexNeighbors").outputs["Face Count"]
    return g.node(
        "GeometryNodeDeleteGeometry",
        dict(Geometry=geo, Selection=g.eq(degree, 0)),
        domain="POINT",
        mode="ALL",
    ).outputs[0]
