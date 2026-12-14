"""Fresh offline recipient. Only Blender and the exported tool are needed."""

import bpy
import itertools
import sys

assert (
    not bpy.app.online_access
    and not bpy.context.preferences.filepaths.use_scripts_auto_execute
)
assert not any("tool_maker" in key for key in bpy.context.preferences.addons.keys())
path = sys.argv[-1]
with bpy.data.libraries.load(path, link=False) as (source, dest):
    dest.objects = ["Blender² • Check"]
ob = dest.objects[0]
scene = bpy.context.scene
scene.collection.objects.link(ob)
mod = ob.modifiers[0]
ports = mod.node_group.interface.items_tree
assert mod[ports["A"].identifier] is None
cube = bpy.data.objects["Cube"]
cube.location = (6, 2, 1)
mod[ports["A"].identifier] = cube.users_collection[0]
ob.update_tag()


def verify(height):
    mesh = ob.evaluated_get(bpy.context.evaluated_depsgraph_get()).data
    actual = sorted(tuple(v.co) for v in mesh.vertices)
    expected = sorted(itertools.product([2, 4, 5, 7], [1, 3], [height, height + 2]))
    assert actual == expected, actual
    assert len(mesh.polygons) == 12


verify(0.25)
mod[ports["2 translate m"].identifier][:] = [0.0, 0.0, 0.5]
ob.update_tag()
verify(0.5)
print("OFFLINE REBIND AND EDIT PASS")
