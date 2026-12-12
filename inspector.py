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
    from app import PROMPTS
    from tensor import PINS, BUDGET, choose as tensor_choose
    from screen import TARGETS, material, badge

    m.rect(PANEL, 0.05, -4.66, -0.06, 6.20, 7.32, 0.13)
    m.rect(WELL, 0.05, 3.24, -0.06, 9.03, 7.32, 0.13)
    m.label("Tensor CPU", -7.68, 4.02, 0.47, TEXT)
    m.label("02    /    Inspection", -4.83, 4.02, 0.315, BLUE)
    m.label("Program", 0.30, 4.02, 0.3, MUTED)
    m.label("Step", -7.42, 3.13, 0.304, MUTED)
    m.label("PC", -5.78, 3.13, 0.304, MUTED)
    m.label("Instruction", -4.32, 3.13, 0.304, MUTED)
    m.label("Registers", -7.42, 1.97, 0.335, TEXT)
    for i, (n, l) in enumerate([("R0", "Winner"), ("R12", "Stride"), ("R13", "Remaining")]):
        x = -7.4 + i * 1.84
        m.rect(WELL, 0.08, x + 0.87, 1.20, 1.7, 0.84, 0.07)
        m.label(n, x + 0.135, 1.38, 0.22, BLUE)
        m.label(l, x + 0.135, 0.99, 0.229, MUTED)
    m.label("Attention by context position", -7.42, 0.27, 0.32, TEXT)
    m.label("Prompt", -7.42, -1.62, 0.244, ORANGE)
    m.label("Generated prefix", -5.8, -1.62, 0.244, BLUE)
    m.label("Last emission", -7.42, -2.22, 0.31, TEXT)
    m.label("Token", -7.42, -3.30, 0.25, MUTED)
    m.label("Logit", -4.24, -3.30, 0.25, MUTED)
    for y in (2.28, 0.59, -1.93):
        m.rect(RULE, 0.1, -4.65, y, 5.58, 0.013)
    m.label("Output RAM", -0.95, 3.13, 0.347, TEXT)
    m.label("Parsed app", -0.95, 1.43, 0.315, MUTED)
    for i in range(14):
        m.rect(PANEL, 0.09, -0.645 + i * 0.595, 2.28, 0.53, 0.695, 0.068)
    for i in range(2):
        badge(m, 1.29 + i * 3.19, 1.43, i)
    for i in range(18):
        x = -7.259 + i * 0.303
        m.rect(RULE, 0.09, x, -0.692, 0.221, 1.195, 0.04)
    m.label("Modifier   /   Change Gas to replay an instruction prefix", -7.68, -4.116, 0.27, MUTED)
    m.label("0   Transformer      1   RAM loop      2   Squares", 7.68, -4.116, 0.28, BLUE, "RIGHT")
    m.finish("Inspector • front panel", collection)
    demo.collection.children.unlink(collection)
    lab.collection.children.link(collection)
    g = G(
        "BC Step Inspector",
        dict(Geometry="GEOMETRY", Gas="INT", Prompt="INT", Program="INT"),
        dict(Geometry="GEOMETRY"),
    )
    gas, pr, prog = [g.i[k] for k in ("Gas", "Prompt", "Program")]
    factors = {key: g.choose(pr, list(vals), key) for key, vals in zip(PINS, zip(*PROMPTS))}
    rom = g.call("BC Program ROM").outputs[0]
    for k, name in enumerate(["BC Loop ROM", "BC Squares ROM"], 1):
        rom = g.switch("GEOMETRY", g.eq(prog, k), rom, g.call(name).outputs[0])
    o = g.call("BC Tensor CPU", dict(ROM=rom, Gas=gas, Debug=True, **factors)).outputs
    tr = o["Trace"]
    out = o["Output"]
    tape = o["Tape"]
    last = g.add(o["Steps"], -1)
    at = lambda k: g.read(tr, k, last)
    parts = []

    def string(v, x, y, n=0.36, col=TEXT, align="LEFT"):
        parts.append(text(g, v, x, y, n, col, align))

    def num(v, *args):
        string(number(g, v), *args)

    string(pick(g, prog, {0: "Transformer", 1: "RAM loop", 2: "Squares"}), 1.61, 4.02, 0.364, BLUE)
    string(
        pick(g, o["Status"], {8: "Paused", 1: "Halted"}, "Fault"), 7.59, 4.02, 0.36, MINT, "RIGHT"
    )
    num(o["Steps"], -7.42, 2.644, 0.45, ORANGE)
    num(at("pc"), -5.78, 2.644, 0.45)
    string(pick(g, at("op"), dict(enumerate(OPS))), -4.32, 2.644, 0.402, MINT)
    for j, n in enumerate([0, 12, 13]):
        num(at("R" + str(n)), -5.86 + j * 1.84, 1.36, 0.33, TEXT, "RIGHT")
    # Plot the latest materialized attention distribution. Every bar reads the live tape.
    for i in range(18):
        weight = g.sample(tape, g.attr("att", "FLOAT"), i, "FLOAT")
        height = g.math("MULTIPLY", weight, 1.19)
        y = g.math("ADD", -1.29, g.math("MULTIPLY", height, 0.5))
        q = g.node(
            "GeometryNodeMeshGrid",
            {"Size X": 0.22, "Size Y": height, "Vertices X": 2, "Vertices Y": 2},
        ).outputs[0]
        q = g.node(
            "GeometryNodeSetMaterial",
            {0: q, 2: material(ORANGE if i < 4 else MINT if i == 4 else BLUE)},
        ).outputs[0]
        parts.append(
            g.node(
                "GeometryNodeTransform", {0: q, "Translation": g.xyz(-7.259 + i * 0.303, y, 0.169)}
            ).outputs[0]
        )
    cnt = o["Count"]
    emitted = g.cmp("GREATER_THAN", cnt, 0)
    slot = g.int("MAXIMUM", 0, g.add(cnt, -1))
    token = g.read(out, "token", slot)
    score = tensor_choose(
        g,
        "FLOAT",
        token,
        [g.sample(out, g.attr("logit" + str(i), "FLOAT"), slot, "FLOAT") for i in range(11)],
        "Last chosen logit",
    )
    names = dict(
        enumerate(
            [
                "BOS",
                "BEGIN",
                "CREATE",
                "ID A",
                "ID B",
                "CUBE",
                "SPHERE",
                "BIND",
                "GROW",
                "SUBDIVIDE",
                "END",
            ]
        )
    )
    language = g.eq(prog, 0)
    string(
        g.switch(
            "STRING",
            emitted,
            "-",
            g.switch("STRING", language, number(g, token), pick(g, token, names)),
        ),
        -7.42,
        -2.817,
        0.42,
        MINT,
    )
    string(
        g.switch("STRING", g.both(emitted, language), "-", number(g, score, 3)), -4.24, -2.817, 0.41
    )
    num(cnt, 6.57, 3.13, 0.35, MINT, "RIGHT")
    string("/ 14", 6.74, 3.13, 0.309, MUTED)
    fields = {}
    for j in range(14):
        val = fields["T" + str(j)] = g.read(out, "token", j)
        col = TARGETS[0] if j in [2, 3, 8, 9] else TARGETS[1] if j in [5, 6, 11, 12] else TEXT
        string(
            g.switch("STRING", g.cmp("GREATER_THAN", cnt, j), "-", number(g, val)),
            -0.645 + j * 0.595,
            2.28,
            0.342,
            col,
            "CENTER",
        )
    parsed = g.call(
        "BC Parse and Install", dict(Status=o["Status"], Count=cnt, Steps=o["Steps"], **fields)
    ).outputs[0]
    s = g.call("B2_Command_Read", {"Geometry": parsed}).outputs
    valid = g.both(language, g.eq(o["Status"], 1), g.eq(g.read(parsed, "bc_count", 0), 14))
    view = g.call("B2_Render", {k: s[k] for k in SCENE}).outputs[0]
    view = g.node(
        "GeometryNodeTransform",
        {0: view, "Translation": (3.52, -1.275, 0.10), "Scale": (0.58, 0.58, 1)},
    ).outputs[0]
    parts.append(
        g.node("GeometryNodeSwitch", {0: valid, 2: view}, input_type="GEOMETRY").outputs[0]
    )
    for j in (0, 1):
        binding = g.read(parsed, "bc_action" + str(j), 0)
        string(
            g.switch("STRING", valid, "-", pick(g, binding, {8: "Grow", 9: "Subdivide"})),
            1.61 + j * 3.19,
            1.43,
            0.323,
            TARGETS[j],
        )
    message = g.switch("STRING", language, "Scalar program", "Waiting for HALT")
    string(g.switch("STRING", valid, message, ""), 3.24, -1.15, 0.388, MUTED, "CENTER")
    geo = g.join(*parts)
    for k, v in {
        "pc": at("pc"),
        "op": at("op"),
        "count": cnt,
        "steps": o["Steps"],
        "status": o["Status"],
        "winner": at("R0"),
        "remaining": at("R13"),
        **{"t" + str(i): fields["T" + str(i)] for i in range(14)},
        **{k: g.read(parsed, "bc_" + k, 0) for k in ["shape0", "shape1", "action0", "action1"]},
    }.items():
        geo = g.store(geo, "inspect_" + k, v)
    tree = g.finish(dict(Geometry=geo))
    tree.is_modifier = True
    for item in tree.interface.items_tree:
        if item.in_out == "INPUT" and item.name != "Geometry":
            item.force_non_field = True
            item.min_value, item.max_value, item.default_value, item.description = {
                "Gas": (1, GAS, BUDGET, "Instructions to run from reset"),
                "Prompt": (0, 3, 1, "Modeler presets in screen order, starting at zero"),
                "Program": (0, 2, 0, "0 transformer, 1 RAM loop, 2 squares"),
            }[item.name]
    obj = bpy.data.objects.new("Step CPU", bpy.data.meshes.new("Inspector • input carrier"))
    collection.objects.link(obj)
    obj.modifiers.new("Replay to instruction", "NODES").node_group = tree
    layer = lab.view_layers[0]
    layer.update()
    layer.objects.active = obj
    obj.select_set(True, view_layer=layer)
