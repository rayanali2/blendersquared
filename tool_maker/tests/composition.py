"""Frozen independent vertex oracle, run with Blender."""

import itertools
import json
import sys
from pathlib import Path
import bpy

folder = Path(__file__).resolve().parent
sys.path.insert(0, str(folder.parents[1]))
from tool_maker.runtime import compile_tool
from tool_maker.contract import validate

suite = json.loads((folder / "frozen.json").read_text())
tetra = [(0, 0, 0), (2, 0, 0), (0, 2, 0), (0, 0, 2)]
faces = [(0, 2, 1), (0, 1, 3), (1, 2, 3), (2, 0, 3)]
corners = list(itertools.product((0, 2), repeat=3))


def scene(layout):
    bpy.ops.wm.read_factory_settings(use_empty=True)
    slots = []
    for name in ("a", "b"):
        slot = bpy.data.collections.new(name)
        bpy.context.scene.collection.children.link(slot)
        if name == "a":
            data = bpy.data.meshes.new(name)
            data.from_pydata(tetra, [], faces)
            ob = bpy.data.objects.new(name, data)
        else:
            bpy.ops.mesh.primitive_cube_add(size=1)
            ob = bpy.context.object
            bpy.context.scene.collection.objects.unlink(ob)
        slot.objects.link(ob)
        ob.location = layout[name]
        slots.append(slot)
    bpy.context.view_layer.update()
    return slots


def positions(origin, points, delta):
    return [
        tuple(round(a + b + c, 4) for a, b, c in zip(origin, p, delta)) for p in points
    ]


def verify(ob, layout, kind):
    mesh = ob.evaluated_get(bpy.context.evaluated_depsgraph_get()).data
    if kind == "check":
        assert mesh.attributes["tm_status"].data[0].value == int(layout["a"][0] == 0)
        assert bool(mesh.polygons) == (layout["a"][0] == 0)
        return
    expected = positions(layout["a"], corners, (0, 0, 0.25))
    if kind == "revise":
        expected += positions(layout["a"], corners, (-3, 0, 0.25))
    if kind == "transform":
        expected = positions(layout["a"], tetra, (0, -0.4, 0))
    actual = [tuple(round(x, 4) for x in v.co) for v in mesh.vertices]
    assert sorted(actual) == sorted(expected), actual
    assert len(mesh.polygons) == {"generate": 6, "revise": 12, "transform": 4}[kind]
    tokens = [
        mesh.attributes[k].data[0].value
        for k in sorted(mesh.attributes.keys())
        if k.startswith("tm_token_")
    ]
    print("TRACE", kind, tokens, flush=True)
    assert (
        tokens == {"generate": [9, 10], "revise": [9, 10, 11], "transform": [10]}[kind]
    )


def smoke():
    for bad in [[], [{"op": "bevel"}], [{"op": "translate", "offset_m": [True, 0, 0]}]]:
        try:
            validate(dict(version=2, input="A", steps=bad))
        except ValueError:
            continue
        raise AssertionError(bad)
    for layout in suite["layouts"]:
        a, b = scene(layout)
        steps = [dict(op="envelope"), dict(op="translate", offset_m=[0, 0, 0.25])]
        for kind in ["generate", "revise"]:
            verify(
                compile_tool(dict(version=2, input="A", steps=steps), a), layout, kind
            )
            steps.append(dict(op="duplicate", offset_m=[-3, 0, 0]))
    print("MESH PASS")


if __name__ == "__main__":
    smoke()
