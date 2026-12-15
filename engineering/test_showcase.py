import bpy, sys, json
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
from engineering.measurements import measure

C = bpy.context
ob = C.scene.objects["Height investigation"]
mod = ob.modifiers[0]


def setval(ob, key, value):
    m = ob.modifiers[-1]
    m[m.node_group.interface.items_tree[key].identifier] = value
    ob.update_tag()


def read():
    mesh = ob.evaluated_get(C.evaluated_depsgraph_get()).data
    return {
        attr.name: attr.data[0].value
        for attr in mesh.attributes
        if attr.name
        in (
            "Original_mm",
            "Preview_mm",
            "Original_status",
            "Preview_status",
            "Instruction",
        )
    }


assert (
    not bpy.app.online_access and not C.preferences.filepaths.use_scripts_auto_execute
)
rows = []
for step in range(1, 7):
    setval(ob, "Step", step)
    state = read()
    rows.append(state)
    print(step, state, flush=True)
    assert state["Instruction"] == [13, 11, 0][(step - 1) % 3]
    for i, name in enumerate(("Original", "Preview")):
        src = mod[mod.node_group.interface.items_tree[name].identifier]
        height = round(measure(src)["extent_z"] * 1000)
        assert height == state[name + "_mm"] == [500, 2000][i]
        assert state[name + "_status"] == (-1 if step < 2 + i * 3 else i)
setval(C.scene.objects["HeightFault"], "Height", 2.0)
assert read()["Original_status"] == 1
setval(ob, "Target", 1250)
assert read()["Preview_status"] == 0
setval(C.scene.objects["Proposed repair"], "Height", 1.25)
assert read()["Preview_status"] == 1
print("NATIVE PASS")
Path(sys.argv[-1]).write_text(json.dumps(rows, indent=2))
