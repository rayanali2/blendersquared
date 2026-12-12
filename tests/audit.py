"""Reopen with -Y --offline-mode in a clean folder. No imports from this project."""

from pathlib import Path
import bpy

scene = bpy.context.scene
print("Runtime", bpy.app.version_string, bpy.app.build_hash)
print(
    "Auto-exec",
    bpy.context.preferences.filepaths.use_scripts_auto_execute,
    "Online access",
    bpy.app.online_access,
)
assert not bpy.app.online_access and not bpy.context.preferences.filepaths.use_scripts_auto_execute
assert not bpy.data.libraries
assert all(not t.use_module and not t.filepath for t in bpy.data.texts)
print("Embedded texts", list(bpy.data.texts.keys()))
for coll in (
    bpy.data.objects,
    bpy.data.meshes,
    bpy.data.materials,
    bpy.data.scenes,
    bpy.data.node_groups,
    bpy.data.worlds,
):
    for block in coll:
        if block.animation_data:
            assert not block.animation_data.drivers, block.name
assert not bpy.data.actions
assert all(i.type == "RENDER_RESULT" or not i.filepath for i in bpy.data.images)
assert all(l.is_valid for t in bpy.data.node_groups for l in t.links)
print("Scenes", list(bpy.data.scenes.keys()), "Collections", list(bpy.data.collections.keys()))
print("Node tools", [t.name for t in bpy.data.node_groups if t.is_tool])
obj = scene.objects["B2_State"]
assert obj == bpy.context.active_object
for command in [4, 5, 6, 3, 5, 6]:
    m = obj.modifiers.new("test", "NODES")
    m.node_group = bpy.data.node_groups["BC Command"]
    m[m.node_group.interface.items_tree["Command"].identifier] = command
    obj.update_tag()
    bpy.ops.object.modifier_move_to_index(modifier=m.name, index=0)
    bpy.ops.object.modifier_apply(modifier=m.name)
    val = lambda name: obj.data.attributes["bc_" + name].data[0].value
    print(
        "Command",
        command,
        "program",
        [val("t" + str(i)) for i in range(4)],
        "vertices",
        len(obj.data.vertices) - 1,
        "faces",
        len(obj.data.polygons),
    )
    assert val("error") == 0
    if command == 6:
        assert (len(obj.data.vertices) - 1, len(obj.data.polygons)) == (
            (242, 240) if val("action") == 5 else (42, 80)
        )
assert val("shape") == 3 and val("action") == 4
print("PASS isolated boot and edits")
