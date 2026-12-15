"""A modifier that failed to run cannot be evidence for an empty-output assertion."""

import bpy, sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
from engineering.replay import replay
from engineering.rules import save_rule
from engineering.repair import inspect_candidate

bpy.ops.wm.read_factory_settings(use_empty=True)
bpy.ops.mesh.primitive_cube_add()
ob = bpy.context.object
mod = ob.modifiers.new("Candidate", "NODES")
tree = bpy.data.node_groups.new("Echo", "GeometryNodeTree")
mod.node_group = tree
for side in ("INPUT", "OUTPUT"):
    tree.interface.new_socket(
        name="Geometry", in_out=side, socket_type="NodeSocketGeometry"
    )
src = tree.nodes.new("NodeGroupInput")
sink = tree.nodes.new("NodeGroupOutput")
tree.links.new(src.outputs[0], sink.inputs[0])


def check(frame, value):
    return save_rule(
        "Vertex check",
        dict(object=ob.name, modifier=mod.name),
        dict(metric="vertices", comparison="==", value=value, tolerance=0),
        frame,
    )


for frame, on in [(1, True), (2, False)]:
    mod.show_viewport = on
    mod.keyframe_insert(data_path="show_viewport", frame=frame)
bpy.context.scene.frame_set(1)
assert replay(check(1, 8), "live")["status"] == "pass"
for _ in range(2):
    result = replay(check(2, 8), "live")
    print("disabled", result["status"], flush=True)
    assert result["status"] == "inconclusive"
bpy.context.scene.frame_set(1)
tree.nodes.remove(sink)
rule = check(1, 0)
assert replay(rule, "live")["status"] == "inconclusive"
try:
    inspect_candidate(ob, [rule["assertion"]])
except ValueError:
    pass
else:
    raise AssertionError("No Group Output passed")
print("EVALUATION GUARDS PASS")
sink = tree.nodes.new("NodeGroupOutput")
slot = tree.interface.new_socket(
    name="Source", in_out="INPUT", socket_type="NodeSocketObject"
)
info = tree.nodes.new("GeometryNodeObjectInfo")
tree.links.new(src.outputs["Source"], info.inputs["Object"])
tree.links.new(info.outputs["Geometry"], sink.inputs["Geometry"])
required = check(1, 0)
required["assertion"]["metric"] = "missing_dependencies"
result = replay(required, "live")
print("missing socket", result["status"], result.get("observed"))
assert result["status"] == "fail"
tree.links.new(src.outputs[0], sink.inputs[0])
from engineering.measurements import measure

ref = measure(ob)["geometry_hash"]
changed = dict(metric="changed", comparison="==", value=0, tolerance=0, reference=ref)
for x, status in [(0, "pass"), (1, "fail")]:
    ob.location.x = x
    assert inspect_candidate(ob, [changed])["checks"][0]["status"] == status
print("REFERENCE PASS")
