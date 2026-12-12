"""Diagnostic bench. Re-evaluate any bounded prefix of any of three ROMs."""

import bpy
from cpu import G
from machine import GAS, OPS
from screen import (
    Mesh,
    BLUE,
    TEXT,
    WELL,
    STRIP,
    MINT,
    PANEL,
    ORANGE,
    MUTED,
    RULE,
    pick,
    number,
    text,
    SCENE,
)


def build():
    demo = bpy.context.scene
    demo.name = "01   Modeler"
    lab = bpy.data.scenes.new("02   CPU inspection")
    lab.world = demo.world
    lab.view_settings.view_transform = "Standard"
    lab.render.engine = "BLENDER_WORKBENCH"
    lab.render.resolution_x = 2240
    lab.render.resolution_y = 1520
    for k in [
        "light",
        "color_type",
        "background_type",
        "show_object_outline",
        "show_shadows",
        "show_specular_highlight",
        "show_cavity",
    ]:
        setattr(lab.display.shading, k, getattr(demo.display.shading, k))
    lab.collection.children.link(bpy.data.collections["Display • chassis and stand"])
    lab.collection.objects.link(demo.camera)
    lab.camera = demo.camera
    collection = bpy.data.collections.new("Processor • live trace and preview")
    demo.collection.children.link(collection)
    m = Mesh()
    m.rect(STRIP, 0, 0, 0, 16, 9)
    m.rect(PANEL, 0.05, -4.25, -0.1, 7, 7.32, 0.12)
    m.rect(WELL, 0.05, 3.64, -0.1, 8.26, 7.32, 0.12)
    m.label("CPU inspector", -7.68, 4.02, 0.46, TEXT)
    m.label("Program", -0.22, 4.02, 0.31, MUTED)
    m.label("Run to instruction", -7.42, 3.07, 0.34, MUTED)
    m.label("PC", -7.42, 2.36, 0.29, MUTED)
    m.label("Opcode", -5.7, 2.36, 0.29, MUTED)
    m.label("Operands", -3.1, 2.36, 0.29, MUTED)
    m.label("Registers", -7.42, 1.01, 0.355, TEXT)
    m.label("Output RAM", -0.1, 3.07, 0.36, TEXT)
    m.label("Parsed application", -0.1, 1.12, 0.34, MUTED)
    for i in range(4):
        x = 0.68 + 1.94 * i
        m.rect(PANEL, 0.09, x, 2.265, 1.82, 0.96, 0.09)
        for j in range(4):
            left = -7.49 + j * 1.62
            y = 0.24 - i * 0.718
            m.rect(WELL, 0.10, left + 0.76, y, 1.54, 0.623, 0.07)
            m.label("R" + str(i * 4 + j), left + 0.108, y, 0.239, MUTED)
    m.label("R9   dot      R10   best score      R11   winning byte", -7.36, -2.692, 0.259, BLUE)
    m.label("R7   context      R8   row      R13   tokens left", -7.36, -3.17, 0.259, BLUE)
    for y in [2.72, 1.46]:
        m.rect(RULE, 0.12, -4.25, y, 6.41, 0.012)
    m.label("Modifier   /   Gas steps through the ROM", -7.68, -4.125, 0.294, MUTED)
    m.label(
        "0   Firmware      1   Memory loop      2   Print squares",
        7.68,
        -4.125,
        0.285,
        BLUE,
        "RIGHT",
    )
    m.finish("Inspector • panel labels", collection)
    demo.collection.children.unlink(collection)
    lab.collection.children.link(collection)
    g = G(
        "BC Step Inspector",
        dict(Geometry="GEOMETRY", Gas="INT", Program="INT", Sphere="BOOLEAN", Subdivide="BOOLEAN"),
        dict(Geometry="GEOMETRY"),
    )
    gas, program, p, a = [g.i[k] for k in ("Gas", "Program", "Sphere", "Subdivide")]
    rom = g.call("BC Program ROM").outputs[0]
    for k, name in enumerate(["BC Loop ROM", "BC Squares ROM"], 1):
        rom = g.switch("GEOMETRY", g.eq(program, k), rom, g.call(name).outputs[0])
    o = g.call("BC CPU", dict(ROM=rom, Gas=gas, Debug=True, P=g.sel(p, 1), A=g.sel(a, 1))).outputs
    trace = o["Trace"]
    out = o["Output"]
    last = g.add(o["Steps"], -1)
    get = lambda k: g.read(trace, k, last)
    parts = []

    def string(v, x, y, n, col=TEXT, align="LEFT"):
        parts.append(text(g, v, x, y, n, col, align))

    def num(v, x, y, n, col=TEXT, align="LEFT"):
        string(number(g, v), x, y, n, col, align)

    string(
        pick(g, program, dict(enumerate(["Language model", "Memory loop", "Print squares"]))),
        1.24,
        4.02,
        0.361,
        BLUE,
    )
    string(
        pick(g, o["Status"], {8: "Paused", 1: "Halted"}, "Fault"), 7.58, 4.02, 0.346, MINT, "RIGHT"
    )
    num(o["Steps"], -1.21, 3.07, 0.5, ORANGE, "RIGHT")
    num(get("pc"), -7.42, 1.87, 0.408)
    string(pick(g, get("op"), dict(enumerate(OPS))), -5.7, 1.87, 0.41, MINT)
    for i, k in enumerate("dxy"):
        num(g.read(rom, k, get("pc")), -2.95 + i * 0.682, 1.87, 0.38, ORANGE)
    for i in range(16):
        num(
            get("R" + str(i)),
            -6.108 + (i % 4) * 1.62,
            0.24 - (i // 4) * 0.718,
            0.29,
            MINT if i in [9, 10, 11] else TEXT,
            "RIGHT",
        )
    for i in range(4):
        val = g.read(out, "token", i)
        string(
            g.switch("STRING", g.cmp("GREATER_THAN", o["Count"], i), "-", number(g, val)),
            0.68 + i * 1.94,
            2.265,
            0.557,
            MINT,
            "CENTER",
        )
    fields = {
        f"{k}{i}": g.read(out, v, i)
        for k, v in [("T", "token"), ("PC", "pc"), ("R", "score"), ("Step", "step")]
        for i in range(4)
    }
    parsed = g.call(
        "BC Parse and Install",
        dict(Status=o["Status"], Count=o["Count"], Steps=o["Steps"], **fields),
    ).outputs[0]
    s = g.call("B2_Command_Read", {"Geometry": parsed}).outputs
    valid = g.both(g.eq(program, 0), g.eq(o["Status"], 1), g.eq(g.read(parsed, "bc_count", 0), 4))
    view = g.call("B2_Render", {k: s[k] for k in SCENE}).outputs[0]
    view = g.node(
        "GeometryNodeTransform",
        {0: view, "Translation": (3.93, -1.286, 0.1), "Scale": (0.553, 0.553, 1)},
    ).outputs[0]
    parts.append(
        g.node("GeometryNodeSwitch", {0: valid, 2: view}, input_type="GEOMETRY").outputs[0]
    )
    shape = g.read(parsed, "bc_shape", 0)
    action = g.read(parsed, "bc_action", 0)
    name = pick(
        g,
        g.add(g.mul(shape, 10), action),
        {24: "Cube / Grow", 25: "Cube / Subdivide", 34: "Sphere / Grow", 35: "Sphere / Subdivide"},
    )
    string(g.switch("STRING", valid, "-", name), 7.31, 1.12, 0.34, ORANGE, "RIGHT")
    desc = g.switch(
        "STRING",
        g.eq(program, 0),
        "Inspect the output bytes above",
        "Waiting for a complete program",
    )
    string(g.switch("STRING", valid, desc, ""), 3.64, -1.17, 0.349, MUTED, "CENTER")
    geo = g.join(*parts)
    for k, v in {
        "pc": get("pc"),
        "op": get("op"),
        "score": get("R9"),
        "count": o["Count"],
        "steps": o["Steps"],
        "status": o["Status"],
        "shape": shape,
        "action": action,
        **{"t" + str(i): fields["T" + str(i)] for i in range(4)},
    }.items():
        geo = g.store(geo, "inspect_" + k, v)
    tree = g.finish(dict(Geometry=geo))
    tree.is_modifier = True
    for item in tree.interface.items_tree:
        if item.in_out == "INPUT" and item.name != "Geometry":
            item.force_non_field = True
            if item.name in ("Gas", "Program"):
                item.min_value, item.max_value, item.default_value = (
                    (1, GAS, 341) if item.name == "Gas" else (0, 2, 0)
                )
                item.description = (
                    "Execute this many instructions from reset"
                    if item.name == "Gas"
                    else "0 firmware, 1 memory loop, 2 print squares"
                )
    obj = bpy.data.objects.new("Step CPU", bpy.data.meshes.new("Inspector • empty carrier"))
    collection.objects.link(obj)
    obj.modifiers.new("Execute to step", "NODES").node_group = tree
    layer = lab.view_layers[0]
    layer.update()
    layer.objects.active = obj
    obj.select_set(True, view_layer=layer)
