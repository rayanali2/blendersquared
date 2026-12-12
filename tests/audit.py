"""Open with --factory-startup --offline-mode -Y. Only import Blender's bpy.

Re-evaluate the shipped file in isolation. This script never imports the engine,
training code, or source assets. It does not save changes to the input file.
"""

import bpy


def audit():
    print("Runtime", bpy.app.version_string, bpy.app.build_hash.decode())
    print("Input", bpy.data.filepath)
    print(
        "Auto-exec",
        bpy.context.preferences.filepaths.use_scripts_auto_execute,
        "Online access",
        bpy.app.online_access,
    )
    assert not bpy.app.online_access
    assert not bpy.context.preferences.filepaths.use_scripts_auto_execute
    assert not bpy.data.libraries
    paths = bpy.utils.blend_paths(absolute=False, local=False, packed=False)
    assert not paths, paths
    assert not bpy.data.cache_files and not bpy.data.actions
    assert all(i.type == "RENDER_RESULT" for i in bpy.data.images)
    assert set(bpy.data.texts.keys()) == {"START HERE.txt", "Firmware.asm"}
    for text in bpy.data.texts:
        assert not text.use_module and not text.filepath
        # Both embedded human-readable documents must remain non-executable.
        try:
            compile(text.as_string(), text.name, "exec")
        except SyntaxError:
            pass
        else:
            raise AssertionError(f"Unexpected Python document {text.name}")
    print("Non-Python texts", list(bpy.data.texts.keys()))

    blocks = set(bpy.data.user_map())
    blocks.update(t for obj in list(blocks) if (t := getattr(obj, "node_tree", None)))
    for block in blocks:
        assert not block.is_missing and not block.library, block
        anim = getattr(block, "animation_data", None)
        assert not anim or not anim.drivers, block
        if isinstance(block, bpy.types.NodeTree):
            assert all(link.is_valid for link in block.links), block
            for n in block.nodes:
                assert n.bl_idname not in (
                    "ShaderNodeScript",
                    "GeometryNodeBake",
                    "GeometryNodeSimulationOutput",
                    "NodeUndefined",
                ), n
    for obj in bpy.data.objects:
        for modifier in obj.modifiers:
            if modifier.type == "NODES":
                assert not modifier.bakes, modifier.name
    handlers = sorted(
        {
            fn.__module__
            for name in dir(bpy.app.handlers)
            if isinstance(group := getattr(bpy.app.handlers, name), list)
            for fn in group
        }
    )
    print("Host handler modules", handlers)
    print("PASS", len(blocks), "datablocks checked. No external paths, actions, drivers or bakes.")
    print("Node tools", [t.name for t in bpy.data.node_groups if t.is_tool])
    assert bpy.data.node_groups["AG Click"].is_tool


def inspect(mesh, name):
    if len(mesh.vertices) == 1 and name in ("status", "stage") and name not in mesh.attributes:
        return 0
    return mesh.attributes[name].data[0].value


def trans(obj, cmd):
    mod = obj.modifiers.new("State", "NODES")
    mod.node_group = bpy.data.node_groups["AG Command"]
    mod[mod.node_group.interface.items_tree["Command"].identifier] = cmd
    obj.update_tag()
    bpy.ops.object.modifier_move_to_index(modifier=mod.name, index=0)
    assert "FINISHED" in bpy.ops.object.modifier_apply(modifier=mod.name)
    mesh = obj.data
    result = [inspect(mesh, k) for k in ("case", "stage", "status")]
    print("Transition", cmd, result, len(mesh.vertices))
    return result


def run():
    if "01   Reference repair" in bpy.data.scenes:
        bpy.context.window.scene = bpy.data.scenes["01   Reference repair"]
    obj = bpy.data.objects["B2_State"]
    pairs = [bpy.data.objects["Historic tube  •  " + k] for k in ["Input", "Reference"]]
    assert trans(obj, 6) == [0, 3, 1]
    assert len(obj.data.vertices) == 12
    for p in pairs:
        p.location.x += 0.02
        assert trans(obj, 7) == [0, 3, 5]
        p.location.x -= 0.02
        assert trans(obj, 6) == [0, 3, 1]
    print("PASS stale input and stale target blocked Apply")
    obj.data.vertices[0].co.z -= 0.05
    obj.data.update()
    assert trans(obj, 7) == [0, 3, 5]
    assert trans(obj, 6) == [0, 3, 1] and trans(obj, 7) == [0, 4, 1]
    print("PASS changed candidate blocked, fresh assessment succeeded")
    assert trans(obj, 6) == [0, 4, 1]
    assert trans(obj, 8) == [0, 0, 0]
    assert trans(obj, 4) == [3, 0, 0] and trans(obj, 6) == [3, 3, 1]
    assert [inspect(obj.data, "call" + str(i)) for i in range(1, 5)] == [1, 3, 4, 5]
    print("PASS detached face recovery")
    # The reusable modifier takes the caller mesh and an explicit reference object.
    a, b = pairs
    copy = a.copy()
    copy.data = a.data.copy()
    bpy.context.scene.collection.objects.link(copy)
    copy.hide_set(False)
    mod = copy.modifiers.new("Reference pair", "NODES")
    tree = bpy.data.node_groups["AG Compare and Preview"]
    mod.node_group = tree
    mod[tree.interface.items_tree["Reference"].identifier] = b
    for mode, n in [(0, 10), (1, 12), (2, 5), (3, 16), (4, 42)]:
        mod[tree.interface.items_tree["View mode"].identifier] = mode
        copy.update_tag()
        m = copy.evaluated_get(bpy.context.evaluated_depsgraph_get()).data
        print("Custom view", mode, len(m.vertices), inspect(m, "ag_status"))
        assert len(m.vertices) == n and inspect(m, "ag_status") == 1
        if mode == 0:
            assert sum(v.value for v in m.attributes["ag_hit"].data) == 2
        if mode == 2:
            assert [v.value for v in m.attributes["action"].data] == [1, 2, 3, 4, 5]
        if mode == 3:
            assert [v.value for v in m.attributes["word"].data][:5] == [1, 1, 90, 1, 2]
        if mode == 4:
            assert m.attributes["status"].data[-1].value == 1
    assert len(copy.data.vertices) == 10
    mod[tree.interface.items_tree["View mode"].identifier] = 1
    copy.update_tag()
    bpy.context.view_layer.objects.active = copy
    assert "FINISHED" in bpy.ops.object.modifier_apply(modifier=mod.name)
    assert len(copy.data.vertices) == 12 and len(a.data.vertices) == 10
    print("PASS standalone modifier, five views, actual editable duplicate")


audit()
run()
