from pathlib import Path
import bpy, sys

ROOT = Path(__file__).resolve().parent
sys.path.insert(0, str(ROOT))
from src import commands, renderer
import cpu, app, screen, click, machine


def build():
    assert bpy.app.version == (4, 5, 17)
    bpy.ops.wm.read_factory_settings(use_empty=True)
    bpy.context.preferences.filepaths.save_version = 0
    scene = bpy.context.scene
    cpu.gates()
    cpu.machine()
    cpu.firmware()
    cpu.rom("BC Loop ROM", machine.LOOP)
    cpu.rom("BC Squares ROM", machine.PRINT)
    commands.build()
    renderer.build()
    cmd = app.build()
    click.build()
    display = screen.build()
    carrier = bpy.data.collections.new("01   •   Model and computer")
    scene.collection.children.link(carrier)
    obj = bpy.data.objects.new(
        "B2_State", bpy.data.meshes.new("Model • live program and state point")
    )
    carrier.objects.link(obj)
    bpy.ops.object.select_all(action="DESELECT")
    obj.select_set(True)
    bpy.context.view_layer.objects.active = obj
    obj.lock_location = obj.lock_rotation = obj.lock_scale = (True, True, True)
    mod = obj.modifiers.new("Initial boot", "NODES")
    mod.node_group = cmd
    key = next(s.identifier for s in cmd.interface.items_tree if s.name == "Command")
    mod[key] = 5
    obj.update_tag()
    bpy.ops.object.modifier_apply(modifier=mod.name)
    print(
        "boot",
        len(obj.data.vertices),
        {k.name: k.data[0].value for k in obj.data.attributes if k.name.startswith("bc_")},
    )
    assert len(obj.data.vertices) == 9 and obj.data.attributes["bc_steps"].data[0].value == 341
    obj.modifiers.new("Display • committed app", "NODES").node_group = display
    dg = bpy.context.evaluated_depsgraph_get()
    print("Screen vertices", len(obj.evaluated_get(dg).data.vertices))
    bpy.data.texts.new("START HERE.txt").write((ROOT / "guide.txt").read_text())
    bpy.data.texts.new("Firmware.asm").write(machine.SOURCE)
    import inspector

    inspector.build()
    for tree in bpy.data.node_groups:
        assert all(l.is_valid for l in tree.links), tree.name
    print(
        "Graphs",
        len(bpy.data.node_groups),
        "nodes",
        sum(len(g.nodes) for g in bpy.data.node_groups),
    )
    path = ROOT / "dist/BlenderComputer-Slice1.blend"
    path.parent.mkdir(exist_ok=True)
    bpy.ops.wm.save_as_mainfile(filepath=str(path), compress=True)


if __name__ == "__main__":
    build()
