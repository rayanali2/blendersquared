"""Agent terminal. Each viewport derives its surfaces and detail from session geometry."""

import bpy
from src.nodes import Graph
from src.shell import Mesh, material, monitor
from screen import stage, ui_parts, box, text, number, place, pick

BUTTONS = [
    dict(cmd=i + 1, x=-6.30, y=y, w=2.96, h=0.612)
    for i, y in enumerate((2.45, 1.71, 0.97, 0.23, -0.51))
] + [dict(cmd=i + 6, x=-6.30, y=y, w=2.96, h=0.661) for i, y in enumerate((-1.55, -2.35, -3.15))]
FIELDS = (
    "Case",
    "Stage",
    "Before",
    "After",
    "Islands",
    "Result",
    "Boundary",
    "Branch",
    "Hits",
    "Call1",
    "Call2",
    "Call3",
    "Call4",
    "Status",
    "Steps",
    "Call5",
)

from src import renderer

TEXT, DIM, MUTED = "F1F5FF", "9EADC3", "C3CFE2"
PANEL, WELL, STRIP, RULE = "202B3A", "18212E", "101923", "3C4959"
LILAC, GREEN, RED, AMBER = "BBC5FF", "71E8BB", "FF747B", "FFC482"
GEO = {"Geometry": "GEOMETRY"}
CASES = ("Tube weld", "Seam gap", "Clean mesh", "Detached face", "Ambiguous")
CALLS = {0: "Stop", 1: "Inspect", 2: "Split", 3: "Snap", 4: "Weld", 5: "Accept", 6: "Refuse"}
CX = (-1.45, 4.85)
CY = 0.60
AX = (-3.32, -0.81, 1.70, 4.21, 6.72)


def slab(m, x, y, w, h):
    m.rect(RULE, 0.145, x, y, w, h, 0.085)
    m.rect("2B3748", 0.15, x, y, w - 0.028, h - 0.028, 0.073)


def hardware():
    c = bpy.data.collections.new("Display • chassis and stand")
    bpy.context.scene.collection.children.link(c)
    monitor(c)
    trim = Mesh()
    for sign in (-1, 1):
        for i in range(35):
            trim.rect("334252", 0.169, sign * (3.44 + i * 0.104), -4.69, 0.037, 0.128, 0.017)
    trim.finish("Chassis • sound ports", c)
    c = bpy.data.collections.new("Agent • terminal controls")
    bpy.context.scene.collection.children.link(c)
    m = Mesh()
    m.rect("263343", 0, 0, 0, 16, 9)
    m.rect(STRIP, 0.132, 0, 4.065, 16, 0.87)
    m.rect(PANEL, 0.131, -6.3, -0.435, 3.4, 8.13)
    m.rect(WELL, 0.132, 1.7, 3.245, 12.6, 0.77)
    m.rect(WELL, 0.132, 1.7, -2.074, 12.6, 0.818)
    m.rect(STRIP, 0.132, 1.7, -3.49, 12.6, 2.02)
    m.rect(STRIP, 0.14, -4.6, -0.435, 0.028, 8.13)
    m.rect(STRIP, 0.14, 1.7, 0.589, 0.029, 6.08)
    x, y = -7.48, 4.065
    for s in (-1, 1):
        for d in (-1, 1):
            m.stroke(
                LILAC,
                0.158,
                0.04,
                [
                    (x + 0.115 * s, y + 0.222 * d),
                    (x + 0.222 * s, y + 0.222 * d),
                    (x + 0.222 * s, y + 0.115 * d),
                ],
            )
    m.dot(LILAC, 0.16, x, y, 0.115, 24)
    m.dot(STRIP, 0.17, x, y, 0.072, 24)
    m.dot(GREEN, 0.18, x, y, 0.039, 24)
    m.label("Blender²", -7.025, y, 0.437, TEXT)
    m.label("Agent", -5.295, y, 0.437, LILAC)
    m.rect(RULE, 0.16, -3.84, y, 0.017, 0.36)
    m.label("Check against reference", -3.515, y, 0.366, TEXT)
    m.label("Geometry Nodes", 7.684, y, 0.302, MUTED, "RIGHT")
    for dx, dy in ((0, 0.12), (0, -0.12)):
        m.stroke(GREEN, 0.16, 0.021, [(4.88 + dx, y + dy), (5.14, y)])
        m.dot(GREEN, 0.16, 4.88 + dx, y + dy, 0.059)
    m.dot(GREEN, 0.17, 5.14, y, 0.059)
    m.finish("Terminal • frame and request", c)
    m = Mesh()
    m.label("Test meshes", -7.705, 3.25, 0.334, TEXT)
    for i, b in enumerate(BUTTONS):
        x, y, w, h = (b[k] for k in ("x", "y", "w", "h"))
        if i < 5:
            slab(m, x, y, w, h)
            m.label(f"0{i+1}", x - 1.26, y, 0.247, LILAC)
            m.label(CASES[i], x - 0.741, y, 0.296, TEXT)
        elif i == 5:
            m.rect(LILAC, 0.159, x, y, w, h, 0.084)
            m.flat(STRIP, 0.166, [(x - 0.537, y + 0.113), (x - 0.537, y - 0.113), (x - 0.341, y)])
            m.label("Run", x - 0.186, y, 0.36, STRIP)
        elif i == 7:
            slab(m, x, y, w, h)
            m.label("Reset", x, y, 0.322, TEXT, "CENTER")
    m.rect(RULE, 0.15, -6.3, -1.012, 2.91, 0.016)
    m.rect(RULE, 0.15, -6.3, -3.693, 2.91, 0.016)
    m.rect("394960", 0.15, -7.395, -4.094, 0.57, 0.414, 0.06)
    m.label("F3", -7.395, -4.094, 0.287, TEXT, "CENTER")
    m.label("AG Click", -6.903, -4.094, 0.315, LILAC)
    m.finish("Terminal • mesh selector", c)
    m = Mesh()
    for x in CX:
        m.label("Islands", x + 0.087, 3.239, 0.244, DIM, "RIGHT")
        m.label("Max offset", x + 1.938, 3.239, 0.244, DIM, "RIGHT")
        m.rect(RULE, 0.131, x + 1.858, CY + 0.14, 2.087, 2.376, 0.112)
        m.rect("111C29", 0.134, x + 1.858, CY + 0.14, 2.052, 2.34, 0.102)
        m.label("TOP   /   2×", x + 1.858, CY + 1.04, 0.215, DIM, "CENTER", spacing=1.04)
        m.rect(RULE, 0.143, x + 1.858, CY + 0.807, 1.685, 0.01)
        # Fine drafting grid under the real projected geometry.
        for i in range(-5, 6):
            m.rect("313F50", 0.001, x - 1.11 + i * 0.337, CY, 0.011, 4.20)
        for j in range(-6, 7):
            m.rect("313F50", 0.001, x - 1.11, CY + j * 0.337, 3.52, 0.011)
    for x, label in [
        (-4.31, "Boundary edges"),
        (-1.18, "Branch edges"),
        (1.955, "Marked points"),
        (5.07, "CPU steps"),
    ]:
        m.label(label, x, -2.074, 0.267, MUTED)
    for x in (-1.45, 4.85):
        m.rect(RULE, 0.149, x, -2.074, 0.012, 0.38)
    m.label("Action trace", -4.31, -2.953, 0.317, TEXT)
    for i, x in enumerate(AX):
        if i < 4:
            m.stroke("677B90", 0.151, 0.022, [(x + 0.943, -3.817), (x + 1.539, -3.817)])
            m.stroke(
                "9DACC1",
                0.152,
                0.025,
                [(x + 1.342, -3.745), (x + 1.434, -3.817), (x + 1.342, -3.89)],
            )
    m.finish("Terminal • comparison and trace", c)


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


def view_frame():
    """Shared world-to-screen fit. Recompute both panes in the same coordinate frame."""
    g = Graph(
        "AG Fit Pair",
        dict(Source="GEOMETRY", Preview="GEOMETRY"),
        dict(Center="VECTOR", Zoom="FLOAT", Focus="VECTOR"),
    )
    v, m = g.vec, g.math
    both = g.join(g.i[0], g.i[1])
    bounds = g.node("GeometryNodeBoundBox", {0: both}).outputs
    center = v("SCALE", v("ADD", bounds["Min"], bounds["Max"]), 0.5)
    radius = stat(g, both, v("DISTANCE", g.pos, center))["Max"]
    # For the default 2 x 1 x 2 m fixture a 1.5 m circumradius gives 1.37 units/m.
    scale = m("DIVIDE", 2.05, m("MAXIMUM", radius, 0.0001))
    marks = stat(g, g.i[0], g.pos, g.attr("ag_hit"), True)["Mean"]
    hit = stat(g, g.i[0], g.attr("ag_hit"))["Max"]
    target = v("SCALE", v("ADD", marks, center), 0.5)
    focus = g.switch("VECTOR", m("GREATER_THAN", hit, 0), center, target)
    g.finish(dict(Center=center, Zoom=scale, Focus=focus))


def line_bounds():
    """Make a separate two-point spline per edge so clipping introduces no closing edge."""
    g = Graph("AG Crop Detail", GEO, GEO)
    ends = g.node("GeometryNodeInputMeshEdgeVertices").outputs
    geo = g.store(g.i[0], "ag_s0", ends["Position 1"], "FLOAT_VECTOR", domain="EDGE")
    geo = g.store(geo, "ag_s1", ends["Position 2"], "FLOAT_VECTOR", domain="EDGE")
    span = g.vec("DISTANCE", ends["Position 1"], ends["Position 2"])
    points = g.node(
        "GeometryNodeMeshToPoints", {0: geo, 1: g.math("GREATER_THAN", span, 0.0001)}, mode="EDGES"
    ).outputs[0]
    line = g.store(g.node("GeometryNodeMeshLine", {0: 2}).outputs[0], "ag_end", g.index)
    pieces = renderer.instance(g, points, line)
    pos = g.switch(
        "VECTOR", g.attr("ag_end"), g.attr("ag_s0", "FLOAT_VECTOR"), g.attr("ag_s1", "FLOAT_VECTOR")
    )
    curves = g.node("GeometryNodeMeshToCurve", {0: renderer.put(g, pieces, pos)}).outputs[0]
    for plane, offset in [
        ((1, 0, 0), 0.875),
        ((-1, 0, 0), 0.875),
        ((0, 1, 0), 0.722),
        ((0, -1, 0), 0.722),
    ]:
        curves = g.call("B2_ClipPlane", {0: curves, 1: plane, 2: offset}).outputs[0]
    g.finish(dict(Geometry=curves))


def pane():
    g = Graph(
        "AG Draw Comparison",
        dict(**GEO, Center="VECTOR", Zoom="FLOAT", Focus="VECTOR", Accent="MATERIAL"),
        GEO,
    )
    src, center, zoom, focus, accent = g.i[:5]
    v, m = g.vec, g.math
    normal = g.node("GeometryNodeInputNormal").outputs["True Normal"]
    brightness = v("DOT_PRODUCT", normal, (-0.60, -0.80, 0))
    shade = g.store(src, "ag_light", brightness, "FLOAT", domain="FACE")
    model = setmat(g, shade, "50627A")
    for cut, ink in [(-0.6, "697F9D"), (0.1, "8DA6C3"), (0.6, "BED2E8")]:
        model = setmat(g, model, ink, m("GREATER_THAN", g.attr("ag_light", "FLOAT"), cut))
    # Orthographic basis, right-handed with +depth toward the observer.
    q = v("SCALE", v("SUBTRACT", g.pos, center), zoom)
    right = (0.987227, 0.159318, 0)
    up = (-0.119996, 0.743565, 0.657038)
    towards = v("CROSS_PRODUCT", right, up)
    depth = m("ADD", 0.059, m("MULTIPLY", 0.021, v("DOT_PRODUCT", q, towards)))
    view = g.xyz(v("DOT_PRODUCT", q, right), v("DOT_PRODUCT", q, up), depth)
    model = renderer.put(g, model, view)
    marked = m("GREATER_THAN", g.attr("ag_site", "FLOAT"), 0.99)
    normal_edges = wire(g, model, True, "D3DFEE", 0.012, 0.0018)
    hot_edges = wire(g, model, marked, accent, 0.031, 0.0037)
    outer = dots(g, model, marked, "152134", 0.108, 0.108)
    inner = dots(g, model, marked, accent, 0.076, 0.112)
    main = place(g, g.join(model, normal_edges, hot_edges, outer, inner), -1.11, CY, 0)
    loc = v("SCALE", v("SUBTRACT", g.pos, focus), m("MULTIPLY", 2.0, zoom))
    flat = v("ADD", v("MULTIPLY", loc, (1, 1, 0)), (0, 0, 0.024))
    top = renderer.put(g, src, flat)
    cropped = g.call("AG Crop Detail", {0: top}).outputs[0]
    outline = wire(g, cropped, True, "DAE6F4", 0.018, 0, True)
    x, y, _ = xyz(g, g.pos)
    visible = g.bool(
        "AND", m("LESS_THAN", m("ABSOLUTE", x), 0.837), m("LESS_THAN", m("ABSOLUTE", y), 0.69)
    )
    selected = g.bool("AND", marked, visible)
    dots1 = dots(g, top, selected, "101A29", 0.133, 0.042)
    dots2 = dots(g, top, selected, accent, 0.099, 0.049)
    dots3 = dots(g, top, selected, "152134", 0.038, 0.053)
    detail = place(g, g.join(outline, dots1, dots2, dots3), 1.858, CY - 0.063, 0.134)
    g.finish(dict(Geometry=g.join(main, detail)))


def instrument(g, name, label, x, y, size, ink, align="RIGHT"):
    return text(g, label, x, y, size, ink, align, FIELDS.index(name) + 1, g.i[name])


def live_labels():
    g = Graph("AG Terminal Readouts", dict.fromkeys(FIELDS, "INT"), GEO)
    rows = []
    stage_id, status = g.i["Stage"], g.i["Status"]
    passed = g.cmp("EQUAL", status, 1)
    ready = g.cmp("EQUAL", stage_id, 0)
    applied = g.cmp("EQUAL", stage_id, 4)
    apply_enabled = g.bool("AND", passed, g.cmp("EQUAL", stage_id, 3))
    selected = g.i["Case"]
    row_y = g.math("SUBTRACT", BUTTONS[0]["y"], g.math("MULTIPLY", 0.74, selected))
    band = g.join(
        box(g, BUTTONS[0], material(LILAC), 0.155, y=row_y),
        box(g, BUTTONS[0], material("3B4C70"), 0.159, 0.036, row_y),
    )
    rows.append(g.store(g.store(band, "bc_metric", 1), "bc_readout", selected))
    b = BUTTONS[6]
    bright = g.switch("MATERIAL", apply_enabled, material("303C4B"), material(GREEN))
    rows.append(box(g, b, bright))
    rows.append(
        text(
            g,
            g.switch("STRING", applied, "Apply", "Applied"),
            b["x"],
            b["y"],
            0.343,
            g.switch("MATERIAL", apply_enabled, material(DIM), material(STRIP)),
            "CENTER",
        )
    )
    stage_name = pick(
        g,
        stage_id,
        {
            0: "Ready",
            1: "Inspected",
            2: "Proposed",
            3: g.switch("STRING", passed, "Reviewed", "Verified"),
            4: "Applied",
        },
    )
    stage_ink = g.switch("MATERIAL", passed, material(LILAC), material(GREEN))
    rows.append(instrument(g, "Stage", stage_name, 2.288, 4.065, 0.32, stage_ink, "CENTER"))
    verdict = pick(
        g,
        status,
        {
            0: "Choose a mesh and run",
            1: g.switch("STRING", applied, "Checks passed", "Changes applied"),
            2: "Refused • no changes",
            3: "Checks failed",
            4: "No change needed",
            5: "Source changed • run again",
        },
    )
    accent = g.switch("MATERIAL", passed, material(AMBER), material(GREEN))
    accent = g.switch("MATERIAL", ready, accent, material(DIM))
    rows.append(instrument(g, "Status", verdict, 7.635, -2.953, 0.31, accent))
    hide = g.bool("OR", ready, g.cmp("EQUAL", status, 2))
    for i, x in enumerate(CX):
        key = ("Before", "After")[i]
        isl = ("Islands", "Result")[i]
        title = "Source" if not i else g.switch("STRING", applied, "Preview", "Applied")
        color = g.switch(
            "MATERIAL", g.cmp("GREATER_THAN", g.i[key], 0), material(TEXT), material(RED)
        )
        if i:
            color = g.switch("MATERIAL", passed, color, material(GREEN))
            color = g.switch("MATERIAL", ready, color, material(MUTED))
        rows.append(text(g, title, x - 2.85, 3.239, 0.341, color, "LEFT"))
        value = g.switch("STRING", hide, number(g, g.i[key]), "-")
        rows.append(instrument(g, key, value, x + 2.565, 3.239, 0.312, color))
        rows.append(text(g, "mm", x + 2.639, 3.239, 0.203, DIM, "LEFT"))
        islands = g.switch("STRING", g.bool("AND", ready, bool(i)), number(g, g.i[isl]), "-")
        rows.append(instrument(g, isl, islands, x + 0.543, 3.239, 0.313, TEXT))
    for key, x in [("Boundary", -1.736), ("Branch", 1.429), ("Hits", 4.563), ("Steps", 7.633)]:
        signal = g.i[key]
        value = number(g, signal)
        if key == "Hits":
            value = g.switch("STRING", hide, value, "-")
        color = material(TEXT)
        if key in ("Branch", "Hits"):
            color = g.switch("MATERIAL", g.cmp("GREATER_THAN", signal, 0), color, material(RED))
        rows.append(instrument(g, key, value, x, -2.074, 0.317, color))
    # Zeroes after the terminal action are unused log slots. Only show a
    # terminal chip for an actual Accept or Refuse emitted by the CPU.
    for i, x in enumerate(AX):
        key = f"Call{i+1}"
        op = g.i[key]
        used = g.cmp("GREATER_THAN", op, 0)
        terminal = g.bool("OR", g.cmp("EQUAL", op, 5), g.cmp("EQUAL", op, 6))
        label = g.switch("STRING", used, "-", pick(g, op, CALLS))
        ink = g.switch("MATERIAL", used, material(DIM), material(TEXT))
        fill = g.switch("MATERIAL", used, material("1C2633"), material("344260"))
        ink = g.switch("MATERIAL", terminal, ink, material(STRIP))
        fill = g.switch("MATERIAL", terminal, fill, accent)
        rows.append(box(g, dict(x=x, y=-3.817, w=1.964, h=0.684), fill))
        rows.append(instrument(g, key, label, x, -3.817, 0.307, ink, "CENTER"))
    g.finish(dict(Geometry=g.join(*rows)))


def build():
    stage()
    hardware()
    ui_parts()
    if not bpy.data.node_groups.get("B2_Camera"):
        renderer.camera()
    if not bpy.data.node_groups.get("B2_ClipPlane"):
        renderer.clip_plane()
    if not bpy.data.node_groups.get("B2_Stroke"):
        renderer.lines()
    line_bounds()
    view_frame()
    pane()
    live_labels()
    g = Graph("AG Display", GEO, GEO)
    s = g.call("AG Session", {0: g.i[0]}).outputs
    source = s["Source"]
    pending = g.cmp("EQUAL", s["Stage"], 0)
    preview = g.switch("GEOMETRY", pending, s["Preview"], source)
    frame = g.call("AG Fit Pair", {0: source, 1: preview}).outputs
    marked = g.cmp("EQUAL", g.attr("ag_hit"), 1)
    sites = g.node("GeometryNodeSeparateGeometry", {0: source, 1: marked}, domain="POINT").outputs[
        0
    ]
    dist = g.node(
        "GeometryNodeProximity",
        {"Geometry": sites, "Sample Position": g.pos},
        "Distance to the marked input points",
        target_element="POINTS",
    ).outputs["Distance"]
    radius = g.math("ADD", 0.0015, g.math("MULTIPLY", s["Before"], 0.001))
    verified = g.bool("AND", g.cmp("EQUAL", s["Status"], 1), g.cmp("GREATER_THAN", s["Hits"], 0))
    nearby = g.bool("AND", verified, g.math("LESS_THAN", dist, radius))
    parts = []
    for i, geo in enumerate((source, preview)):
        points = g.store(geo, "ag_site", nearby if i else marked)
        layer = g.call(
            "AG Draw Comparison",
            dict(
                Geometry=points,
                Center=frame["Center"],
                Focus=frame["Focus"],
                Zoom=frame["Zoom"],
                Accent=material(GREEN if i else RED),
            ),
        )
        layer.label = ("Marked source", "Verified candidate")[i]
        parts.append(place(g, layer.outputs[0], CX[i], 0, 0))
    parts.append(g.call("AG Terminal Readouts", {k: s[k] for k in FIELDS}).outputs[0])
    tree = g.finish(dict(Geometry=g.join(*parts)))
    tree.is_modifier = True
    return tree
