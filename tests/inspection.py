"""Check the same inspection controls accessible from the second scene."""

import bpy, sys
from pathlib import Path

root = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(root))
from app import PROMPTS
from reference import generate
import machine

assert not bpy.app.online_access and not bpy.context.preferences.filepaths.use_scripts_auto_execute
bpy.context.window.scene = scene = bpy.data.scenes["02   CPU inspection"]
obj = scene.objects["Step CPU"]
mod = obj.modifiers[0]
inputs = {s.name: s.identifier for s in mod.node_group.interface.items_tree if s.in_out == "INPUT"}
for prog, p, gas in (
    [(0, 1, i) for i in [1, 8, 16, 64, 112, 160, 208, 224, 227, 400]]
    + [(0, i, 227) for i in [0, 2, 3]]
    + [(1, 0, 400), (2, 0, 400)]
):
    for k, v in dict(Gas=gas, Program=prog, Prompt=p).items():
        mod[inputs[k]] = v
    obj.update_tag()
    mesh = obj.evaluated_get(bpy.context.evaluated_depsgraph_get()).data
    data = {a.name[8:]: a.data[0].value for a in mesh.attributes if a.name.startswith("inspect_")}
    if prog == 0:
        seq = generate(PROMPTS[p])[0]
        steps = min(gas, 227)
        out = seq[: steps // 16]
        pc = ([0, 1] + list(range(2, 18)) * 14 + [18])[steps - 1]
        assert data["pc"] == pc and data["op"] == machine.FIRMWARE[pc][0]
        assert data["status"] == (1 if gas >= 227 else 8)
        if gas >= 227:
            assert tuple(data[k] for k in ["shape0", "shape1", "action0", "action1"]) == PROMPTS[p]
        else:
            assert data["shape0"] == data["shape1"] == 0
    else:
        exp = machine.run([None, machine.LOOP, machine.PRINT][prog])
        steps = exp["steps"]
        out = [r[0] for r in exp["output"]]
    assert data["steps"] == steps and data["count"] == len(out)
    assert [data["t" + str(j)] for j in range(len(out))] == out
    print("PASS", prog, p, gas, data, flush=True)
    if prog == 0 and gas == 227 and p == 1 and "--render" in sys.argv:
        scene.render.filepath = str(root / "dist/inspection.png")
        bpy.ops.render.render(write_still=True, scene=scene.name)
print("PASS inspection ROMs, prefixes, decoded apps")
