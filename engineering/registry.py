"""Shared catalog generated from the model schema and compiler instruction set."""

from tool_maker.contract import PROCEDURAL, MESH_OPS
from engineering.rules import REGISTRY, OPS

PATCHES = {
    "setting": ("socket", "value"),
    "bind": ("socket", "name"),
    "connect": ("from_node", "from_socket", "to_node", "to_socket"),
    "offset": ("xyz_m",),
}


def catalog():
    entries = {"measure." + key: value for key, value in REGISTRY.items()}

    def add(key, arg, result, backend, requirement, failure):
        entries[key] = dict(
            input=arg,
            output=result,
            backend=backend,
            requires=requirement,
            failure=failure,
        )

    add(
        "observe.graph",
        "bound object",
        "graph and controls",
        "bpy",
        "evaluated scene",
        "inconclusive",
    )
    for op in OPS:
        add(
            "assert." + op,
            "metric, limit, tolerance",
            "verdict",
            "Python",
            "valid rule",
            "inconclusive",
        )
    for op, fields in PATCHES.items():
        add(
            "repair." + op,
            fields,
            "candidate",
            "bpy",
            "copy of final node modifier",
            "reject",
        )
    for op in MESH_OPS:
        if op in PROCEDURAL:
            _, src, out, field, lo, hi = PROCEDURAL[op]
            args = (src, field, lo, hi)
        else:
            args = ("mesh", "offset_m") if MESH_OPS[op][1] else ("mesh",)
            out = "mesh"
        add("compile." + op, args, out, "Geometry Nodes", "v2 stream", "reject")
    return entries
