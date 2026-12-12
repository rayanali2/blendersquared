"""The VM builds a separate mesh. Inspect its real vertices, faces and data layers."""

import sys, bpy
from pathlib import Path

sys.path[:0] = [str(Path(__file__).resolve().parents[1]), str(Path(__file__).resolve().parent)]
from extension.bridge import Session
from extension.contract import call
from full_cases import snapshot, faces
import studio

bpy.ops.wm.read_factory_settings(use_empty=True)
c = bpy.context
parts = []
for k, x in enumerate([-2, 3]):
    o = studio.example(c.scene.collection, ["Cold", "Warm"][k], (x, 0, 1), (1, 2, k + 1))
    o.hide_set(False)
    o.select_set(True)
    o.data.materials.append(bpy.data.materials.new(o.name))
    uv = o.data.uv_layers.new(name="Atlas")
    for j, loop in enumerate(uv.data):
        loop.uv = (j / 32, k)
    parts.append(o)
c.view_layer.objects.active = parts[0]
c.view_layer.update()


def corners(o):
    m = o.data
    return sorted(
        (m.materials[f.material_index].name, tuple(m.uv_layers["Atlas"].data[i].uv))
        for f in m.polygons
        for i in f.loop_indices
    )


before = [(snapshot(o), corners(o)) for o in parts]
s = Session(c)
s.request = "Join Cold and Warm into a new mesh and keep both originals."
s.bind(dict(steps=[dict(op="join", target="Cold", reference="Warm")]))
for cmd in (call("join", 1, 2), call("accept")):
    r = s.execute(cmd)
    print(r)
    assert r["code"] == "OK"
assert s.rows[0]["executed"] == 18 and s.rows[0]["output"] == 3
r = s.apply()
assert r["code"] == "OK", r
s.discard()
out = c.scene.objects["Joined"]
assert faces(out) == sorted(faces(parts[0]) + faces(parts[1]))
assert corners(out) == sorted(corners(parts[0]) + corners(parts[1]))
assert before == [(snapshot(o), corners(o)) for o in parts]
print("PASS Join 18 · 16 vertices, 12 faces, materials, UV corners and two preserved sources")
