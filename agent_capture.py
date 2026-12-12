"""Render the saved Agent after one native Run. The saved file is never modified."""

import sys
from pathlib import Path

import bpy

ROOT = Path(__file__).resolve().parent
sys.path.insert(0, str(ROOT))

from agent_screen import FIELDS
from capture import hero


def run(carrier, command):
    bpy.context.view_layer.objects.active = carrier
    mod = carrier.modifiers.new("Agent control", "NODES")
    mod.node_group = bpy.data.node_groups["AG Command"]
    mod[mod.node_group.interface.items_tree["Command"].identifier] = command
    carrier.update_tag()
    bpy.ops.object.modifier_move_to_index(modifier=mod.name, index=0)
    assert "FINISHED" in bpy.ops.object.modifier_apply(modifier=mod.name)


def readouts(carrier):
    mesh = carrier.evaluated_get(bpy.context.evaluated_depsgraph_get()).data
    keys = mesh.attributes["bc_metric"].data
    values = mesh.attributes["bc_readout"].data
    result = {}
    for k, v in zip(keys, values):
        if k.value:
            name = FIELDS[k.value - 1]
            assert result.setdefault(name, v.value) == v.value
    assert set(result) == set(FIELDS)
    print("Display", result, flush=True)
    return result


def main():
    folder = ROOT / "dist"
    bpy.ops.wm.open_mainfile(filepath=str(folder / "BlenderAgent.blend"), use_scripts=False)
    carrier = bpy.data.objects["B2_State"]
    scene = bpy.context.scene
    initial = readouts(carrier)
    assert initial["Case"] == 0 and initial["Stage"] == 0
    run(carrier, 6)
    live = readouts(carrier)
    assert live["Status"] == 1 and live["Stage"] == 3 and live["Steps"] > 0
    assert live["Before"] > live["After"] == 0 and live["Hits"] > 0
    for i in range(1, 6):
        actual = carrier.data.attributes[f"call{i}"].data[0].value
        assert actual == i
        if f"Call{i}" in live:
            assert live[f"Call{i}"] == actual
    for name in ("preview", "hero"):
        if name == "hero":
            hero(scene)
        scene.render.filepath = str(folder / f"{name}.png")
        bpy.ops.render.render(write_still=True)


if __name__ == "__main__":
    main()
