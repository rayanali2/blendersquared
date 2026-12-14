"""Fresh-process probe of native.py's optional output. No compiler imports."""

import bpy

assert (
    not bpy.app.online_access
    and not bpy.context.preferences.filepaths.use_scripts_auto_execute
)


def status(name):
    obj = bpy.data.objects[name]
    data = obj.evaluated_get(bpy.context.evaluated_depsgraph_get()).data
    return data.attributes["tm_status"].data[0].value


assert status("Clearance") == 1 and status("Coverage") == 0
bpy.data.objects["Obstacle"].location.x = 3
bpy.data.objects["rail"].location.y = 2
assert status("Clearance") == 0 and status("Coverage") == 1
print("Fresh-process movement PASS")
