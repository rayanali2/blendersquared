"""Check instrumented display glyphs on the saved, live two-object application.

Run via bash run.sh tests/readouts.py. All edits happen on an unsaved copy.
The renderer exposes metric IDs 1–5 for A, 7–11 for B, 15–17 for firmware
and 20–33 for the byte stream. X widths are in thousandths of a model unit.
"""

from pathlib import Path
import bpy

ROOT = Path(__file__).resolve().parents[1]
FILE = ROOT / "dist" / "BlenderComputer-Slice2.blend"


def command(obj, code):
    mod = obj.modifiers.new("Test command", "NODES")
    mod.node_group = bpy.data.node_groups["BC Command"]
    mod[mod.node_group.interface.items_tree["Command"].identifier] = code
    obj.update_tag()
    bpy.ops.object.modifier_move_to_index(modifier=mod.name, index=0)
    bpy.ops.object.modifier_apply(modifier=mod.name)


def check(obj, code):
    display = obj.evaluated_get(bpy.context.evaluated_depsgraph_get()).data
    attrs = display.attributes
    measured = {
        (k.value, v.value)
        for k, v in zip(attrs["bc_metric"].data, attrs["bc_readout"].data)
        if k.value
    }
    read = dict(measured)
    assert len(read) == len(measured) == 27, measured
    src = obj.data

    def word(name):
        return src.attributes["bc_" + name].data[0].value

    assert (read[15], read[16], read[17]) == (word("steps"), word("error"), word("count"))
    assert all(read[20 + i] == word(f"t{i}") for i in range(14))
    ids = [k.value for k in src.attributes["b2_object"].data]
    for j in (0, 1):
        owner = j + 3
        start = 1 + j * 6
        points = [p.co for p in src.vertices if ids[p.index] == owner]
        faces = [f for f in src.polygons if ids[f.vertices[0]] == owner]
        width = max(p.x for p in points) - min(p.x for p in points)
        assert read[start] == word(f"shape{j}") and read[start + 1] == word(f"action{j}")
        assert read[start + 2] == len(points) and read[start + 3] == len(faces)
        assert abs(read[start + 4] - width * 1000) < 0.51

    # The perspective surface of each object must fit inside the model view.
    visible = set()
    for poly in display.polygons:
        # Only B2_Fill triangles have owners. The grid and glyphs do not.
        if len(poly.vertices) != 3:
            continue
        owner = attrs["b2_object"].data[poly.vertices[0]].value
        if owner not in (3, 4):
            continue
        visible.add(owner)
        for i in poly.vertices:
            x, y, z = display.vertices[i].co
            assert -3.60 <= x <= 8.0 and -2.15 <= y <= 2.778 and 0.01 <= z <= 0.12, (x, y, z)
    assert visible == {3, 4}, visible
    print("PASS command", code, "screen", dict(sorted(read.items())), flush=True)


if __name__ == "__main__":
    bpy.ops.wm.open_mainfile(filepath=str(FILE), use_scripts=False)
    obj = bpy.data.objects["B2_State"]
    check(obj, "initial")
    for preset in (1, 2, 3, 4):
        for step in (preset, 5, 6, 7, 6, 7):
            command(obj, step)
            check(obj, step)
    print("PASS 27 metrics and projection on 25 states")
