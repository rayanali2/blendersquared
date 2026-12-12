from pathlib import Path
import sys, bpy

root = Path(__file__).resolve().parent
sys.path.insert(0, str(root))
import studio, fixtures, eyes, sensor, operations, agent, session, agent_screen, abi


def build():
    assert bpy.app.version == (4, 5, 17)
    bpy.ops.wm.read_factory_settings(use_empty=True)
    bpy.context.preferences.filepaths.save_version = 0
    scene = bpy.context.scene
    scene.name = "01   Reference repair"
    scene.unit_settings.system = "METRIC"
    scene.unit_settings.scale_length = 1.0
    pairs = fixtures.install()
    eyes.build()
    sensor.build()
    sensor.source(pairs)
    operations.dispatch()
    operations.verify()
    agent.loop()
    session.transition()
    session.session()
    session.click()
    session.modifier()
    display = agent_screen.build()
    mesh = bpy.data.meshes.new("Workspace • editable output")
    mesh.from_pydata([(0, 0, 0)], [], [])
    for k, v in dict(ag_terminal=439, case=0, stage=0, status=0).items():
        mesh.attributes.new(k, "INT", "POINT").data[0].value = v
    o = bpy.data.objects.new("B2_State", mesh)
    col = bpy.data.collections.new("00   /   Agent workspace")
    scene.collection.children.link(col)
    col.objects.link(o)
    o.modifiers.new("Display • disable to see mesh", "NODES").node_group = display
    o.lock_location = o.lock_rotation = o.lock_scale = (True, True, True)
    bpy.ops.object.select_all(action="DESELECT")
    o.select_set(True)
    bpy.context.view_layer.objects.active = o
    bpy.data.texts.new("START HERE.txt").write((root / "guide.txt").read_text())
    bpy.data.texts.new("Firmware.asm").write(
        "# Typed measurement ROM\n" + abi.DIAGNOSTIC + "\n# Transformer policy ROM\n" + abi.POLICY
    )
    o = studio.build()
    for g in bpy.data.node_groups:
        assert all(l.is_valid for l in g.links), g.name
    print(
        "graphs",
        len(bpy.data.node_groups),
        "nodes",
        sum(len(g.nodes) for g in bpy.data.node_groups),
    )
    ev = o.evaluated_get(bpy.context.evaluated_depsgraph_get()).data
    print("view", len(ev.vertices))
    assert len(ev.vertices) > 100
    print(
        "Studio",
        {
            k.name: k.data[0].value
            for k in ev.attributes
            if k.name.startswith("ag_") and k.data_type == "INT"
        },
        flush=True,
    )
    assert ev.attributes["ag_status"].data[0].value == 1
    bpy.ops.wm.save_as_mainfile(
        filepath=str(root / "dist/BlenderAgent-Studio.blend"), compress=True
    )


if __name__ == "__main__":
    build()
