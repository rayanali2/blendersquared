"""Stock Blender --python tool_maker/tests/author_share.py -- /new/temp/dir"""
from pathlib import Path
import sys
import bpy

root = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(root))
from tool_maker.author import check_inputs, share
from tool_maker.contract import EXAMPLES
from tool_maker.runtime import compile_tool

folder = Path(sys.argv[-1])
a, b = [bpy.data.collections.new(k) for k in ("Reserved", "Intruders")]
for slot in (a, b):
    bpy.context.scene.collection.children.link(slot)
    cube = bpy.data.objects["Cube"].copy()
    slot.objects.link(cube)
    cube.location.x = 0.5 if slot == b else 0.0
bpy.data.texts.new("Private notes")
p = EXAMPLES[0]
try:
    check_inputs(p, a, a)
except ValueError:
    pass
else:
    raise AssertionError("Overlapping inputs accepted")
obj = compile_tool(p, a, b)
bpy.context.scene.unit_settings.scale_length = 0.01
try:
    share(obj, folder / "wrong.blend")
except ValueError:
    assert not (folder / "wrong.blend").exists()
else:
    raise AssertionError("stale units exported")
bpy.context.scene.unit_settings.scale_length = 1.
for bound in (False, True):
    share(obj, folder / f"{bound}.blend", include_inputs=bound)
assert obj.modifiers[0].node_group and len(bpy.data.scenes) == 1

for bound in (False, True):
    bpy.ops.wm.open_mainfile(filepath=str(folder / f"{bound}.blend"))
    print("Objects", list(bpy.data.objects), "active", bpy.context.object)
    assert len(bpy.data.objects) == (3 if bound else 1)
    assert not bpy.data.texts and not bpy.data.libraries
    tool = bpy.context.object
    assert tool["tm_program"]
    mesh = tool.evaluated_get(bpy.context.evaluated_depsgraph_get()).data
    print("ATTR", {k: [x.value for x in mesh.attributes[k].data[:4]] for k in ("tm_status", "tm_steps", "tm_mask")},len(mesh.vertices))
    assert mesh.attributes["tm_status"].data[0].value == (1 if bound else 2)
print("Share checks passed")

# Append just the tool into a fresh working scene without the authoring UI.
bpy.ops.wm.read_factory_settings(use_empty=True)
with bpy.data.libraries.load(str(folder / "False.blend"), link=False) as (src, dst):
    dst.objects = ["Blender² • Check"]
tool = dst.objects[0]
bpy.context.scene.collection.objects.link(tool)
mod = tool.modifiers[0]
for index, slot in enumerate(("A", "B")):
    col = bpy.data.collections.new(slot)
    bpy.context.scene.collection.children.link(col)
    bpy.ops.mesh.primitive_cube_add(location=(index, 0, 0))
    cube = bpy.context.object
    col.objects.link(cube)
    mod[mod.node_group.interface.items_tree[slot].identifier] = col
tool.update_tag()
for x, expected in ((1, 1), (4, 0)):
    cube.location.x = x
    mesh = tool.evaluated_get(bpy.context.evaluated_depsgraph_get()).data
    assert mesh.attributes["tm_status"].data[0].value == expected
print("Append and rebind passed")
