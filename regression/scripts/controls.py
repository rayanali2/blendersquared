# SPDX-License-Identifier: GPL-3.0-or-later
"""Build comparison and error controls, then verify the saved modifier stack.

Run with blender -b --factory-startup -Y --python-exit-code 1 --python scripts/controls.py
"""
import json
from pathlib import Path

import bpy

ROOT = Path(__file__).resolve().parents[1]
OUT = ROOT / "fixtures" / "controls.blend"
VALUES = {"Shift X": 1.25, "Shift Y": -0.5}


def make_group(name):
    tree = bpy.data.node_groups.new(name, "GeometryNodeTree")
    tree.use_fake_user = tree.is_modifier = True
    interface = tree.interface
    interface.new_socket(name="Geometry", in_out="INPUT", socket_type="NodeSocketGeometry")
    for axis in VALUES:
        kind = "NodeSocketInt" if name == "Incompatible" and axis == "Shift X" else "NodeSocketFloat"
        interface.new_socket(name=axis, in_out="INPUT", socket_type=kind)
    interface.new_socket(name="Geometry", in_out="OUTPUT", socket_type="NodeSocketGeometry")

    def node(kind, x, y=0):
        n = tree.nodes.new(kind)
        n.location = (x,y)
        n.select = False
        return n

    link = tree.links.new
    inp = node("NodeGroupInput", -700)
    xyz = node("ShaderNodeCombineXYZ", -470, -130)
    shift = node("GeometryNodeSetPosition", -230)
    link(inp.outputs["Geometry"], shift.inputs["Geometry"])
    for axis in ("X","Y"):
        link(inp.outputs["Shift "+axis], xyz.inputs[axis])
    link(xyz.outputs[0], shift.inputs["Offset"])
    geo = shift.outputs["Geometry"]

    if name == "Reordered":
        index = node("GeometryNodeInputIndex", -450, -450)
        reverse = node("ShaderNodeMath", -220, -400)
        reverse.operation = "MULTIPLY"
        reverse.inputs[1].default_value = -1
        link(index.outputs[0], reverse.inputs[0])
        order = node("GeometryNodeSortElements", 0)
        order.domain = "POINT"
        link(geo, order.inputs["Geometry"])
        link(reverse.outputs[0], order.inputs["Sort Weight"])
        geo = order.outputs[0]
    elif name == "Retessellated":
        # Linear subdivision changes connectivity and element counts only.
        subdivide = node("GeometryNodeSubdivideMesh", 0)
        subdivide.inputs["Level"].default_value = 1
        link(geo, subdivide.inputs["Mesh"])
        geo = subdivide.outputs["Mesh"]
    elif name in ("Empty","Also Empty"):
        delete = node("GeometryNodeDeleteGeometry", 0)
        delete.domain = "POINT"
        delete.inputs["Selection"].default_value = True
        link(geo, delete.inputs["Geometry"])
        geo = delete.outputs["Geometry"]
    if name=="No Output":return tree
    link(geo, node("NodeGroupOutput", 240).inputs["Geometry"])
    assert all(item.is_valid for item in tree.links)
    return tree


def signature(group):
    return [(s.identifier, s.socket_type, s.name) for s in group.interface.items_tree
            if s.in_out == "INPUT"]


def add_control(label, old):
    bpy.ops.mesh.primitive_cube_add(size=2, location=(2, 3 if label=="Control" else -3, -1))
    obj = bpy.context.object
    obj.name = obj.data.name = label
    # Two non-touching cubes. The upstream modifier and saved translation
    # ensure evaluating an isolated node group produces the wrong envelope.
    array = obj.modifiers.new("Pair", "ARRAY")
    array.count = 2
    array.use_relative_offset = False
    array.use_constant_offset = True
    array.constant_offset_displace = (4,0,0)
    nodes = obj.modifiers.new("Nodes", "NODES")
    nodes.node_group = old
    for key, value in VALUES.items():
        nodes.properties.inputs[old.interface.items_tree[key].identifier]["value"] = value
    nodes.show_viewport = label != "Disabled"
    obj.update_tag()


def case(stem, new, status="pass", *, old="Base", obj="Control", error=False):
    directory = ROOT / ("tests/errors" if error else "cases")
    directory.mkdir(parents=True, exist_ok=True)
    case_data = {
        "fixture": ("../../" if error else "../")+"fixtures/controls.blend",
        "object":obj, "modifier":"Nodes", "old":old, "new":new, "frame":1,
        "tolerances":{"distance":1e-5,"bounds":1e-5}, "samples":2048,
        "expected":status,
    }
    (directory / (stem+".json")).write_text(json.dumps(case_data, indent=2)+"\n")


def verify():
    groups = bpy.data.node_groups
    assert "Unavailable" not in groups
    assert not bpy.data.objects["Disabled"].modifiers["Nodes"].show_viewport
    assert signature(groups["Base"]) != signature(groups["Incompatible"])
    obj = bpy.data.objects["Control"]
    assert [m.type for m in obj.modifiers] == ["ARRAY","NODES"]
    modifier = obj.modifiers["Nodes"]
    points = {}
    for name in ("Base", "Unchanged", "Retessellated", "Reordered", "Empty", "Also Empty"):
        tree = groups[name]
        assert signature(tree) == signature(groups["Base"])
        modifier.node_group = tree
        obj.update_tag()
        evaluated = obj.evaluated_get(bpy.context.evaluated_depsgraph_get())
        mesh = evaluated.data
        for key, value in VALUES.items():
            socket = tree.interface.items_tree[key]
            assert modifier.properties.inputs[socket.identifier]["value"] == value and value != socket.default_value
        points[name] = [tuple(evaluated.matrix_world @ v.co) for v in mesh.vertices]
        counts = (len(mesh.vertices), len(mesh.edges), len(mesh.polygons))
        print(name, counts)
        if "Empty" in name:
            assert counts == (0,0,0)
            continue
        assert counts == ((52,96,48) if name == "Retessellated" else (16,24,12))
        limits = [(min(axis),max(axis)) for axis in zip(*points[name])]
        assert limits == [(2.25,8.25),(1.5,3.5),(-2.0,0.0)], limits
        assert abs(sum(p.area for p in mesh.polygons)-48)<1e-5
    assert points["Unchanged"] == points["Base"]
    assert points["Reordered"] == points["Base"][::-1]
    assert set(points["Base"]) < set(points["Retessellated"])
    print("PASS saved stack, numeric inputs, world bounds, area, ordering, linear subdivision, empties")


def main():
    bpy.ops.wm.read_factory_settings(use_empty=True)
    bpy.context.preferences.filepaths.save_version = 0
    for name in ("Base","Unchanged","Reordered","Retessellated","Empty","Also Empty","Incompatible","No Output"):
        make_group(name)
    for label in ("Disabled","Control"):
        add_control(label, bpy.data.node_groups["Base"])
    OUT.parent.mkdir(parents=True, exist_ok=True)
    bpy.ops.wm.save_as_mainfile(filepath=str(OUT), compress=True)
    bpy.ops.wm.open_mainfile(filepath=str(OUT), use_scripts=False)
    verify()
    case("unchanged", "Unchanged")
    case("retessellation", "Retessellated")
    case("reorder", "Reordered")
    case("missing", "Unavailable", "missing_dependency", error=True)
    case("incompatible", "Incompatible", "incompatible_sockets", error=True)
    case("invalid-graph", "No Output", "evaluation_error", error=True)
    case("evaluation", "Unchanged", "evaluation_error", obj="Disabled", error=True)
    case("empty", "Empty", "different", error=True)
    case("empty-both", "Also Empty", old="Empty", error=True)


if __name__ == "__main__":
    main()
