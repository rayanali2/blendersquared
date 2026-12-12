"""Compile an atomic two-object installer and ID-addressed native controls.

The renderer and each control read the last successfully installed record.
Only Boot consumes firmware output. Pending prompts never drive modelling.
"""

from src.nodes import Graph
from src.commands import RESET, integer, owner

GEO = {"Geometry": "GEOMETRY"}
LENGTH = 14
WORDS = ("Status", "Count", "Steps") + tuple(f"T{i}" for i in range(LENGTH))
FIELDS = ("Shape A", "Shape B", "Action A", "Action B")
PROMPTS = ((5, 6, 8, 9), (6, 5, 9, 8), (5, 5, 9, 9), (6, 6, 8, 8))
PERSIST = ("bc_prompt", "bc_error", "bc_shape0", "bc_shape1", "bc_action0", "bc_action1") + tuple(
    "bc_" + key.lower() for key in WORDS
)
CAMERA = {"Yaw": 0.16, "Pitch": 0.42, "Distance": 8.0}


def finish(g, result):
    tree = g.finish({"Geometry": result})
    for s in tree.interface.items_tree:
        if s.in_out == "INPUT" and s.socket_type == "NodeSocketInt":
            s.force_non_field = True
    return tree


def read(g, mesh, key):
    return g.sample(mesh, g.attr(key))


def pair(g, value, first):
    return g.bool("OR", g.cmp("EQUAL", value, first), g.cmp("EQUAL", value, first + 1))


def decode():
    """Two CREATE records followed by two BIND records. IDs are not indices."""
    g = Graph("BC Decode", dict.fromkeys(WORDS, "INT"), dict.fromkeys(("Error", *FIELDS), "INT"))
    t = [g.i[f"T{i}"] for i in range(LENGTH)]
    valid = [g.cmp("EQUAL", t[0], 1), g.cmp("EQUAL", t[-1], 10)]
    decoded = {}
    for tag, label, first, start in ((2, "Shape", 5, 1), (7, "Action", 8, 7)):
        for k in (start, start + 3):
            valid.extend(
                [g.cmp("EQUAL", t[k], tag), pair(g, t[k + 1], 3), pair(g, t[k + 2], first)]
            )
        valid.append(g.cmp("NOT_EQUAL", t[start + 1], t[start + 4]))
        # Resolve each pair independently so reordered bindings retain their target.
        for object_id, slot in ((3, "A"), (4, "B")):
            here = g.cmp("EQUAL", t[start + 1], object_id)
            decoded[f"{label} {slot}"] = g.switch("INT", here, t[start + 5], t[start + 2])
    while len(valid) > 1:
        valid = [g.bool("AND", left, right) for left, right in zip(valid[::2], valid[1::2])] + (
            valid[-1:] if len(valid) % 2 else []
        )
    error = g.switch("INT", valid[0], 4, 0)
    error = g.switch("INT", g.cmp("EQUAL", g.i["Count"], LENGTH), 3, error)
    error = g.switch("INT", g.cmp("EQUAL", g.i["Status"], 1), 2, error)
    return g.finish({"Error": error, **decoded})


def parse():
    g = Graph("BC Parse and Install", {**GEO, **dict.fromkeys(WORDS, "INT")}, GEO)
    prev = g.i["Geometry"]
    record = g.call("BC Decode", {k: g.i[k] for k in WORDS}).outputs
    failed = g.store(prev, "bc_error", record["Error"])
    fields = {
        "bc_prompt": read(g, prev, "bc_prompt"),
        "bc_error": 0,
        **{"bc_" + key.lower(): g.i[key] for key in WORDS},
    }
    objects = []
    for i, label in enumerate(("A", "B")):
        shape = fields[f"bc_shape{i}"] = record["Shape " + label]
        fields[f"bc_action{i}"] = record["Action " + label]
        # B2's first primitive is at the origin. Give it its bytecode owner
        # before joining, independent of creation order and mesh indices.
        command = g.switch("INT", g.cmp("EQUAL", shape, 6), 2, 20)
        mesh = g.call("B2_Edit_Add", {"Next": 1, "Command": command}).outputs[0]
        mesh = owner(g, mesh, 3 + i)
        objects.append(
            g.node(
                "GeometryNodeSetPosition",
                {"Geometry": mesh, "Offset": ((-1.6, 1.6)[i], 0, 0)},
                "Place " + label,
            ).outputs[0]
        )
    defaults = dict(RESET, **CAMERA, Active=3, Count=2, Next=5)
    fresh = g.call("B2_Command_Write", {"Geometry": g.join(*objects), **defaults}).outputs[0]
    for name, value in fields.items():
        fresh = g.store(fresh, name, value)
    ok = g.cmp("EQUAL", record["Error"], 0)
    return finish(g, g.switch("GEOMETRY", ok, failed, fresh))


def boot():
    g = Graph("BC Boot", GEO, GEO)
    mesh = g.i["Geometry"]
    prompt = read(g, mesh, "bc_prompt")
    valid = g.bool(
        "AND", g.cmp("GREATER_EQUAL", prompt, 0), g.cmp("LESS_THAN", prompt, len(PROMPTS))
    )
    factors = {}
    for name, values in zip(FIELDS, zip(*PROMPTS)):
        n = g.node("GeometryNodeIndexSwitch", data_type="INT", label="Prompt · " + name)
        while len(n.index_switch_items) < len(PROMPTS):
            n.index_switch_items.new()
        factors[name] = g.set(n, dict(enumerate((prompt, *values)))).outputs[0]
    firmware = g.call("BC Firmware", factors)
    result = g.call(
        "BC Parse and Install", {"Geometry": mesh, **{k: firmware.outputs[k] for k in WORDS}}
    ).outputs[0]
    return finish(g, g.switch("GEOMETRY", valid, g.store(mesh, "bc_error", 1), result))


def edit():
    g = Graph("BC Run Button", {**GEO, "ID": "INT"}, GEO)
    mesh, target = g.i["Geometry"], g.i["ID"]
    binding = g.switch(
        "INT", g.cmp("EQUAL", target, 4), read(g, mesh, "bc_action0"), read(g, mesh, "bc_action1")
    )
    cmd = g.switch("INT", g.cmp("EQUAL", binding, 8), 9, 7)
    # Force target selection on each button press even after a previous
    # subdivision changed the order of the mesh's connected components.
    selected = g.call("B2_ApplyCommand", {"Geometry": mesh, "Command": 3, "ID": target}).outputs[0]
    changed = g.call("B2_ApplyCommand", {"Geometry": selected, "Command": cmd}).outputs[0]
    for key in PERSIST:
        changed = g.store(changed, key, read(g, mesh, key))
    valid = g.bool("AND", pair(g, target, 3), pair(g, binding, 8))
    return finish(g, g.switch("GEOMETRY", valid, mesh, changed))


def build():
    """Requires src.commands.build() and the firmware compiler to have run."""
    decode()
    parse()
    boot()
    edit()
    g = Graph("BC Command", {**GEO, "Command": "INT"}, GEO)
    mesh, code = g.i["Geometry"], g.i["Command"]
    prompt = g.store(mesh, "bc_prompt", integer(g, "SUBTRACT", code, 1))
    choosing = g.bool(
        "AND", g.cmp("GREATER_EQUAL", code, 1), g.cmp("LESS_EQUAL", code, len(PROMPTS))
    )
    result = g.switch("GEOMETRY", choosing, mesh, prompt)
    action = g.call("BC Run Button", {"Geometry": mesh, "ID": integer(g, "SUBTRACT", code, 3)})
    result = g.switch("GEOMETRY", pair(g, code, 6), result, action.outputs[0])
    install = g.call("BC Boot", {"Geometry": mesh})
    result = g.switch("GEOMETRY", g.cmp("EQUAL", code, 5), result, install.outputs[0])
    tree = finish(g, result)
    tree.is_modifier = True
    return tree
