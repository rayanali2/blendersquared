"""Independent controls on the real Blender dependency graph."""

from pathlib import Path
import sys
import bpy

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
from engineering.measurements import measure
from engineering.replay import replay
from engineering.rules import save_rule, verdict

bpy.ops.wm.read_factory_settings(use_empty=True)
bpy.ops.mesh.primitive_cube_add()
a = bpy.context.object
binding = {"revision": "fixture", "object": a.name}
rule = save_rule(
    "No box penetration",
    binding,
    dict(metric="intersections", comparison="==", value=0, tolerance=0),
)
assert replay(rule, "other")["status"] == "inconclusive"
for corrupt in (
    dict(rule, binding=[]),
    dict(rule, schema=True),
    dict(rule, when={"frame": 1, "unhandled": True}),
    dict(rule, evidence=[]),
):
    assert replay(corrupt, "fixture")["status"] == "inconclusive"
assert replay({}, "fixture")["status"] == "inconclusive"
assert replay(dict(rule, assertion={}), "fixture")["status"] == "inconclusive"
bpy.ops.mesh.primitive_cube_add(location=(2, 0, 0))
b = bpy.context.object
a.select_set(True)
bpy.context.view_layer.objects.active = a
bpy.ops.object.join()
initial = measure(a)
assert (
    initial["components"] == 2 and initial["vertices"] == 16 and initial["faces"] == 12
)
assert initial["extent_x"] == 4 and initial["min_center_distance"] == 2
assert verdict(rule, initial)["status"] == "pass"
for displacement in (0.5, 1.5):
    for v in list(a.data.vertices)[8:]:
        v.co.x -= displacement
    a.data.update()
    readings = measure(a, initial["geometry_hash"])
    assert readings["changed"] == 1
    assert verdict(rule, readings)["status"] == "fail"
assert readings["duplicate_centers"] == 1
a.rotation_euler.z = 0.4
assert verdict(rule, measure(a))["status"] == "inconclusive"
a.data.clear_geometry()
assert measure(a)["empty"] == 1
print("GEOMETRY PASS")
