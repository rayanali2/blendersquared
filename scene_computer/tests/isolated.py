"""Cross-object slot isolation, reference veto and automatic material checks."""

from pathlib import Path
import bpy, sys

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
from extension.bridge import Session
from extension.contract import call
import studio

bpy.ops.wm.read_factory_settings(use_empty=True)
C = bpy.context
for i, n in enumerate(("Master", "Fault")):
    o = studio.example(C.scene.collection, n, (3 * i, 0, 1), (1, 1, 1), loose=i == 1)
    o.hide_set(False)
    o.select_set(True)
    o.data.materials.append(bpy.data.materials.new(n))
    o.data.uv_layers.new(name=n)
C.view_layer.objects.active = o
C.view_layer.update()
s = Session(C)
s.request = "Fix Fault using Master as a reference"
try:
    s.bind(
        dict(steps=[dict(op="align", target="Fault", reference="Master", direction="+Z", gap=0)])
    )
except ValueError:
    pass
else:
    raise AssertionError("Unrequested translation")
s.discard()
s = Session(C)
s.request = "Clean up loose points across all selected meshes"
s.bind(dict(steps=[dict(op="prune", target="each")]))
for c in [call("prune", 1), call("accept")]:
    r = s.execute(c)
    assert r["code"] == "OK", r
r = s.apply()
assert r["code"] == "OK", r
s.discard()
for o in C.scene.objects:
    assert list(o.data.uv_layers.keys()) == [o.name]
    assert [m.name for m in o.data.materials] == [o.name]
    assert len(o.data.vertices) == 8
print("PASS reference veto, separate material slots and UV layer names")
