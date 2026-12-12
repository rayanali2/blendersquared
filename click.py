"""Generate the native monitor tool. No Python is involved in normal use."""

from itertools import combinations

import bpy

from src.nodes import Graph
from src.tools import asset, pointer, rect
from screen import BUTTONS


def hit_test():
    """Use the same rectangles as the visible controls. Ignore blank slots."""
    assert sorted(b["cmd"] for b in BUTTONS) == list(range(1, 8))
    for a, b in combinations(BUTTONS, 2):
        assert any(
            2 * abs(a[axis] - b[axis]) >= a[extent] + b[extent]
            for axis, extent in (("x", "w"), ("y", "h"))
        ), (a, b)

    g = Graph("BC Hit Test", dict(Geometry="GEOMETRY", X="FLOAT", Y="FLOAT"), dict(Command="INT"))
    code = 0
    for b in BUTTONS:
        x, y, w, h = [b[k] for k in ("x", "y", "w", "h")]
        hit = rect(g, g.i["X"], g.i["Y"], x - w / 2, x + w / 2, y - h / 2, y + h / 2)
        n = b["cmd"]
        if n in (6, 7):
            # Each slot reads its own parsed action, never the pending prompt.
            action = g.sample(g.i["Geometry"], g.attr(f"bc_action{n-6}"))
            installed = g.bool("OR", g.cmp("EQUAL", action, 8), g.cmp("EQUAL", action, 9))
            hit = g.bool("AND", hit, installed)
        code = g.switch("INT", hit, code, n)
        code.node.label = (
            f"Prompt {n}" if n < 5 else {5: "Boot", 6: "Generated A", 7: "Generated B"}[n]
        )
    return g.finish(dict(Command=code))


def build():
    pointer_group = bpy.data.node_groups.get("B2_Pointer") or pointer()
    buttons = hit_test()
    g = Graph("BC Click", dict(Geometry="GEOMETRY"), dict(Geometry="GEOMETRY"))
    src = g.i["Geometry"]
    pos = g.call(pointer_group).outputs
    cmd = g.call(buttons, dict(Geometry=src, X=pos["X"], Y=pos["Y"])).outputs["Command"]
    valid = g.bool("AND", pos["Valid"], g.cmp("GREATER_THAN", cmd, 0))
    edited = g.call("BC Command", dict(Geometry=src, Command=cmd)).outputs["Geometry"]
    commit = g.switch("GEOMETRY", valid, src, edited)
    return asset(
        g.finish(dict(Geometry=commit)),
        "Choose a prompt, boot firmware, or use either installed control. Re-arm per click.",
        wait=True,
    )
