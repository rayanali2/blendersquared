"""Live authoring in one worker, independent rebinding and mutation in another."""

import json, sys, bpy
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
from tool_maker.author import propose, observe, share
from tool_maker.runtime import compile_tool
from tool_maker.tests.scene import collection, path
from engineering.measurements import measure
from engineering.rules import interpret, verdict

bpy.ops.wm.read_factory_settings(use_empty=True)
a = collection("Guide")
folder = Path(sys.argv[-1])
if "--reuse" in sys.argv:
    path(a, "New guide", [[(1, 0, 0), (9, 0, 0)]])
    with bpy.data.libraries.load(str(folder / "portable.blend")) as (_, dest):
        dest.objects = ["Blender² • Check"]
    ob = dest.objects[0]
    bpy.context.scene.collection.objects.link(ob)
    m = ob.modifiers[0]
    keys = m.node_group.interface.items_tree
    m[keys["A"].identifier] = a
    rule = json.loads((folder / "rule.json").read_text())
    for count, status in [(5, "pass"), (4, "fail")]:
        m[keys["1 count"].identifier] = count
        ob.update_tag()
        readings = measure(ob)
        print(status, readings)
        assert abs(readings["extent_x"] - 8.3) < 1e-5
        assert verdict(rule, readings)["status"] == status
else:
    path(a, "Run", [[(0, 0, 0), (0, 0, 4)]])
    prev = None
    history = []
    for i, q in enumerate(
        json.loads(
            Path(__file__).with_name("fixtures").joinpath("tools.json").read_text()
        )
    ):
        p = propose(q, observe(a, None), prev if i == 3 else None, 18097)
        print("PROGRAM", i, p, flush=True)
        o = compile_tool(p, a)
        r = measure(o)
        print("OUTPUT", r, flush=True)
        assert (r["vertices"], r["faces"], r["components"]) == [
            (7, 0, 7),
            (24, 14, 1),
            (40, 30, 5),
            (24, 18, 3),
        ][i]
        assert abs(r["extent_x"] - [0, 0.4, 0.3, 0.3][i]) < 1e-5
        assert abs(r["min_z"] - [0, 0, -0.15, 1.85][i]) < 1e-5
        prev = dict(program=p, request=q, result=r)
        history.append(prev)
        share(o, folder / f"out{i}.blend", True)
        if i == 2:
            share(o, folder / "portable.blend")
    (folder / "history.json").write_text(json.dumps(history, indent=2))
    q = "The output must have exactly 5 disconnected components."
    rule = dict(expectation=q, assertion=interpret(q))
    print(rule)
    assert rule["assertion"]["metric"] == "components"
    (folder / "rule.json").write_text(json.dumps(rule))
