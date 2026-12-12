"""Compile the native application runtime. Only Boot can demand VM evaluation.

The app record and the four emission rows are constant point attributes on
B2_State. Every edit snapshots them from its input before the modelling engine
replaces the state vertex. Failed installations write only bc_error.
"""
from src.nodes import Graph
from src.commands import RESET, integer

EMIT = 11
GEO = {"Geometry": "GEOMETRY"}
WORDS = ("Status", "Count", "Steps") + tuple(
    f"{prefix}{i}" for i in range(4) for prefix in ("T", "PC", "R", "Step"))
PERSIST = ("bc_p", "bc_a", "bc_shape", "bc_action", "bc_error") + tuple(
    "bc_" + key.lower() for key in WORDS) + tuple(f"bc_op{i}" for i in range(4))


def finish(g, result):
    tree = g.finish({"Geometry": result})
    for s in tree.interface.items_tree:
        if s.in_out == "INPUT" and s.socket_type == "NodeSocketInt":
            s.force_non_field = True
    return tree


def read(g, mesh, key):
    return g.sample(mesh, g.attr(key))


def valid_pair(g, value, first):
    return g.bool("OR", g.cmp("EQUAL", value, first), g.cmp("EQUAL", value, first + 1))


def parse():
    """Validate a complete emission buffer, independent of requested factors."""
    g = Graph("BC Parse and Install", {**GEO, **dict.fromkeys(WORDS, "INT")}, GEO)
    prev = g.i["Geometry"]
    grammar = g.bool("AND",
                     g.bool("AND", g.cmp("EQUAL", g.i["T0"], 1), g.cmp("EQUAL", g.i["T3"], 6)),
                     g.bool("AND", valid_pair(g, g.i["T1"], 2), valid_pair(g, g.i["T2"], 4)))
    error = g.switch("INT", grammar, 4, 0)
    error = g.switch("INT", g.cmp("EQUAL", g.i["Count"], 4), 3, error)
    error = g.switch("INT", g.cmp("EQUAL", g.i["Status"], 1), 2, error)
    failed = g.store(prev, "bc_error", error)

    # An empty geometry input + owner 1 puts either primitive at the origin.
    primitive = g.switch("INT", g.cmp("EQUAL", g.i["T1"], 3), 2, 20)
    model = g.call("B2_Edit_Add", {"Next": 1, "Command": primitive}).outputs[0]
    fresh = g.call("B2_Command_Write", {"Geometry": model, **RESET}).outputs[0]
    fields = {
        "bc_p": read(g, prev, "bc_p"), "bc_a": read(g, prev, "bc_a"),
        "bc_shape": g.i["T1"], "bc_action": g.i["T2"], "bc_error": 0,
        **{"bc_" + key.lower(): g.i[key] for key in WORDS},
        # A committed stream contains exactly four actual EMIT instructions.
        **{f"bc_op{i}": EMIT for i in range(4)}
    }
    for name, value in fields.items():
        fresh = g.store(fresh, name, value)
    return finish(g, g.switch("GEOMETRY", g.cmp("EQUAL", error, 0), failed, fresh))


def boot():
    g = Graph("BC Boot", GEO, GEO)
    mesh = g.i["Geometry"]
    primitive, action = (read(g, mesh, key) for key in ("bc_p", "bc_a"))
    supported = g.bool("AND", valid_pair(g, primitive, 0), valid_pair(g, action, 0))
    firmware = g.call("BC Firmware", {"Primitive": primitive, "Action": action})
    result = g.call("BC Parse and Install", {
        "Geometry": mesh, **{k: firmware.outputs[k] for k in WORDS}
    }).outputs[0]
    return finish(g, g.switch("GEOMETRY", supported, g.store(mesh, "bc_error", 1), result))


def edit():
    g = Graph("BC Run Button", GEO, GEO)
    mesh = g.i["Geometry"]
    binding = read(g, mesh, "bc_action")
    cmd = g.switch("INT", g.cmp("EQUAL", binding, 4), 9, 7)
    changed = g.call("B2_ApplyCommand", {"Geometry": mesh, "Command": cmd}).outputs[0]
    # Read from the upstream mesh, never from subdivided/interpolated data.
    for key in PERSIST:
        changed = g.store(changed, key, read(g, mesh, key))
    return finish(g, g.switch("GEOMETRY", valid_pair(g, binding, 4), mesh, changed))


def build():
    """Requires src.commands.build() and the firmware compiler to have run."""
    parse()
    boot()
    edit()
    g = Graph("BC Command", {**GEO, "Command": "INT"}, GEO)
    mesh, code = g.i["Geometry"], g.i["Command"]
    # Commands 1–4 set two independent input factors. Nothing is installed yet.
    offset = integer(g, "SUBTRACT", code, 1)
    prompt = g.store(mesh, "bc_p", integer(g, "DIVIDE", offset, 2))
    prompt = g.store(prompt, "bc_a", integer(g, "MODULO", offset, 2))
    choosing = g.bool("AND", g.cmp("GREATER_EQUAL", code, 1), g.cmp("LESS_EQUAL", code, 4))
    result = g.switch("GEOMETRY", choosing, mesh, prompt)
    for number, name in ((6, "BC Run Button"), (5, "BC Boot")):
        candidate = g.call(name, {"Geometry": mesh}).outputs[0]
        result = g.switch("GEOMETRY", g.cmp("EQUAL", code, number), result, candidate)
        result.node.label = f"{number} · {name}"
    tree = finish(g, result)
    tree.is_modifier = True
    return tree
