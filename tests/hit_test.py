"""Boundary and inactive-control checks on native evaluated BC Hit Test nodes."""

import bpy
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
from click import BUTTONS, hit_test
from src.nodes import Graph

hit = hit_test()
g = Graph(
    "Check input",
    dict(Geometry="GEOMETRY", X="FLOAT", Y="FLOAT", A="INT", B="INT"),
    dict(Geometry="GEOMETRY"),
)
geo = g.store(g.i[0], "bc_action0", g.i["A"])
geo = g.store(geo, "bc_action1", g.i["B"])
cmd = g.call(hit, {0: geo, 1: g.i[1], 2: g.i[2]}).outputs[0]
tree = g.finish(dict(Geometry=g.store(geo, "cmd", cmd)))
obj = bpy.context.object
mod = obj.modifiers.new("Check", "NODES")
mod.node_group = tree
sockets = {s.name: s.identifier for s in tree.interface.items_tree if s.in_out == "INPUT"}


def check(x, y, a, b, expected):
    for name, value in dict(X=float(x), Y=float(y), A=a, B=b).items():
        mod[sockets[name]] = value
    obj.update_tag()
    dg = bpy.context.evaluated_depsgraph_get()
    actual = obj.evaluated_get(dg).data.attributes["cmd"].data[0].value
    assert actual == expected, (x, y, action, expected, actual)


cases = 0
for button in BUTTONS:
    for a in (0, 8, 9, 10):
        for b in (0, 8, 9, 10):
            for u, v in [(-0.49, -0.49), (-0.49, 0.49), (0.49, -0.49), (0.49, 0.49), (0, 0)]:
                command = button["cmd"]
                enabled = command < 6 or (a, b)[command - 6] in (8, 9)
                check(
                    button["x"] + u * button["w"],
                    button["y"] + v * button["h"],
                    a,
                    b,
                    command if enabled else 0,
                )
                cases += 1
check(0, 0, 8, 9, 0)
check(-15, 4, 9, 8, 0)
print("PASS hit test", cases + 2)
