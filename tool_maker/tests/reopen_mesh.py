"""Reopen the saved author scene offline, then move the live source."""

import bpy
import itertools

assert (
    not bpy.app.online_access
    and not bpy.context.preferences.filepaths.use_scripts_auto_execute
)
obj = bpy.context.object
assert obj["tm_program"]


def verify(offset):
    mesh = obj.evaluated_get(bpy.context.evaluated_depsgraph_get()).data
    xs = [offset + x for x in (-3, -1, 0, 2)]
    assert sorted(tuple(v.co) for v in mesh.vertices) == sorted(
        itertools.product(xs, [0, 2], [1.25, 3.25])
    )
    assert len(mesh.polygons) == 12


verify(0)
bpy.context.scene.objects["a"].location.x += 4
verify(4)
print("REOPEN AND MOVE PASS")
