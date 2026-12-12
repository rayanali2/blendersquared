"""Compile two mesh observation services. No fixture lookup or diagnosis.

All distances are in the shared coordinate system supplied by the caller.
The scan compares *vertex sets*, not surfaces or matching index numbers.
"""

from src.nodes import Graph

CAP = 4096
COORD_LIMIT = 30.0
HIT_DISTANCE = 0.001
TARGET_SEPARATION = 0.0001
MESH = {"Geometry": "GEOMETRY"}
SUMMARY = dict(
    V="INT",
    E="INT",
    F="INT",
    Islands="INT",
    Boundary="INT",
    Branch="INT",
    Min="VECTOR",
    Max="VECTOR",
)
SCAN = dict(
    Delta="FLOAT", Site="VECTOR", Hits="INT", Valid="BOOLEAN", Marked="GEOMETRY", Unique="BOOLEAN"
)


def size(g, mesh, component="MESH"):
    return g.node(
        "GeometryNodeAttributeDomainSize", {"Geometry": mesh}, component=component
    ).outputs


def statistic(g, mesh, field, label, *, domain="POINT", mask=True, vector=False):
    return g.node(
        "GeometryNodeAttributeStatistic",
        {"Geometry": mesh, "Attribute": field, "Selection": mask},
        label,
        domain=domain,
        data_type="FLOAT_VECTOR" if vector else "FLOAT",
    ).outputs


def summary():
    g = Graph("AG Summary", MESH, SUMMARY)
    mesh = g.node("GeometryNodeSeparateComponents", {0: g.i["Geometry"]}).outputs["Mesh"]
    counts = size(g, mesh)
    islands = g.node("GeometryNodeInputMeshIsland").outputs["Island Count"]
    adjacent = g.node("GeometryNodeInputMeshEdgeNeighbors").outputs["Face Count"]
    boundary = statistic(g, mesh, g.cmp("EQUAL", adjacent, 1), "One incident face", domain="EDGE")[
        "Sum"
    ]
    branch = statistic(
        g, mesh, g.cmp("GREATER_THAN", adjacent, 2), "Three or more faces", domain="EDGE"
    )["Sum"]
    bounds = g.node("GeometryNodeBoundBox", {"Geometry": mesh, "Use Radius": False}).outputs
    return g.finish(
        dict(
            V=counts["Point Count"],
            E=counts["Edge Count"],
            F=counts["Face Count"],
            Islands=g.sample(mesh, islands),
            Boundary=boundary,
            Branch=branch,
            Min=bounds["Min"],
            Max=bounds["Max"],
        )
    )


def supported():
    g = Graph("AG Mesh Limits", MESH, {"Valid": "BOOLEAN"})
    mesh = g.i["Geometry"]
    counts = size(g, mesh)
    within = g.bool(
        "AND",
        g.cmp("GREATER_THAN", counts["Point Count"], 0),
        g.cmp("LESS_EQUAL", counts["Point Count"], CAP),
    )
    within = g.bool("AND", within, g.cmp("GREATER_THAN", counts["Face Count"], 0))
    for component in ("POINTCLOUD", "CURVE", "INSTANCES", "GREASEPENCIL"):
        count = next(s for s in size(g, mesh, component) if s.enabled)
        within = g.bool("AND", within, g.cmp("EQUAL", count, 0))
    abs_pos = g.vec("ABSOLUTE", g.pos)
    x, y, z = g.node("ShaderNodeSeparateXYZ", {0: abs_pos}).outputs
    ok = g.cmp("LESS_EQUAL", x, COORD_LIMIT, "FLOAT")
    for axis in (y, z):
        ok = g.bool("AND", ok, g.cmp("LESS_EQUAL", axis, COORD_LIMIT, "FLOAT"))
    point_faces = g.node("GeometryNodeInputMeshVertexNeighbors").outputs["Face Count"]
    ok = g.bool("AND", ok, g.cmp("GREATER_THAN", point_faces, 0))
    points = statistic(g, mesh, ok, "Every point supported")["Min"]
    edge_faces = g.node("GeometryNodeInputMeshEdgeNeighbors").outputs["Face Count"]
    edges = statistic(g, mesh, edge_faces, "Reject loose edges", domain="EDGE")["Min"]
    limits = g.bool(
        "AND",
        g.cmp("GREATER_THAN", points, 0.0, "FLOAT"),
        g.cmp("GREATER_THAN", edges, 0.0, "FLOAT"),
    )
    return g.finish({"Valid": g.switch("BOOLEAN", within, False, limits)})


def separated():
    g = Graph("AG Vertex Separation", MESH, {"Valid": "BOOLEAN"})
    nearest = g.node(
        "GeometryNodeIndexOfNearest", {"Position": g.pos}, "Nearest other vertex"
    ).outputs
    other = g.node(
        "GeometryNodeFieldAtIndex",
        {"Value": g.pos, "Index": nearest["Index"]},
        domain="POINT",
        data_type="FLOAT_VECTOR",
    ).outputs[0]
    distance = g.vec("DISTANCE", g.pos, other)
    legal = g.bool(
        "AND", nearest["Has Neighbor"], g.cmp("GREATER_EQUAL", distance, TARGET_SEPARATION, "FLOAT")
    )
    minimum = statistic(g, g.i["Geometry"], legal, "No coincident points")["Min"]
    return g.finish({"Valid": g.cmp("GREATER_THAN", minimum, 0.0, "FLOAT")})


def scan():
    g = Graph("AG Scan", {**MESH, "Target": "GEOMETRY"}, SCAN)
    src, ref = g.i["Geometry"], g.i["Target"]
    src_ok, ref_ok = [g.call("AG Mesh Limits", {0: mesh}).outputs[0] for mesh in (src, ref)]
    ok = g.bool("AND", src_ok, ref_ok)
    unique = g.switch("BOOLEAN", src_ok, False, g.call("AG Vertex Separation", {0: src}).outputs[0])
    clean = g.call("AG Vertex Separation", {0: ref}).outputs["Valid"]
    valid = g.switch("BOOLEAN", ok, False, clean)

    def directed(a, b, label):
        # Geometry Proximity subtracts a small epsilon. Sample the nearest
        # vertex and compute Euclidean distance explicitly for a strict cutoff.
        nearest = g.node(
            "GeometryNodeSampleNearest",
            {"Geometry": b, "Sample Position": g.pos},
            label,
            domain="POINT",
        ).outputs["Index"]
        other = g.sample(b, g.pos, nearest, typ="FLOAT_VECTOR")
        distance = g.vec("DISTANCE", g.pos, other)
        return distance, statistic(g, a, distance, "Largest vertex deviation")["Max"]

    distance, forward = directed(src, ref, "Source to target")
    _, reverse = directed(ref, src, "Target to source")
    delta = g.math("MAXIMUM", forward, reverse)
    hit = g.cmp("GREATER_THAN", distance, HIT_DISTANCE, "FLOAT")
    hits = statistic(g, src, hit, "Count marked source vertices")["Sum"]
    mean = statistic(g, src, g.pos, "Mean of marked source vertices", mask=hit, vector=True)["Mean"]
    site = g.switch("VECTOR", g.cmp("GREATER_THAN", hits, 0.0, "FLOAT"), (0, 0, 0), mean)
    marked = g.switch("GEOMETRY", valid, g.store(src, "ag_hit", 0), g.store(src, "ag_hit", hit))
    return g.finish(
        dict(
            Delta=g.switch("FLOAT", valid, 0.0, delta),
            Site=g.switch("VECTOR", valid, (0, 0, 0), site),
            Hits=g.switch("INT", valid, 0, hits),
            Valid=valid,
            Marked=marked,
            Unique=unique,
        )
    )


def build():
    """Build quick summaries first. Calling this does not evaluate any mesh."""
    summary()
    supported()
    separated()
    return scan()
