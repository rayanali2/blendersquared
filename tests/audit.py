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
    assert bpy.data.node_groups["BC Click"].is_tool


def values(mesh):
    return {k.name: k.data[0].value for k in mesh.attributes if k.name.startswith("bc_")}


def counts(mesh):
    ids = [v.value for v in mesh.attributes["b2_object"].data]
    faces = [ids[p.vertices[0]] for p in mesh.polygons]
    assert ids.count(0) == 1 and set(ids) == {0, 3, 4}
    return [(ids.count(i), faces.count(i)) for i in (3, 4)]


def spans(mesh):
    ids = mesh.attributes["b2_object"].data
    result = []
    for target in (3, 4):
        z = [v.co.z for v in mesh.vertices if ids[v.index].value == target]
        result.append(round(max(z) - min(z), 4))
    return result


def apply(obj, command):
    mod = obj.modifiers.new("Run on original geometry", "NODES")
    mod.node_group = bpy.data.node_groups["BC Command"]
    mod[mod.node_group.interface.items_tree["Command"].identifier] = command
    obj.update_tag()
    bpy.ops.object.modifier_move_to_index(modifier=mod.name, index=0)
    assert "FINISHED" in bpy.ops.object.modifier_apply(modifier=mod.name)
    assert values(obj.data)["bc_error"] == 0
    print("Command", command, "v/f", counts(obj.data), "Z spans", spans(obj.data), flush=True)


def verify():
    obj = bpy.context.scene.objects["B2_State"]
    assert obj == bpy.context.active_object
    assert counts(obj.data) == [(8, 6), (42, 80)]
    initial = values(obj.data)
    assert initial["bc_prompt"] == 0
    apply(obj, 2)
    assert values(obj.data) == dict(initial, bc_prompt=1)
    apply(obj, 5)
    record = values(obj.data)
    stream = [record[f"bc_t{i}"] for i in range(record["bc_count"])]
    print("Installed", stream, "steps", record["bc_steps"])
    assert len(stream) == 14 and record["bc_status"] == 1 and record["bc_steps"] > 0
    assert record["bc_action0"] == 9 and record["bc_action1"] == 8
    assert counts(obj.data) == [(42, 80), (8, 6)] and spans(obj.data) == [2, 2]
    apply(obj, 6)
    assert counts(obj.data) == [(242, 240), (8, 6)] and spans(obj.data) == [2, 2]
    apply(obj, 7)
    assert counts(obj.data) == [(242, 240), (8, 6)] and spans(obj.data) == [2, 2.4]
    assert values(obj.data) == record
    display = obj.evaluated_get(bpy.context.evaluated_depsgraph_get()).data
    assert len(display.vertices) > len(obj.data.vertices)
    print("PASS isolated Boot and edits on two IDs. Screen vertices", len(display.vertices))


audit()
verify()
