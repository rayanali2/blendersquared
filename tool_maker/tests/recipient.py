"""Inspect a handoff library or a saved rebound scene in a new process."""

import bpy, sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).parent))
from scene import *

mode, kind = sys.argv[-2:]
assert not bpy.app.online_access and not C.preferences.filepaths.use_scripts_auto_execute
assert not bpy.data.texts and not bpy.data.libraries
assert not any("tool_maker" in s for s in C.preferences.addons.keys())
obj = carrier()
if mode == "empty":
    assert len(C.scene.objects) == 1 and read(obj)["status"] == 2
    a, b = inputs(kind)
    bind(obj, a, b)
    assert read(obj)["status"] == 1
    if kind == "rail":
        b.objects[0].data.splines[0].points[-1].co.x = 3
    else:
        b.objects[0].location.x = 5
    assert read(obj)["status"] == 0
else:
    assert mode == "rebound"
    assert read(obj)["status"] == 0 and not read(obj)["faces"]
    setport(obj, "Monitor", True)
    assert read(obj)["faces"] > 0
print("RECIPIENT PASS", mode, kind)
