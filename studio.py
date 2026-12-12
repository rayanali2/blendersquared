"""Studio: explicit two-object selection and one shared bounded policy."""

import bpy
from sensor import G, GEO, objinfo, allof
from eyes import size
import jobs, requests_gn, studio_screen, tensor, agent

DEFAULT = "Fit a tray around these objects"
SCENE = "02   Studio"
MOD = "Request • preview"


def inputs(g):
    objects = []
    valid = []
    for index, key in enumerate(("Object A", "Object B"), 1):
        geo = objinfo(g, g.i[key])["Geometry"]
        geo = g.store(geo, "ag_asset", index)
        objects.append(geo)
        valid.append(g.cmp("GREATER_THAN", size(g, geo)["Face Count"], 0))
    joined = g.join(*objects)
    valid.append(g.cmp("LESS_EQUAL", size(g, joined)["Point Count"], 4096))
    return joined, allof(g, *valid)


def interface():
    g = G(
        "AG Studio",
        dict(
            Geometry=GEO,
            Request="STRING",
            Clearance="FLOAT",
            View="INT",
            **{"Object A": "OBJECT", "Object B": "OBJECT"}
        ),
        dict(Geometry=GEO),
    )
    orig, provided = inputs(g)
    parsed = g.call("AG Request", dict(Request=g.i["Request"])).outputs
    intent = g.sel(provided, parsed["Intent"])
    # Stray vertices must not change the footprint of a support.
    scope = g.switch(GEO, g.eq(intent, 4), jobs.faces_only(g, orig), orig)
    result = g.call(
        "AG Agent", dict(Geometry=scope, Handle=1, Intent=intent, Clearance=g.i["Clearance"])
    ).outputs
    status = result["Status"]
    fields = dict(
        Request=g.i["Request"],
        Clearance=g.i["Clearance"],
        Intent=intent,
        Status=status,
        Steps=result["Steps"],
        **{k: result[k] for k in agent.CALLS}
    )
    display = g.call("AG Studio Display", dict(Scope=scope, Preview=result[0], **fields)).outputs[0]
    allowed = g.any(g.eq(status, 1), g.eq(status, 4))
    candidate = g.switch(GEO, allowed, g.i[0], result[0])
    raw = tensor.choose(
        g,
        GEO,
        g.i["View"],
        [display, candidate, result["Log"], scope],
        "Monitor / checked result / log / input",
    )
    attrs = dict(
        ag_intent=intent,
        ag_status=status,
        ag_steps=result["Steps"],
        ag_reason=g.sel(provided, parsed["Reason"], 5),
    )
    attrs.update({"ag_" + k.lower(): result[k] for k in agent.CALLS})
    for k, v in attrs.items():
        raw = g.store(raw, k, v)
    tree = g.finish(dict(Geometry=raw))
    tree.is_modifier = True
    for item in tree.interface.items_tree:
        if item.name == "Request":
            item.default_value = DEFAULT
            item.description = "Fit a tray, build a shelf, make a channel or clean up these meshes"
        if item.name in ("Clearance", "View"):
            item.force_non_field = True
            if item.name == "View":
                item.default_value = 0
                item.min_value = 0
                item.max_value = 3
                item.description = (
                    "0 display, 1 checked result (only apply this view), 2 VM call log, 3 input"
                )
            else:
                item.default_value = 0.12
                item.min_value = 0.01
                item.max_value = 0.50
                item.description = "Horizontal gap per side, in meters"
    return tree


def example(collection, name, center, dims, loose=False, split=False):
    x, y, z = dims
    vs = [
        (x * u * 0.5, y * v * 0.5, z * w)
        for w in [0, 1]
        for u, v in [(-1, -1), (1, -1), (1, 1), (-1, 1)]
    ]
    fs = [(3, 2, 1, 0), (4, 5, 6, 7), (0, 1, 5, 4), (1, 2, 6, 5), (2, 3, 7, 6), (3, 0, 4, 7)]
    if loose:
        vs.extend([(-0.74, 0.38, 0.54), (0.28, -0.94, 0.15), (-0.78, -0.6, 0.76)])
    if split:
        vs.extend(vs[4:8])
        fs[1] = (8, 9, 10, 11)
    mesh = bpy.data.meshes.new(name + " mesh")
    mesh.from_pydata(vs, [], fs)
    mesh.update()
    obj = bpy.data.objects.new(name, mesh)
    collection.objects.link(obj)
    obj.location = center
    obj.hide_render = True
    obj.hide_set(True)
    return obj


def build():
    scene = bpy.data.scenes.new(SCENE)
    bpy.context.window.scene = scene
    scene.unit_settings.system = "METRIC"
    scene.unit_settings.scale_length = 1.0
    studio_screen.stage()
    studio_screen.build()
    requests_gn.build()
    tree = interface()
    inputs = bpy.data.collections.new("02   /   Input meshes • unhide to edit")
    scene.collection.children.link(inputs)
    a = example(inputs, "Object A", (-0.87, 0.12, 0.0), (1.24, 1.49, 0.91), loose=True)
    b = example(inputs, "Object B", (0.82, -0.2, 0.0), (0.9, 1.18, 1.41), split=True)
    b.rotation_euler.z = 0.23
    carrier = bpy.data.meshes.new("Studio • preview carrier")
    carrier.from_pydata([(0, 0, 0)], [], [])
    o = bpy.data.objects.new("Agent Studio", carrier)
    scene.collection.objects.link(o)
    o.lock_location = o.lock_rotation = o.lock_scale = (True, True, True)
    mod = o.modifiers.new(MOD, "NODES")
    mod.node_group = tree
    for k, v in {
        "Object A": a,
        "Object B": b,
        "Request": DEFAULT,
        "Clearance": 0.12,
        "View": 0,
    }.items():
        mod[tree.interface.items_tree[k].identifier] = v
    o.update_tag()
    bpy.ops.object.select_all(action="DESELECT")
    o.select_set(True)
    bpy.context.view_layer.objects.active = o
    return o
