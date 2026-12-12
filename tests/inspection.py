import bpy, sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))
import machine as m, learn

assert not bpy.context.preferences.filepaths.use_scripts_auto_execute
assert not bpy.data.libraries and not any(t.use_module for t in bpy.data.texts)
bpy.context.window.scene = scene = bpy.data.scenes["02   CPU inspection"]
obj = scene.objects["Step CPU"]
md = obj.modifiers[0]
inputs = {s.name: s.identifier for s in md.node_group.interface.items_tree if s.in_out == "INPUT"}
print("modifier", inputs, dict(md.items()))
W = learn.train()[0]
for prog, p, a, gas in [(0, 1, 0, i) for i in [1, 24, 84, 168, 252, 336, 341, 400]] + [
    (1, 0, 0, 400),
    (2, 0, 0, 400),
    (0, 1, 1, 341),
]:
    for k, v in dict(Gas=gas, Program=prog, Sphere=bool(p), Subdivide=bool(a)).items():
        md[inputs[k]] = v
    obj.update_tag()
    mesh = obj.evaluated_get(bpy.context.evaluated_depsgraph_get()).data
    regs = {s.name[8:]: s.data[0].value for s in mesh.attributes if s.name.startswith("inspect_")}
    print(prog, p, a, gas, len(mesh.vertices), regs, flush=True)
    ref = m.run([m.FIRMWARE, m.LOOP, m.PRINT][prog], W, p, a, gas)
    assert [regs[k] for k in ("steps", "status", "pc", "op", "score", "count")] == [
        ref["steps"],
        ref["status"],
        *ref["trace"][-1][:2],
        ref["trace"][-1][11],
        len(ref["output"]),
    ]
    assert [regs["t" + str(i)] for i in range(len(ref["output"]))] == [x[0] for x in ref["output"]]
    if prog == 0 and gas >= 341:
        assert (regs["shape"], regs["action"]) == (2 + p, 4 + a)
    if gas == 341 and not a and "--render" in sys.argv:
        scene.render.filepath = str(ROOT / "dist/inspection.png")
        bpy.ops.render.render(write_still=True, scene=scene.name)
print("PASS distinct scene, program selection, in-flight trace, HALT, parsed preview")
