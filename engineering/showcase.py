"""Build the live two-pass height investigation inside an isolated fixture."""

import bpy, sys, json, math
from pathlib import Path
from mathutils import Euler

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
from tool_maker.runtime import Kernel, cpu, machine
from engineering.repair import propose_repair, apply_verified

C = bpy.context
dest = Path(sys.argv[-1])
source = C.scene.objects["HeightFault"]
test = json.loads(
    Path(__file__).with_name("fixtures").joinpath("repairs/checks.json").read_text()
)[0]["assertion"]
trial = propose_repair(source, [test])[-1]
assert trial["verified"]
candidate = source.copy()
candidate.name = "Proposed repair"
C.scene.collection.objects.link(candidate)
apply_verified(candidate, propose_repair(candidate, [test])[-1])
for ob in C.scene.objects:
    ob.hide_set(True)
    ob.select_set(False)
cpu.gates()
unit = cpu.machine()
rom = cpu.rom("ROM • height equality", machine.assemble("EQ 0 14 15\nEMIT 0\nHALT"))
g = Kernel(
    "Inspection • live height",
    dict(
        Geometry="GEOMETRY",
        Original="OBJECT",
        Preview="OBJECT",
        Target="INT",
        Step="INT",
    ),
    dict(Geometry="GEOMETRY"),
)
parts = []


def ink(name, rgb):
    mat = bpy.data.materials.new(name)
    mat.diffuse_color = (*rgb, 1)
    return mat


night = ink("Ink", (0.008, 0.016, 0.032))
panel = ink("Panel", (0.022, 0.044, 0.077))
white = ink("Paper", (0.91, 0.95, 1))
blue = ink("Steel", (0.36, 0.64, 0.97))
mint = ink("Verified", (0.08, 0.88, 0.52))
red = ink("Violation", (1, 0.215, 0.08))


def draw(geo, pos, mat, show=None):
    item = g.geo("SetPosition", {0: geo, "Offset": pos})
    item = g.geo("SetMaterial", {0: item, "Material": mat})
    parts.append(item if show is None else g.switch("GEOMETRY", show, g.empty(), item))


def text(msg, x, y, size, mat=white, show=None):
    curves = g.geo("StringToCurves", {"String": msg, "Size": size})
    draw(
        g.geo("FillCurve", {0: g.geo("RealizeInstances", {0: curves})}),
        (x, y, 0.12),
        mat,
        show,
    )


def number(value):
    return g.node("FunctionNodeValueToString", {"Value": value, "Decimals": 0}).outputs[
        0
    ]


def plate(x, y, w, h, mat, z=0):
    draw(g.geo("MeshCube", {"Size": (w, h, 0.02)}), (x, y, z), mat)


plate(0, 0, 13, 7, night, -0.08)
text("BLENDER  /  GEOMETRY LAB", -5.95, 2.85, 0.32, blue)
text("Height check", -5.95, 2.08, 0.72)
text("TARGET    /    mm", 2.65, 2.86, 0.27, blue)
text(number(g.i["Target"]), 2.65, 2.08, 0.68)
step = g.int("MAXIMUM", 1, g.int("MINIMUM", 6, g.i["Step"]))
fields = {}
for i, slot in enumerate(["Original", "Preview"]):
    left = -5.95 + i * 6.15
    plate(left + 2.82, -0.1, 5.74, 3.58, panel)
    geo = g.node(
        "GeometryNodeObjectInfo", {"Object": g.i[slot]}, transform_space="RELATIVE"
    ).outputs["Geometry"]
    box = g.node("GeometryNodeBoundBox", {0: geo})
    size = g.vec("SUBTRACT", box.outputs["Max"], box.outputs["Min"])
    z = g.node("ShaderNodeSeparateXYZ", {0: size}).outputs["Z"]
    mm = g.math("ROUND", g.math("MULTIPLY", z, 1000))
    gas = g.int("MINIMUM", 3, g.int("MAXIMUM", 1, g.int("SUBTRACT", step, i * 3)))
    state = g.call(
        unit,
        dict(ROM=g.call(rom).outputs[0], Gas=gas, P=mm, A=g.i["Target"], Debug=True),
    ).outputs
    token = g.read(state["Output"], "token", 0)
    valid = g.both(g.eq(token, 1), g.cmp("GREATER_THAN", g.count(geo), 0))
    ready = g.both(g.eq(state["Count"], 1), g.cmp("GREATER_THAN", step, i * 3))
    trace = g.read(state["Trace"], "op", g.add(gas, -1))
    fields[slot + "_mm"] = mm
    fields[slot + "_op"] = trace
    fields[slot + "_status"] = g.sel(ready, g.sel(valid, 1), -1)
    text(["01   /   SOURCE", "02   /   PREVIEW"][i], left + 0.25, 1.16, 0.30, blue)
    text(number(mm), left + 0.25, 0.25, 0.78)
    text("mm", left + 0.27, -0.14, 0.30, blue)
    text("PASS", left + 0.25, -1.34, 0.50, mint, g.both(ready, valid))
    text("FAIL", left + 0.25, -1.34, 0.50, red, g.both(ready, g.bool("NOT", valid)))
    text("WAIT", left + 0.25, -1.34, 0.50, blue, g.bool("NOT", ready))
    rotated = g.geo(
        "Transform",
        {0: geo, "Rotation": Euler((1.22, 0, 0.47)), "Scale": (0.95, 0.95, 0.95)},
    )
    draw(
        rotated,
        (left + 4.15, -0.19, 1.6),
        g.switch("MATERIAL", ready, blue, g.switch("MATERIAL", valid, red, mint)),
    )
    if i == 0:
        instruction = trace
    else:
        instruction = g.sel(g.cmp("GREATER_THAN", step, 3), trace, instruction)
fields["Instruction"] = instruction
text("CPU   /   STEP", -5.94, -2.55, 0.31, blue)
text(number(step), -3.86, -2.55, 0.35)
text("/  6", -3.52, -2.55, 0.32, blue)
text(
    g.switch(
        "STRING",
        g.eq(instruction, 13),
        g.switch("STRING", g.eq(instruction, 11), "HALT", "EMIT"),
        "EQ",
    ),
    -2.46,
    -2.55,
    0.36,
)
text(
    "Try Target = 500 in Modifiers. Watch the two results switch.",
    -5.94,
    -3.05,
    0.24,
    blue,
)
text("Proposed change   /   Height", 0.24, -2.56, 0.31, blue)
text(number(fields["Preview_mm"]), 4.4, -2.56, 0.34)
board = g.join(*parts)
for key, val in fields.items():
    board = g.store(board, key, val)
obj = bpy.data.objects.new("Height investigation", bpy.data.meshes.new("Display"))
C.scene.collection.objects.link(obj)
m = obj.modifiers.new("Computer • target in millimetres", "NODES")
m.node_group = g.finish(dict(Geometry=board))
for key, value in dict(
    Original=source, Preview=candidate, Step=6, Target=int(test["value"] * 1000)
).items():
    port = m.node_group.interface.items_tree[key]
    if key == "Step":
        port.min_value, port.max_value = 1, 6
    if key == "Target":
        port.min_value, port.max_value = 1, 30000
    m[port.identifier] = value
obj.select_set(True)
C.view_layer.objects.active = obj
obj.update_tag()
for area in C.screen.areas:
    if area.type == "VIEW_3D":
        v = area.spaces.active
        v.overlay.show_overlays = False
        v.shading.type = "SOLID"
        v.shading.light = "STUDIO"
        v.show_region_toolbar = False
        v.show_gizmo = False
        v.shading.color_type = "MATERIAL"
        v.region_3d.view_perspective = "ORTHO"
        v.region_3d.view_rotation = (1, 0, 0, 0)
        v.region_3d.view_location = (0, 0, 0)
        v.region_3d.view_distance = 10.6
    if area.type == "PROPERTIES":
        area.spaces.active.context = "MODIFIER"
bpy.ops.wm.save_as_mainfile(filepath=str(dest), compress=True)
