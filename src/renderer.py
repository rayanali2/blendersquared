"""Build the miniature camera, polygon pipeline and inverse perspective picker.

Blender's native curve point domain is a variable-length array per polygon.
We exploit that to clip boundaries before the perspective divide. All geometry,
including the grid, passes through the same near and four side planes.
"""

import bpy
from src.nodes import Graph, CFG

X0, X1, Y0, Y1 = CFG["viewport"]
CX, CY = (X0 + X1) / 2, (Y0 + Y1) / 2
FOCAL, NEAR = CFG["focal"], 0.5
CAMERA = dict(Yaw="FLOAT", Pitch="FLOAT", Distance="FLOAT")
SCENE = dict(Geometry="GEOMETRY", **CAMERA, Active="INT")
FRAME = dict(Eye="VECTOR", Right="VECTOR", Up="VECTOR", Forward="VECTOR")
GEOM = dict(Geometry="GEOMETRY")


def pigment(label, color):
    def linear(value):
        c = value / 255
        return c / 12.92 if c < 0.04045 else ((c + 0.055) / 1.055) ** 2.4

    mat = bpy.data.materials.new("B2 · " + label)
    mat.diffuse_color = (*map(linear, bytes.fromhex(color)), 1)
    mat.use_nodes = True
    tree = mat.node_tree
    tree.nodes.clear()
    emit = tree.nodes.new("ShaderNodeEmission")
    emit.inputs["Color"].default_value = mat.diffuse_color
    emit.location.x = -250
    output = tree.nodes.new("ShaderNodeOutputMaterial")
    tree.links.new(emit.outputs[0], output.inputs[0])
    return mat


def palette(g, geo, field, colors):
    for i, (label, hexrgb) in enumerate(colors):
        sel = True if not i else g.cmp("EQUAL", field, i)
        geo = g.node(
            "GeometryNodeSetMaterial", {0: geo, 1: sel, 2: pigment(label, hexrgb)}, label
        ).outputs[0]
    return geo


def put(g, geo, pos, selection=True):
    return g.node("GeometryNodeSetPosition", {0: geo, 1: selection, 2: pos}).outputs[0]


def call_camera(g):
    n = g.call("B2_Camera", {key: g.i[key] for key in CAMERA})
    return {key: n.outputs[key] for key in FRAME}


def camera():
    g = Graph("B2_Camera", CAMERA, FRAME)
    m, v = g.math, g.vec
    cy, sy = m("COSINE", g.i["Yaw"]), m("SINE", g.i["Yaw"])
    cp, sp = m("COSINE", g.i["Pitch"]), m("SINE", g.i["Pitch"])
    fwd = g.xyz(
        m("MULTIPLY", -1, m("MULTIPLY", sy, cp)), m("MULTIPLY", cy, cp), m("MULTIPLY", -1, sp)
    )
    right = g.xyz(cy, sy, 0)
    eye = v("SCALE", fwd, m("MULTIPLY", -1, g.i["Distance"]))
    g.finish(dict(Eye=eye, Right=right, Up=v("CROSS_PRODUCT", right, fwd), Forward=fwd))

    g = Graph("B2_ViewSpace", dict(Point="VECTOR", **FRAME), dict(View="VECTOR"))
    q = g.vec("SUBTRACT", g.i["Point"], g.i["Eye"])
    g.finish(
        dict(View=g.xyz(*(g.vec("DOT_PRODUCT", q, g.i[a]) for a in ("Right", "Up", "Forward"))))
    )

    g = Graph("B2_Project", dict(View="VECTOR"), dict(Screen="VECTOR"))
    x, y, z = g.node("ShaderNodeSeparateXYZ", {0: g.i["View"]}).outputs
    m = g.math
    inv_z = m("DIVIDE", 1.0, m("MAXIMUM", z, NEAR))
    scale = m("MULTIPLY", FOCAL, inv_z)
    # Reciprocal depth varies linearly over the screen-space triangle.
    screen = g.xyz(
        m("ADD", CX, m("MULTIPLY", x, scale)),
        m("ADD", CY, m("MULTIPLY", y, scale)),
        m("ADD", 0.021, m("MULTIPLY", 0.092 * NEAR, inv_z)),
    )
    g.finish(dict(Screen=screen))


def visible_faces():
    """Cull before rendering or casting so a ray cannot hit a hidden back face."""
    g = Graph("B2_VisibleFaces", dict(**GEOM, Eye="VECTOR"), GEOM)
    n = g.node("GeometryNodeInputNormal").outputs["True Normal"]
    q = g.vec("SUBTRACT", g.i["Eye"], g.pos)
    visible = g.math("GREATER_THAN", g.vec("DOT_PRODUCT", n, q), 0.0)
    front = g.node(
        "GeometryNodeSeparateGeometry",
        {0: g.i["Geometry"], 1: visible},
        "Front-facing surfaces",
        domain="FACE",
    ).outputs[0]
    g.finish(dict(Geometry=front))


def picker():
    g = Graph("B2_Pick", dict(**SCENE, X="FLOAT", Y="FLOAT"), dict(Object="INT", Face="INT"))
    c, model = call_camera(g), g.i["Geometry"]
    m, v = g.math, g.vec
    direction = v("SCALE", c["Forward"], FOCAL)
    inside = True
    for signal, axis, center, low, high in (("X", "Right", CX, X0, X1), ("Y", "Up", CY, Y0, Y1)):
        value = g.i[signal]
        direction = v("ADD", direction, v("SCALE", c[axis], m("SUBTRACT", value, center)))
        valid = g.bool("AND", m("GREATER_THAN", value, low), m("LESS_THAN", value, high))
        inside = g.bool("AND", inside, valid)
    # Start at the near plane. The same shift applies to off-axis rays.
    origin = v("ADD", c["Eye"], v("SCALE", direction, NEAR / FOCAL))
    indexed = g.store(model, "b2_pick_index", g.index, domain="FACE")
    front = g.call("B2_VisibleFaces", dict(Geometry=indexed, Eye=c["Eye"])).outputs[0]
    ids = g.attr("b2_pick_index")
    cast = g.node(
        "GeometryNodeRaycast",
        {
            "Target Geometry": front,
            "Attribute": ids,
            "Source Position": origin,
            "Ray Direction": direction,
            "Ray Length": 1e6,
        },
        "Closest surface",
        data_type="INT",
        mapping="NEAREST",
    ).outputs
    # Sample once to turn the Raycast field into a scalar for use in command switches.
    result = g.switch("INT", cast["Is Hit"], -1, cast["Attribute"])
    face = g.sample(model, result)
    hit = g.bool(
        "AND",
        inside,
        g.bool(
            "AND",
            g.cmp("GREATER_EQUAL", face, 0),
            g.cmp(
                "GREATER_THAN",
                g.node("GeometryNodeAttributeDomainSize", {0: model}).outputs["Face Count"],
                0,
            ),
        ),
    )
    owner = g.sample(model, g.attr("b2_object"), face, domain="FACE")
    g.finish(dict(Object=g.switch("INT", hit, 0, owner), Face=g.switch("INT", hit, -1, face)))


def clip_plane():
    """Sutherland–Hodgman pass over cyclic polygons or individual line segments."""
    g = Graph("B2_ClipPlane", dict(**GEOM, Plane="VECTOR", Offset="FLOAT"), GEOM)
    v, m = g.vec, g.math

    def signed(p):
        return m("ADD", v("DOT_PRODUCT", p, g.i["Plane"]), g.i["Offset"])

    # After one subdivision every odd point is an edge midpoint. Its neighbors
    # are the exact vertices of the original edge, including the wraparound.
    split = g.node(
        "GeometryNodeSubdivideCurve", {0: g.i["Geometry"], 1: 1}, "Insert one candidate per segment"
    ).outputs[0]
    local = g.node("GeometryNodeCurveOfPoint", {0: g.index}).outputs["Index in Curve"]
    mid = g.cmp("EQUAL", m("MODULO", local, 2), 1)

    def neighbor(delta):
        idx = g.node("GeometryNodeOffsetPointInCurve", {0: g.index, 1: delta}).outputs[
            "Point Index"
        ]
        return g.node(
            "GeometryNodeFieldAtIndex",
            {"Index": idx, "Value": g.pos},
            data_type="FLOAT_VECTOR",
            domain="POINT",
        ).outputs[0]

    a, b = neighbor(-1), neighbor(1)
    da, db = signed(a), signed(b)
    crossing = g.bool("XOR", m("LESS_THAN", da, 0), m("LESS_THAN", db, 0))
    drop = g.switch("BOOLEAN", mid, m("LESS_THAN", signed(g.pos), 0), g.bool("NOT", crossing))
    t = m("DIVIDE", da, m("SUBTRACT", da, db))
    intersection = v("ADD", a, v("SCALE", v("SUBTRACT", b, a), t))
    split = g.store(split, "b2_drop", drop, "BOOLEAN")
    moved = put(g, split, intersection, mid)
    trim = g.node(
        "GeometryNodeDeleteGeometry",
        {0: moved, 1: g.attr("b2_drop", "BOOLEAN")},
        "Reject outside vertices and unused midpoints",
        domain="POINT",
    ).outputs[0]
    g.finish(dict(Geometry=trim))

    g = Graph("B2_Frustum", dict(**GEOM, **FRAME), GEOM)
    view = g.call("B2_ViewSpace", dict(Point=g.pos, **{k: g.i[k] for k in FRAME})).outputs[0]
    geo = put(g, g.i["Geometry"], view)
    for name, plane, d in [
        ("Near", (0, 0, 1), -NEAR),
        ("Left", (1, 0, (CX - X0) / FOCAL), 0),
        ("Right", (-1, 0, (X1 - CX) / FOCAL), 0),
        ("Bottom", (0, 1, (CY - Y0) / FOCAL), 0),
        ("Top", (0, -1, (Y1 - CY) / FOCAL), 0),
    ]:
        n = g.call("B2_ClipPlane", dict(Geometry=geo, Plane=plane, Offset=d))
        n.label = name
        geo = n.outputs[0]
    screen = g.call("B2_Project", dict(View=g.pos)).outputs[0]
    g.finish(dict(Geometry=put(g, geo, screen)))


def instance(g, points, shape, sel=True):
    nodes = g.node("GeometryNodeInstanceOnPoints", {0: points, 1: sel, 2: shape}).outputs[0]
    return g.node("GeometryNodeRealizeInstances", {0: nodes}).outputs[0]


def shades():
    g = Graph("B2_Shade", dict(**GEOM, **FRAME), GEOM)
    front = g.call("B2_VisibleFaces", dict(Geometry=g.i["Geometry"], Eye=g.i["Eye"])).outputs[0]
    n = g.node("GeometryNodeInputNormal").outputs["True Normal"]
    # A camera-relative key keeps both sides distinct during orbit.
    v, m = g.vec, g.math
    light = v(
        "NORMALIZE",
        v(
            "ADD",
            (0, 0, 1.0),
            v("ADD", v("SCALE", g.i["Forward"], -0.55), v("SCALE", g.i["Right"], -0.65)),
        ),
    )
    diffuse = m("MAXIMUM", 0.0, v("DOT_PRODUCT", n, light))
    energy = m("ADD", 0.3, m("MULTIPLY", 0.7, diffuse))
    level = 0
    for i, threshold in enumerate((0.36, 0.51, 0.69, 0.86), 1):
        level = g.switch("INT", m("GREATER_THAN", energy, threshold), level, i)
    level = g.switch("INT", g.attr("b2_selected"), level, 5)
    front = g.store(front, "b2_shade", level, domain="FACE")
    curves = g.node(
        "GeometryNodeMeshToCurve", {0: front}, "One cyclic spline per face", mode="FACES"
    ).outputs[0]
    g.finish(dict(Geometry=curves))


def fill():
    """Emit one fan triangle per non-terminal boundary vertex after clipping."""
    g = Graph("B2_Fill", GEOM, GEOM)
    local = g.node("GeometryNodeCurveOfPoint", {0: g.index}).outputs["Index in Curve"]
    count = g.node("GeometryNodeSplineLength").outputs["Point Count"]
    eligible = g.bool(
        "AND",
        g.math("GREATER_THAN", local, 0),
        g.math("LESS_THAN", local, g.math("SUBTRACT", count, 1)),
    )
    poly = g.i["Geometry"]
    geo = g.store(poly, "b2_fan", eligible, "BOOLEAN")
    for key, index in [
        ("a", g.math("SUBTRACT", g.index, local)),
        ("b", g.index),
        ("c", g.math("ADD", g.index, 1)),
    ]:
        corner = g.node(
            "GeometryNodeFieldAtIndex",
            {"Value": g.pos, "Index": index},
            data_type="FLOAT_VECTOR",
            domain="POINT",
        ).outputs[0]
        geo = g.store(geo, "b2_" + key, corner, "FLOAT_VECTOR")
    # Curve attributes are promoted to points when converting a cyclic spline to mesh.
    mesh = g.node("GeometryNodeCurveToMesh", {0: geo}).outputs[0]
    triangle = g.node("GeometryNodeMeshCircle", {0: 3, 1: 1.0}, fill_type="NGON").outputs[0]
    triangle = g.store(triangle, "b2_corner", g.index)
    instances = instance(g, mesh, triangle, g.attr("b2_fan", "BOOLEAN"))
    point = g.attr("b2_a", "FLOAT_VECTOR")
    for i, key in enumerate(("b2_b", "b2_c"), 1):
        point = g.switch(
            "VECTOR", g.cmp("EQUAL", g.attr("b2_corner"), i), point, g.attr(key, "FLOAT_VECTOR")
        )
    faces = put(g, instances, point)
    faces = palette(
        g,
        faces,
        g.attr("b2_shade"),
        [
            ("Shadow", "667184"),
            ("Graphite", "7D8CA2"),
            ("Slate", "96A6BA"),
            ("Silver", "B2C1D1"),
            ("Highlight", "D4DCE6"),
            ("Picked face", "FFA86D"),
        ],
    )
    g.finish(dict(Geometry=faces))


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


def grid():
    g = Graph("B2_Grid", FRAME, GEOM)
    # A pair of ladder meshes supplies 41 independent rows and columns.
    batches = []
    for k, (nx, ny) in enumerate(((2, 41), (41, 2))):
        mesh = g.node("GeometryNodeMeshGrid", {0: 20.0, 1: 20.0, 2: nx, 3: ny}).outputs[0]
        p = g.node("GeometryNodeInputMeshEdgeVertices").outputs
        length = g.vec("DISTANCE", p["Position 1"], p["Position 2"])
        sel = g.math("GREATER_THAN", length, 19.0)
        axis_coord = g.node("ShaderNodeSeparateXYZ", {0: g.pos}).outputs[1 - k]
        on_axis = g.math("LESS_THAN", g.math("ABSOLUTE", axis_coord), 0.01)
        mesh = g.store(mesh, "b2_axis", g.switch("INT", on_axis, 0, k + 1))
        batches.append(g.node("GeometryNodeMeshToCurve", {0: mesh, 1: sel}).outputs[0])
    frustum = {key: g.i[key] for key in FRAME}
    clips = g.call("B2_Frustum", dict(Geometry=g.join(*batches), **frustum)).outputs[0]
    xy = g.vec("MULTIPLY", (1, 1, 0), g.pos)
    axis = g.attr("b2_axis")
    depth = g.math("ADD", 0.011, g.math("MULTIPLY", axis, 0.001))
    flat = put(g, clips, g.vec("ADD", xy, g.xyz(0, 0, depth)))
    marks = g.call("B2_Stroke", dict(Geometry=flat, Halfwidth=0.006, Lift=0.0)).outputs[0]
    marks = palette(
        g, marks, axis, [("Grid", "4A505B"), ("X axis", "B45C6B"), ("Y axis", "679A78")]
    )
    g.finish(dict(Geometry=marks))


def overlay():
    g = Graph("B2_Outline", dict(**GEOM, Active="INT"), GEOM)
    active = g.cmp("EQUAL", g.attr("b2_object"), g.i["Active"])
    parts = g.node(
        "GeometryNodeSeparateGeometry",
        {0: g.i["Geometry"], 1: active},
        "Objects by owner",
        domain="CURVE",
    ).outputs
    batches = []
    for i, poly in enumerate((parts[1], parts[0])):
        wire = g.call(
            "B2_Stroke",
            dict(Geometry=poly, Halfwidth=(0.009, 0.017)[i], Lift=(0.00017, 0.00021)[i]),
        ).outputs[0]
        batches.append(g.store(wire, "b2_line", i, domain="FACE"))
    # Vertex handles appear only on the current face.
    mesh = g.node("GeometryNodeCurveToMesh", {0: parts[0]}).outputs[0]
    dot = g.node("GeometryNodeMeshCircle", {0: 10, 1: 0.045}, fill_type="NGON").outputs[0]
    handles = instance(g, mesh, dot, g.attr("b2_selected"))
    handles = put(g, handles, bounded(g, g.vec("ADD", g.pos, (0, 0, 0.00045))))
    batches.append(g.store(handles, "b2_line", 2, domain="FACE"))
    outline = palette(
        g,
        g.join(*batches),
        g.attr("b2_line"),
        [("Wire", "313844"), ("Active", "FF932F"), ("Vertex", "FFF1D3")],
    )
    g.finish(dict(Geometry=outline))


def build():
    camera()
    visible_faces()
    picker()
    clip_plane()
    shades()
    fill()
    lines()
    grid()
    overlay()
    g = Graph("B2_Render", SCENE, GEOM)
    frame = call_camera(g)
    grid_mesh = g.call("B2_Grid", frame).outputs[0]
    faces = g.call("B2_Shade", dict(Geometry=g.i["Geometry"], **frame)).outputs[0]
    screen = g.call("B2_Frustum", dict(Geometry=faces, **frame)).outputs[0]
    polygons = g.call("B2_Fill", dict(Geometry=screen)).outputs[0]
    wires = g.call("B2_Outline", dict(Geometry=screen, Active=g.i["Active"])).outputs[0]
    return g.finish(dict(Geometry=g.join(grid_mesh, polygons, wires)))
