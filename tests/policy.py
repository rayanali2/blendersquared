"""Match six-token agent state encodings against the scalar and native decoders."""

from pathlib import Path
import bpy, sys, json

root = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(root))
import abi, cpu, eyes, sensor, reference
from cpu import G

if "AG Policy" not in bpy.data.node_groups:
    bpy.ops.wm.read_factory_settings(use_empty=True)
    eyes.build()
    sensor.build()
assert not bpy.app.online_access and not bpy.context.preferences.filepaths.use_scripts_auto_execute
samples = json.loads((root / "reports/training.json").read_text())["corpus"]
samples.append([[1, 6, 7, 10, 12, 17], 10])  # held-out mixed cleanup
# Reuse one wrapper so the dependency graph is compiled only once.
g = G("Policy parity", dict(Geometry="GEOMETRY"), dict(Geometry="GEOMETRY"))
o = g.call("AG Policy", dict(Memory=g.i[0])).outputs
geo = g.store(o["Tape"], "act", o["Action"])
geo = g.store(geo, "steps", o["Steps"])
tree = g.finish(dict(Geometry=geo))
mesh = bpy.data.meshes.new("16 words")
mesh.from_pydata([(0, 0, 0)] * 16, [], [])
words = mesh.attributes.new("word", "INT", "POINT")
ob = bpy.data.objects.new("Policy measurement", mesh)
bpy.context.scene.collection.objects.link(ob)
ob.modifiers.new("Observed RAM", "NODES").node_group = tree
worst = 0
for ids, label in samples:
    phase, valid, branch, d, u, intent = ids
    raw = [valid - 5, branch - 7, [0, 120, 400][d - 9], u - 12] + [0] * 10 + [phase, intent - 13]
    assert abi.encode(raw) == ids
    words.data.foreach_set("value", raw)
    mesh.update()
    ob.update_tag()
    evaluated = ob.evaluated_get(bpy.context.evaluated_depsgraph_get()).data
    attrs = evaluated.attributes
    assert [a.value for a in attrs["id"].data][:6] == ids
    assert attrs["steps"].data[0].value == 48
    ref = reference.step(ids)["logit"]
    pred = attrs["act"].data[0].value
    assert pred == label == ref.index(max(ref)), (ids, pred, label)
    for i, v in enumerate(ref):
        diff = abs(v - attrs["logit" + str(i)].data[5].value)
        assert diff < 0.0001, (ids, i, diff)
        worst = max(worst, diff)
print(
    "PASS native vs scalar", len(samples), "decisions", len(samples) * 11, "logits, max abs", worst
)
print("PASS held mixed cleanup observation selected Prune")
