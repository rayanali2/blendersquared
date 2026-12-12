"""Physical terminal and live Geometry Nodes screen for the two-object transformer computer."""

import bpy
from src.nodes import Graph
from app import PROMPTS
from src.shell import Mesh, monitor, icon, material
from src.renderer import SCENE

BUTTONS = [
    dict(cmd=i + 1, x=-5.8, y=y, w=3.90, h=0.99) for i, y in enumerate((2.48, 1.355, 0.23, -0.895))
] + [
    dict(cmd=5, x=-5.8, y=-2.018, w=3.90, h=0.76),
    dict(cmd=6, x=-0.70, y=-2.744, w=5.32, h=0.75),
    dict(cmd=7, x=5.10, y=-2.744, w=5.32, h=0.75),
]

TEXT, MUTED, DIM = "F1F5FC", "BBC7DA", "94A5BE"
PANEL, WELL, RULE, STRIP = "202834", "171E2A", "39475C", "111823"
BLUE, MINT, ORANGE, RED = "B2C0FF", "79E7C3", "FFB16C", "FF908A"
TARGETS = (ORANGE, "76DDF8")
GEO = dict(Geometry="GEOMETRY")
VIEW_X, VIEW_Y = 2.20, 0.55
MAG = 11.6 / 10.2
# The first and final slots hold the program delimiters. Four triples between
# them carry a verb, target ID and operand. The labels below each triple are
# calculated from those bytes, independently of the preset descriptions.
BYTE_X = (
    -3.075,
    -2.213,
    -1.590,
    -0.967,
    0.033,
    0.656,
    1.279,
    2.279,
    2.902,
    3.525,
    4.525,
    5.148,
    5.771,
    6.65,
)
BYTE_X = tuple(VIEW_X + (x - 1.7875) * 1.08 for x in BYTE_X)
SHAPES = {5: "Cube", 6: "Sphere"}
ACTIONS = {8: "Grow", 9: "Subdivide"}


def stage():
    scene = bpy.context.scene
    scene.world = bpy.data.worlds.new("Night desk")
    scene.world.color = (0.022, 0.033, 0.059)
    scene.render.engine = "BLENDER_WORKBENCH"
    scene.render.resolution_x = 2240
    scene.render.resolution_y = 1520
    scene.render.resolution_percentage = 100
    scene.view_settings.view_transform = "Standard"
    scene.render.image_settings.file_format = "PNG"
    scene.render.filepath = "//preview.png"
    camera = bpy.data.cameras.new("Orthographic display")
    lens = bpy.data.objects.new("Monitor camera", camera)
    scene.collection.objects.link(lens)
    scene.camera = lens
    lens.location = (0, -0.80, 28)
    camera.type = "ORTHO"
    camera.ortho_scale = 17.95
    lens.hide_select = True

    def flat(s):
        s.light = "FLAT"
        s.color_type = "MATERIAL"
        s.background_type = "WORLD"
        s.show_object_outline = s.show_shadows = False
        s.show_specular_highlight = s.show_cavity = False

    flat(scene.display.shading)
    for area in bpy.context.screen.areas:
        if area.type == "PROPERTIES":
            area.spaces.active.context = "MODIFIER"
        elif area.type == "VIEW_3D":
            space = area.spaces.active
            space.shading.type = "SOLID"
            flat(space.shading)
            space.overlay.show_overlays = False
            space.show_gizmo = space.show_region_toolbar = space.show_region_ui = False
            space.clip_start = 0.05
            space.clip_end = 100
            rv = space.region_3d
            rv.view_location = (0, -0.8, 0)
            rv.view_rotation = (1, 0, 0, 0)
            rv.view_distance = 14.2
            rv.view_perspective = "ORTHO"


def bezel():
    hardware = bpy.data.collections.new("Display • chassis and stand")
    c = bpy.data.collections.new("Interface • fixed labels and chrome")
    bpy.context.scene.collection.children.link(hardware)
    bpy.context.scene.collection.children.link(c)
    monitor(hardware)
    details = Mesh()
    # Perforated lower fascia, vented side plates and the inset pedestal badge.
    for side in (-1, 1):
        for i in range(24):
            for row in (-1, 1):
                details.dot(
                    "343C47", 0.174, side * (4.59 + i * 0.093), -4.692 + row * 0.038, 0.021, 8
                )
        for i in range(18):
            y = 3.63 - i * 0.153
            ids = details.vertices(
                [
                    (side * 8.43, y + v, z)
                    for v, z in ((0, -0.46), (0.057, -0.46), (0.057, -0.10), (0, -0.10))
                ]
            )
            details.face("263143", ids if side > 0 else ids[::-1])
    details.rect("53657C", -0.836, 0, -5.942, 0.744, 0.151, 0.064)
    for i in range(7):
        details.rect("B7C6D9", -0.827, (i - 3) * 0.082, -5.942, 0.034, 0.07, 0.012)
    details.finish("Terminal • grilles and trim", hardware)
    masthead(c)
    prompt_rail(c)
    workbench(c)
    footer(c)


def masthead(c):
    m = Mesh()
    m.rect("323C4C", 0, 0, 0, 16, 9)
    m.rect(STRIP, 0.14, 0, 4.08, 16, 0.84)
    # A dual-channel processor mark mirrors the two live target badges.
    x, y = -7.475, 4.08
    for d in (-1, 1):
        for k in (-0.12, 0, 0.12):
            m.rect(DIM, 0.15, x + k, y + d * 0.237, 0.043, 0.10, 0.013)
            m.rect(DIM, 0.15, x + d * 0.237, y + k, 0.10, 0.043, 0.013)
    m.rect(TEXT, 0.16, x, y, 0.407, 0.407, 0.075)
    m.rect(STRIP, 0.17, x, y, 0.313, 0.313, 0.042)
    for i, color in enumerate(TARGETS):
        m.rect(color, 0.18, x + (0.059 if i else -0.059), y, 0.091, 0.218, 0.020)
    m.label("Blender²", -7.03, y, 0.428, TEXT)
    m.label("Computer", -5.34, y, 0.428, BLUE)
    m.rect("313C5A", 0.15, -3.08, y, 0.57, 0.39, 0.069)
    m.label("02", -3.08, y, 0.30, BLUE, "CENTER")
    m.rect(RULE, 0.15, -2.474, y, 0.017, 0.35)
    m.label("Causal transformer", -2.19, y, 0.307, TEXT)
    m.label("1 head   /   12 wide", 0.85, y, 0.261, MUTED)
    for dy in (-0.118, 0.118):
        m.stroke(MINT, 0.158, 0.024, [(4.74, y + dy), (5.012, y)])
        m.dot(MINT, 0.162, 4.74, y + dy, 0.063)
    m.dot(MINT, 0.162, 5.012, y, 0.068)
    m.label("Geometry Nodes", 5.24, y, 0.318, TEXT)
    m.finish("Terminal • masthead", c)


def badge(m, x, y, i, side=0.31):
    m.rect(TARGETS[i], 0.169, x, y, side, side, 0.054)
    m.label("AB"[i], x, y, 0.81 * side, STRIP, "CENTER")


def prompt_rail(c):
    m = Mesh()
    m.rect(PANEL, 0.13, -5.8, 0.195, 4.4, 6.93)
    m.rect(STRIP, 0.14, -3.61, 0.195, 0.023, 6.93)
    m.label("Prompt presets", -7.70, 3.328, 0.339, TEXT)
    for i, fields in enumerate(PROMPTS):
        b = BUTTONS[i]
        x, y, w, h = (b[k] for k in ("x", "y", "w", "h"))
        m.rect("455167", 0.144, x, y, w, h, 0.085)
        m.rect("2C3647", 0.15, x, y, w - 0.024, h - 0.024, 0.076)
        for j, dy in enumerate((0.202, -0.202)):
            badge(m, -7.438, y + dy, j)
            shape, action = fields[j], fields[j + 2]
            m.label(SHAPES[shape], -7.109, y + dy, 0.271, TEXT)
            # Arrow indicates the requested binding, independent of installation.
            xx, yy = -5.945, y + dy
            m.stroke(DIM, 0.17, 0.017, [(xx - 0.122, yy), (xx + 0.107, yy)])
            m.stroke(
                DIM,
                0.17,
                0.017,
                [(xx + 0.051, yy + 0.056), (xx + 0.107, yy), (xx + 0.051, yy - 0.056)],
            )
            m.label(ACTIONS[action], -5.606, y + dy, 0.271, TEXT)
    b = BUTTONS[4]
    x, y, w, h = (b[k] for k in ("x", "y", "w", "h"))
    m.rect(BLUE, 0.15, x, y, w, h, 0.085)
    m.flat(STRIP, 0.16, [(x - 0.586, y + 0.125), (x - 0.586, y - 0.125), (x - 0.38, y)])
    m.label("Boot", x - 0.236, y, 0.375, STRIP)
    m.rect("364254", 0.15, -7.464, -2.843, 0.55, 0.39, 0.055)
    m.label("F3", -7.464, -2.843, 0.281, TEXT, "CENTER")
    m.label("BC Click", -7.04, -2.843, 0.285, BLUE)
    m.label("for each press", -5.712, -2.843, 0.255, MUTED)
    m.finish("Terminal • prompt selector", c)


def workbench(c):
    m = Mesh()
    m.rect(WELL, 0.13, VIEW_X, 3.219, 11.6, 0.882)
    m.rect(WELL, 0.13, VIEW_X, -2.71, 11.6, 1.12)
    for y in (3.215, -2.727):
        m.rect(RULE, 0.14, VIEW_X, y, 0.013, 0.52)
    for i, b in enumerate(BUTTONS[5:]):
        x = b["x"]
        badge(m, x - 2.405, 3.215, i, 0.414)
        for dx, key in ((-0.524, "Verts"), (0.676, "Faces"), (1.953, "X width")):
            m.label(key, x + dx, 3.416, 0.213, DIM, "CENTER", spacing=1.05)
        m.rect(RULE, 0.147, x - 1.038, 3.215, 0.013, 0.535)
    m.finish("Terminal • live model frame", c)


def footer(c):
    m = Mesh()
    m.rect(STRIP, 0.14, 0, -3.885, 16, 1.23)
    m.rect(RULE, 0.15, -3.61, -3.894, 0.014, 0.823)
    m.label("CPU", -7.70, -3.631, 0.27, MUTED)
    m.label("steps", -6.39, -3.631, 0.258, MUTED)
    m.label("Program bytes", -7.70, -4.137, 0.321, TEXT)
    for xx in BYTE_X:
        m.rect("303D50", 0.145, xx, -3.687, 0.589, 0.521, 0.064)
    m.label("Begin", BYTE_X[0], -4.197, 0.209, DIM, "CENTER")
    m.label("End", BYTE_X[-1], -4.197, 0.209, DIM, "CENTER")
    m.finish("Terminal • output memory", c)


def ui_parts():
    for anchor in ("LEFT", "RIGHT", "CENTER"):
        g = Graph("BC_Text_" + anchor, dict(Text="STRING", Size="FLOAT", Ink="MATERIAL"), GEO)
        curves = g.node(
            "GeometryNodeStringToCurves",
            {"String": g.i[0], "Size": g.i[1]},
            align_x=anchor,
            align_y="MIDDLE",
        ).outputs[0]
        real = g.node("GeometryNodeRealizeInstances", {0: curves}).outputs[0]
        faces = g.node("GeometryNodeFillCurve", {0: real}, mode="TRIANGLES").outputs[0]
        g.finish(dict(Geometry=g.node("GeometryNodeSetMaterial", {0: faces, 2: g.i[2]}).outputs[0]))
    g = Graph("BC_Rounded_Rect", dict(Width="FLOAT", Height="FLOAT", Ink="MATERIAL"), GEO)
    curve = g.node("GeometryNodeCurvePrimitiveQuadrilateral", {0: g.i[0], 1: g.i[1]}).outputs[0]
    rounding = g.node(
        "GeometryNodeFilletCurve", {"Curve": curve, "Radius": 0.08, "Count": 6}, mode="POLY"
    ).outputs[0]
    fill = g.node("GeometryNodeFillCurve", {0: rounding}, mode="NGONS").outputs[0]
    g.finish(dict(Geometry=g.node("GeometryNodeSetMaterial", {0: fill, 2: g.i[2]}).outputs[0]))


def pick(g, value, labels, fallback="?"):
    text = fallback
    for code, label in labels.items():
        text = g.switch("STRING", g.cmp("EQUAL", value, code), text, label)
    return text


def number(g, val, precision=None):
    if precision is None:
        return g.node("FunctionNodeValueToString", {0: val}, data_type="INT").outputs[0]
    return g.node("FunctionNodeValueToString", {0: val, 1: precision}, data_type="FLOAT").outputs[0]


def place(g, geo, x, y, z):
    pos = (x, y, z) if isinstance(y, (float, int)) else g.xyz(x, y, z)
    return g.node("GeometryNodeTransform", {0: geo, "Translation": pos}).outputs[0]


def text(g, value, x, y, size, ink, align="RIGHT", metric=0, raw=0):
    color = material(ink) if isinstance(ink, str) else ink
    geo = g.call("BC_Text_" + align, {0: value, 1: size, 2: color}).outputs[0]
    if metric:
        geo = g.store(g.store(geo, "bc_metric", metric), "bc_readout", raw)
    return place(g, geo, x, y, 0.198)


def box(g, btn, color, z=0.154, pad=0, y=None):
    geo = g.call("BC_Rounded_Rect", {0: btn["w"] - pad, 1: btn["h"] - pad, 2: color}).outputs[0]
    return place(g, geo, btn["x"], btn["y"] if y is None else y, z)


def state(g, name):
    return g.sample(g.i[0], g.attr("bc_" + name))


def prompt_group():
    g = Graph("BC_Prompt_Highlight", GEO, GEO)
    idx = state(g, "prompt")
    valid = g.bool("AND", g.cmp("GREATER_EQUAL", idx, 0), g.cmp("LESS_THAN", idx, 4))
    y = g.math("SUBTRACT", BUTTONS[0]["y"], g.math("MULTIPLY", 1.125, idx))
    band = g.join(
        box(g, BUTTONS[0], material(BLUE), y=y),
        box(g, BUTTONS[0], material("3B4A70"), 0.157, 0.036, y),
    )
    active = g.node("GeometryNodeSwitch", {0: valid, 2: band}, input_type="GEOMETRY").outputs[0]
    g.finish(dict(Geometry=active))


def trace_group():
    g = Graph("BC_Program_Bytes", GEO, GEO)
    count = state(g, "count")
    values = [state(g, "t" + str(i)) for i in range(14)]
    lit = []
    # Target IDs come from actual RAM slots, including when records change order.
    for k in (1, 4, 7, 10):
        op, owner = values[k : k + 2]
        ink = g.switch(
            "MATERIAL", g.cmp("EQUAL", owner, 4), material(TARGETS[0]), material(TARGETS[1])
        )
        key = g.math("ADD", g.math("MULTIPLY", op, 10), owner)
        label = pick(g, key, {23: "Create A", 24: "Create B", 73: "Bind A", 74: "Bind B"}, "-")
        lit.append(text(g, label, BYTE_X[k + 1], -4.197, 0.234, ink, "CENTER"))
        for i in (k, k + 1, k + 2):
            val = g.switch("STRING", g.cmp("LESS_THAN", i, count), "-", number(g, values[i]))
            lit.append(
                text(
                    g,
                    val,
                    BYTE_X[i],
                    -3.687,
                    0.338,
                    ink if i > k else MUTED,
                    "CENTER",
                    20 + i,
                    values[i],
                )
            )
    for i in (0, 13):
        value = g.switch("STRING", g.cmp("LESS_THAN", i, count), "-", number(g, values[i]))
        lit.append(text(g, value, BYTE_X[i], -3.687, 0.338, TEXT, "CENTER", 20 + i, values[i]))
    error, steps, status = (state(g, k) for k in ("error", "steps", "status"))
    cpu = pick(g, status, {0: "Ready", 1: "Halted"}, "Fault")
    status_label = pick(
        g,
        error,
        {0: cpu, 1: "Bad prompt", 2: "CPU fault", 3: "Bad count", 4: "Invalid app"},
        "Fault",
    )
    color = g.switch("MATERIAL", g.cmp("EQUAL", error, 0), material(RED), material(MINT))
    lit += [
        text(g, number(g, steps), -6.505, -3.631, 0.288, TEXT, metric=15, raw=steps),
        text(g, status_label, -3.887, -3.631, 0.281, color, metric=16, raw=error),
        text(g, number(g, count), -3.887, -4.137, 0.307, TEXT, metric=17, raw=count),
    ]
    g.finish(dict(Geometry=g.join(*lit)))


def app_group(i):
    g = Graph("BC_Binding_" + "AB"[i], dict(**GEO, Model="GEOMETRY"), GEO)
    action = state(g, "action" + str(i))
    shape = state(g, "shape" + str(i))
    valid = g.bool("OR", g.cmp("EQUAL", action, 8), g.cmp("EQUAL", action, 9))
    title = pick(g, shape, SHAPES, "Empty")
    b = BUTTONS[i + 5]
    x = b["x"]
    color = g.switch("MATERIAL", valid, material(RULE), material(TARGETS[i]))
    # Both the visible label and its click handler use the same parsed binding.
    caption = pick(g, action, {8: "Grow " + "AB"[i], 9: "Subdivide " + "AB"[i]}, "No binding")
    ink = g.switch("MATERIAL", valid, material(MUTED), material(STRIP))
    base = 1 + i * 6
    pieces = [
        text(g, title, x - 2.052, 3.215, 0.316, TEXT, "LEFT", base, shape),
        box(g, b, color),
        text(g, caption, x, b["y"], 0.356, ink, "CENTER", base + 1, action),
    ]
    model = g.node(
        "GeometryNodeSeparateGeometry",
        {0: g.i["Model"], 1: g.cmp("EQUAL", g.attr("b2_object"), 3 + i)},
        "Model by owner ID",
        domain="POINT",
    ).outputs[0]
    counts = g.node("GeometryNodeAttributeDomainSize", {0: model}).outputs
    bounds = g.node("GeometryNodeBoundBox", {0: model}).outputs
    extent = g.vec("SUBTRACT", bounds["Max"], bounds["Min"])
    width = g.node("ShaderNodeSeparateXYZ", {0: extent}).outputs[0]
    for j, val in enumerate((counts["Point Count"], counts["Face Count"], width)):
        raw = val if j < 2 else g.math("ROUND", g.math("MULTIPLY", val, 1000))
        value = number(g, val, None if j < 2 else 3)
        value = g.switch("STRING", valid, "-", value)
        xx = x + (-0.524, 0.676, 1.953)[j]
        pieces.append(text(g, value, xx, 3.070, 0.311, TEXT, "CENTER", base + 2 + j, raw))
    g.finish(dict(Geometry=g.join(*pieces)))


def fit_camera():
    # Projective fit with positive-forward depth. Each vertex must satisfy
    # focal * |u| / (d + z) <= its screen margin along each axis.
    g = Graph("BC_Frame_Both", SCENE, dict(Distance="FLOAT"))
    frame = g.call("B2_Camera", dict(Yaw=g.i["Yaw"], Pitch=g.i["Pitch"], Distance=0.0)).outputs
    coords = g.call(
        "B2_ViewSpace", {0: g.pos, **{key: frame[key] for key in ("Eye", "Right", "Up", "Forward")}}
    ).outputs[0]
    x, y, z = g.node("ShaderNodeSeparateXYZ", {0: coords}).outputs
    m = g.math
    dx = m("MULTIPLY", m("ABSOLUTE", x), MAG * 10 / 5.57)
    dy = m("MAXIMUM", m("MULTIPLY", y, MAG * 10 / 2.044), m("MULTIPLY", y, -MAG * 10 / 2.51))
    distance = m("SUBTRACT", m("MAXIMUM", dx, dy), z)
    largest = g.node(
        "GeometryNodeAttributeStatistic",
        {"Geometry": g.i[0], "Attribute": distance},
        "Fit every real vertex",
        domain="POINT",
    ).outputs["Max"]
    g.finish(dict(Distance=m("MAXIMUM", largest, g.i["Distance"])))


def build():
    stage()
    bezel()
    ui_parts()
    prompt_group()
    trace_group()
    app_group(0)
    app_group(1)
    fit_camera()
    g = Graph("BC_Screen", GEO, GEO)
    src = g.i[0]
    s = g.call("B2_Command_Read", {0: src}).outputs
    view_inputs = {k: s[k] for k in SCENE}
    view_inputs["Distance"] = g.call("BC_Frame_Both", view_inputs).outputs[0]
    view = g.call("B2_Render", view_inputs).outputs[0]
    wires = [
        g.node("GeometryNodeMaterialSelection", {0: bpy.data.materials["B2 · " + name]}).outputs[0]
        for name in ("Active", "Wire")
    ]
    wire = g.bool("OR", *wires)
    for i, ink in enumerate(("FF953D", "36C8EE")):
        sel = g.bool("AND", wire, g.cmp("EQUAL", g.attr("b2_object"), 3 + i))
        view = g.node(
            "GeometryNodeSetMaterial", {0: view, 1: sel, 2: material(ink)}, "Outline " + "AB"[i]
        ).outputs[0]
    view = g.node(
        "GeometryNodeTransform",
        {0: view, "Translation": (VIEW_X + MAG * 0.5, VIEW_Y, 0), "Scale": (MAG, MAG, 1)},
        "Project the shared model",
    ).outputs[0]
    layers = [
        view,
        g.call("BC_Prompt_Highlight", {0: src}).outputs[0],
        g.call("BC_Program_Bytes", {0: src}).outputs[0],
    ]
    for slot in "AB":
        layers.append(g.call("BC_Binding_" + slot, {0: src, 1: s["Geometry"]}).outputs[0])
    tree = g.finish(dict(Geometry=g.join(*layers)))
    tree.is_modifier = True
    return tree
