"""Reusable camera and Geometry Nodes text and layout helpers."""

import bpy
from src.nodes import Graph
from src.shell import material

GEO = dict(Geometry="GEOMETRY")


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
