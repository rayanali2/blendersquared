"""Studio terminal. Draw the measured source, proposed parts and actual policy log."""

from math import sin, cos
import bpy

from cpu import G
from src import renderer
from src.shell import Mesh, material, monitor
from agent_screen import wire, dots, setmat, xyz, stat
import screen
from screen import text, place, number, pick, box

GEO = dict(Geometry="GEOMETRY")
DARK, BASE, BAR, RULE = "101925", "202E41", "192538", "41536C"
WHITE, SOFT, LABEL = "F1F6FF", "BDCCE0", "A5B6D2"
MINT, SKY, RED, AMBER = "70E8BF", "8BD7FF", "FF777D", "FFCB82"
AXES = (-4.0, 4.0)
LOG = (-6.23, -3.115, 0.0, 3.115, 6.23)
ACTIONS = {
    0: "-",
    1: "Inspect",
    2: "Split",
    3: "Snap",
    4: "Weld",
    5: "Accept",
    6: "Refuse",
    7: "Base",
    8: "Sides",
    9: "Ends",
    10: "Prune",
}
TASK = {0: "Unsupported", 1: "Repair", 2: "Shelf", 3: "Tray", 4: "Cleanup", 5: "Channel"}
FIELDS = (
    "Intent",
    "Status",
    "Steps",
    "Call1",
    "Call2",
    "Call3",
    "Call4",
    "Call5",
    "Scope V",
    "Preview V",
    "Measure A",
    "Measure B",
)
INPUTS = dict(
    Scope="GEOMETRY",
    Preview="GEOMETRY",
    Request="STRING",
    Intent="INT",
    Status="INT",
    Steps="INT",
    Clearance="FLOAT",
    **{k: "INT" for k in FIELDS[3:8]},
)
MID = -0.075
YAW = 0.48
PITCH = 0.70


def lattice(m, cx):
    """Drafting lines parallel to projected X and Y; clip to the pane."""
    for dx, dy in ((cos(YAW), -sin(YAW) * sin(PITCH)), (sin(YAW), cos(YAW) * sin(PITCH))):
        for i in range(-16, 17):
            offset = 0.32 * i
            lo = max(
                (-3.99 + dy * offset) / dx,
                min((-2.068 - dx * offset) / dy, (2.068 - dx * offset) / dy),
            )
            hi = min(
                (3.99 + dy * offset) / dx,
                max((-2.068 - dx * offset) / dy, (2.068 - dx * offset) / dy),
            )
            if hi - lo > 0.02:
                m.stroke(
                    "2B3D54",
                    0.001,
                    0.009,
                    [(cx + dx * t - dy * offset, MID + dy * t + dx * offset) for t in (lo, hi)],
                    False,
                )


def stage(native=False, bridge=False):
    """Create a camera for this scene and share the chassis mesh with Agent 01."""
    scene = bpy.context.scene
    screen.stage()
    scene.camera.name = "Studio • front camera"
    scene.camera.data.name = "Studio • orthographic"
    scene.world.name = "Studio • desk"
    scene.render.filepath = "//studio.png"
    shell = bpy.data.collections.get("Display • chassis and stand")
    if not shell:
        shell = bpy.data.collections.new("Studio • hardware")
        scene.collection.children.link(shell)
        monitor(shell)
    elif shell.name not in scene.collection.children:
        scene.collection.children.link(shell)
    c = bpy.data.collections.new("Studio • comparison panels")
    scene.collection.children.link(c)
    m = Mesh()
    m.rect(BASE, 0, 0, 0, 16, 9)
    m.rect(DARK, 0.132, 0, 3.58, 16, 1.84)
    m.rect(BAR, 0.139, 0, 2.325, 16, 0.67)
    m.rect(BAR, 0.139, 0, -2.52, 16, 0.74)
    m.rect(DARK, 0.132, 0, -3.695, 16, 1.61)
    m.rect(DARK, 0.145, 0, -0.115, 0.032, 5.55)
    m.rect(RULE, 0.149, 0, 3.105, 15.37, 0.709, 0.119)
    m.rect("243551", 0.152, 0, 3.105, 15.34, 0.679, 0.105)
    m.stroke(SKY, 0.166, 0.042, [(-7.397, 3.215), (-7.268, 3.105), (-7.397, 2.995)])
    m.label("Request", -7.079, 3.105, 0.293, SKY)
    m.rect("4D6584", 0.162, -5.894, 3.105, 0.016, 0.306)
    # Three stacked planes in the same palette as the scope and tray.
    for j, ink in enumerate((MINT, "FFB87C", SKY)):
        y = 3.864 + j * 0.133
        m.flat(
            ink, 0.152 + j * 0.004, [(-7.48, y + 0.13), (-7.204, y), (-7.48, y - 0.13), (-7.756, y)]
        )
    m.label("Blender²", -7.016, 4.0, 0.452, WHITE)
    m.label("Agent", -5.233, 4.0, 0.452, SKY)
    m.rect("30455D", 0.147, -3.675, 4.0, 0.568, 0.413, 0.074)
    m.label("04" if bridge else "03" if native else "02", -3.675, 4.0, 0.293, SKY, "CENTER")
    m.label("Geometry Nodes  /  Execution" if bridge else "Native  /  Geometry Nodes" if native else "Studio", -3.148, 4.0, 0.359, SOFT)
    m.label("Planner  /  Local llama.cpp" if bridge else "Edit Request in the Modifiers tab", 7.664, 4.0, 0.304, SOFT, "RIGHT")
    m.finish("Studio • heading and request", c)

    m = Mesh()
    for x, title in zip(AXES, ["Scope", "Preview"]):
        lattice(m, x)
        m.label(title, x - 3.648, 2.33, 0.359, WHITE)
        m.label("Vertices", x - 2.004, 2.33, 0.236, LABEL)
        m.rect(RULE, 0.15, x - 0.224, 2.33, 0.013, 0.265)
        # Subtle fiducials at the corners of both drawing planes.
        for i in (-1, 1):
            for j in (-1, 1):
                xx, yy = x + i * 3.717, MID + j * 1.833
                m.stroke(
                    "51647C", 0.004, 0.019, [(xx - 0.165 * i, yy), (xx, yy), (xx, yy - 0.165 * j)]
                )
    for x in (-4, 4):
        m.rect(RULE, 0.149, x, -2.52, 0.014, 0.316)
    m.label("Result" if native else "Task", -7.644, -2.52, 0.29, SOFT)
    m.label("CPU steps", 4.36, -2.52, 0.29, SOFT)
    m.label("Last five calls" if bridge else "Action trace", -7.644, -3.298, 0.313, WHITE)
    for x in LOG[:-1]:
        m.stroke("67829C", 0.152, 0.023, [(x + 1.168, -3.934), (x + 1.918, -3.934)])
        m.stroke(
            LABEL, 0.155, 0.027, [(x + 1.728, -3.855), (x + 1.817, -3.934), (x + 1.728, -4.013)]
        )
    m.finish("Studio • drafting grid and log", c)
    return scene.camera


def span(g, geo):
    b = g.node("GeometryNodeBoundBox", {0: geo}).outputs
    return g.vec("SCALE", g.vec("ADD", b["Min"], b["Max"]), 0.5), g.vec(
        "SUBTRACT", b["Max"], b["Min"]
    )


def project():
    """Orthonormal basis shared by the source and the candidate."""
    g = G("AG Studio Project", GEO, GEO)
    src = g.i[0]
    v = g.vec
    r = (cos(YAW), sin(YAW), 0)
    u = (-sin(YAW) * sin(PITCH), cos(YAW) * sin(PITCH), cos(PITCH))
    f = v("CROSS_PRODUCT", r, u)
    normal = g.node("GeometryNodeInputNormal").outputs["True Normal"]
    brightness = v("DOT_PRODUCT", normal, (-0.34, -0.5, 0.796))
    geo = g.store(src, "ag_light", brightness, "FLOAT", domain="FACE")
    # Distinguish exposed edges and loose points before the projection.
    adjacent = g.node("GeometryNodeInputMeshEdgeNeighbors").outputs["Face Count"]
    geo = g.store(geo, "ag_rim", g.eq(adjacent, 1), domain="EDGE")
    loose = g.node("GeometryNodeInputMeshVertexNeighbors").outputs["Face Count"]
    geo = g.store(geo, "ag_loose", g.eq(loose, 0))
    p = g.xyz(*(v("DOT_PRODUCT", g.pos, axis) for axis in (r, u, f)))
    return g.finish(dict(Geometry=renderer.put(g, geo, p)))


def draw():
    g = G("AG Studio Surface", dict(**GEO, Center="VECTOR", Scale="FLOAT", Cleanup="BOOLEAN"), GEO)
    geo, center, scale, clean = g.i[:4]
    v, m = g.vec, g.math
    q = v("SCALE", v("SUBTRACT", g.pos, center), scale)
    p = v("ADD", v("MULTIPLY", q, (1.0, 1.0, 0.009)), (0, 0, 0.061))
    shape = renderer.put(g, geo, p)
    part = g.cmp("GREATER_THAN", g.attr("ag_part"), 0)
    colors = [
        ("31558A", "417FC4", "59A1EB", "94D3FF"),
        ("A55238", "CA7046", "E78B57", "FFC588"),
        ("217564", "30A786", "4FC7A2", "9DF5CE"),
    ]
    light = g.attr("ag_light", "FLOAT")
    palette = g.sel(part, 2, g.sel(g.eq(g.attr("ag_asset"), 2), 1))
    for j, row in enumerate(colors):
        active = g.eq(palette, j)
        for k, color in enumerate(row):
            select = (
                active
                if k == 0
                else g.both(active, m("GREATER_THAN", light, (-0.1, 0.25, 0.69)[k - 1]))
            )
            shape = setmat(g, shape, color, select)
    # Lift strokes only enough to sit above their incident faces.
    lines = wire(g, shape, True, "D1E4F2", 0.0075, 0.00024)
    open_edges = wire(g, shape, g.both(clean, g.attr("ag_rim")), RED, 0.023, 0.00061)
    loose = g.both(clean, g.attr("ag_loose"))
    marks = g.join(
        dots(g, shape, loose, DARK, 0.109, 0.109),
        dots(g, shape, loose, RED, 0.082, 0.112),
        dots(g, shape, loose, DARK, 0.034, 0.114),
    )
    return g.finish(dict(Geometry=g.join(shape, lines, open_edges, marks)))


def frame():
    g = G("AG Studio Framing", dict(Scope="GEOMETRY", Assembly="GEOMETRY", Cleanup="BOOLEAN"), GEO)
    m = g.math
    models = [g.call("AG Studio Project", {0: g.i[i]}).outputs[0] for i in range(2)]
    center, dims = span(g, g.join(*models))
    # Keep the two panes at exactly the same scale and origin on every edit.
    ratios = [
        m("DIVIDE", limit, m("MAXIMUM", size, 0.0001))
        for limit, size in zip((6.86, 3.47, 9.0), xyz(g, dims))
    ]
    scale = m("MINIMUM", ratios[0], m("MINIMUM", ratios[1], ratios[2]))
    parts = []
    for x, model in zip(AXES, models):
        flat = g.call(
            "AG Studio Surface", {0: model, 1: center, 2: scale, 3: g.i["Cleanup"]}
        ).outputs[0]
        parts.append(place(g, flat, x, MID, 0))
    return g.finish(dict(Geometry=g.join(*parts)))


def join_str(g, *values):
    n = g.node("GeometryNodeStringJoin")
    # Multi-input links are prepended by Blender's node-tree Python API.
    for val in reversed(values):
        s = (
            val
            if not isinstance(val, str)
            else g.node("FunctionNodeInputString", string=val).outputs[0]
        )
        g.tree.links.new(s, n.inputs["Strings"])
    return n.outputs[0]


def metric(g, key, value, x, y, size, color, align="RIGHT", label=None):
    return text(
        g,
        label if label is not None else number(g, value),
        x,
        y,
        size,
        color,
        align,
        FIELDS.index(key) + 1,
        value,
    )


def request_text(g):
    req = g.i["Request"]
    clean = req
    for ch in ("\n", "\t", "\r"):
        clean = g.node("FunctionNodeReplaceString", {0: clean, 1: ch, 2: " "}).outputs[0]
    head = g.node("FunctionNodeSliceString", {0: clean, 1: 0, 2: 56}).outputs[0]
    length = g.node("FunctionNodeStringLength", {0: req}).outputs[0]
    label = g.switch("STRING", g.cmp("GREATER_THAN", length, 56), head, join_str(g, head, "..."))
    typed = text(g, label, 0, 0, 0.364, WHITE, "LEFT")
    _, dim = span(g, typed)
    width, height, _ = xyz(g, dim)
    m = g.math
    fit = m(
        "MINIMUM",
        m("DIVIDE", 13.0, m("MAXIMUM", width, 13.0)),
        m("DIVIDE", 0.47, m("MAXIMUM", height, 0.47)),
    )
    scaled = g.node("GeometryNodeTransform", {0: typed, "Scale": g.xyz(fit, fit, 1)}).outputs[0]
    return place(g, scaled, -5.62, 3.105, 0)


def readouts():
    g = G("AG Studio Readouts", INPUTS, GEO)
    rows = [request_text(g)]
    status = g.i["Status"]
    intent = g.i["Intent"]
    clean = g.any(g.eq(intent, 4),g.eq(intent, 1))
    passed = g.eq(status, 1)
    key = pick(g, intent, TASK, "Unsupported")
    rows.append(metric(g, "Intent", intent, -4.327, -2.52, 0.33, SKY, label=key))
    rows.append(metric(g, "Steps", g.i["Steps"], 7.645, -2.52, 0.33, WHITE))
    outcome = pick(
        g,
        status,
        {
            1: "Checks passed",
            2: "Refused • try “Fit a tray” or “Clean up these meshes”",
            3: "Checks failed",
            4: "No change needed",
        },
        "Awaiting request",
    )
    accent = g.switch("MATERIAL", passed, material(AMBER), material(MINT))
    accent = g.switch("MATERIAL", g.eq(status, 3), accent, material(RED))
    rows.append(metric(g, "Status", status, 7.645, -3.298, 0.309, accent, label=outcome))
    for i, x in enumerate(AXES):
        mesh = g.i[i]
        count = g.node("GeometryNodeAttributeDomainSize", {0: mesh}, component="MESH").outputs[
            "Point Count"
        ]
        rows.append(metric(g, ("Scope V", "Preview V")[i], count, x - 0.54, 2.33, 0.288, WHITE))
        _, dim = span(g, mesh)
        a, b, c = [number(g, s, 2) for s in xyz(g, dim)]
        size = join_str(g, a, " × ", b, " × ", c, " m")
        size = g.switch("STRING", g.eq(count, 0), size, "-")
        rows.append(text(g, size, x + 3.629, 2.33, 0.281, SOFT))
    faces = g.node("GeometryNodeInputMeshVertexNeighbors").outputs["Face Count"]
    loose = stat(g, g.i[0], g.eq(faces, 0))["Sum"]
    adjacent = g.node("GeometryNodeInputMeshEdgeNeighbors").outputs["Face Count"]
    edge = g.node(
        "GeometryNodeAttributeStatistic",
        {"Geometry": g.i[0], "Attribute": g.eq(adjacent, 1)},
        domain="EDGE",
        data_type="FLOAT",
    ).outputs["Sum"]
    part = stat(g, g.i[1], g.attr("ag_part"))["Max"]
    gap = g.i["Clearance"]
    raw = g.math("ROUND", g.math("MULTIPLY", 1000.0, gap))
    for i, (left, right, val, alternate) in enumerate(
        [("Clearance", "Loose points", raw, loose), ("Parts", "Boundary edges", part, edge)]
    ):
        x = 0.355 + i * 4
        rows.append(
            text(g, g.switch("STRING", clean, left, right), x - 4.0, -2.52, 0.291, SOFT, "LEFT")
        )
        value = g.sel(clean, alternate, val)
        label = number(g, value)
        if not i:
            label = g.switch("STRING", clean, join_str(g, number(g, raw), " mm"), label)
        label = g.switch("STRING", g.eq(intent, 0), label, "-")
        rows.append(
            metric(
                g, ("Measure A", "Measure B")[i], value, x - 0.685, -2.52, 0.328, WHITE, label=label
            )
        )
    for i, x in enumerate(LOG):
        name = f"Call{i+1}"
        op = g.i[name]
        used = g.cmp("GREATER_THAN", op, 0)
        terminal = g.any(g.eq(op, 5), g.eq(op, 6))
        ink = g.switch("MATERIAL", used, material(LABEL), material(WHITE))
        fill = g.switch("MATERIAL", used, material("1F2C3D"), material("344C6A"))
        ink = g.switch("MATERIAL", terminal, ink, material(DARK))
        fill = g.switch("MATERIAL", terminal, fill, accent)
        rows.append(box(g, dict(x=x, y=-3.934, w=2.443, h=0.652), fill))
        rows.append(metric(g, name, op, x, -3.934, 0.329, ink, "CENTER", pick(g, op, ACTIONS)))
    geo = g.store(g.store(g.join(*rows), "ag_clearance", gap, "FLOAT"), "ag_intent", intent)
    return g.finish(dict(Geometry=geo))


def build():
    if not bpy.data.node_groups.get("BC_Text_LEFT"):
        screen.ui_parts()
    if not bpy.data.node_groups.get("B2_Stroke"):
        renderer.lines()
    project()
    draw()
    frame()
    readouts()
    g = G("AG Studio Display", INPUTS, GEO)
    src, preview = g.i["Scope"], g.i["Preview"]
    intent = g.i["Intent"]
    fit = g.any(*(g.eq(intent, k) for k in (2, 3, 5)))
    assembly = g.switch(
        "GEOMETRY", g.both(fit, g.eq(g.i["Status"], 1)), preview, g.join(src, preview)
    )
    geo = g.call("AG Studio Framing", {0: src, 1: assembly, 2: g.eq(intent, 4)}).outputs[0]
    labels = g.call("AG Studio Readouts", {k: g.i[k] for k in INPUTS}).outputs[0]
    return g.finish(dict(Geometry=g.join(geo, labels)))
