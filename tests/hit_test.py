"""Boundary and inactive-control checks on native evaluated BC Hit Test nodes."""
import bpy
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
from click import BUTTONS, hit_test
from src.nodes import Graph

hit = hit_test()
g = Graph("Check input", dict(Geometry="GEOMETRY", X="FLOAT", Y="FLOAT", Action="INT"),
          dict(Geometry="GEOMETRY"))
geo = g.store(g.i[0], "bc_action", g.i[3])
cmd = g.call(hit, {0: geo, 1: g.i[1], 2: g.i[2]}).outputs[0]
tree = g.finish(dict(Geometry=g.store(geo, "cmd", cmd)))
obj = bpy.context.object
mod = obj.modifiers.new("Check", "NODES")
mod.node_group = tree
sockets = {s.name: s.identifier for s in tree.interface.items_tree if s.in_out == "INPUT"}


def check(x, y, action, expected):
    for name, value in dict(X=float(x), Y=float(y), Action=action).items():
        mod[sockets[name]] = value
    obj.update_tag()
    dg = bpy.context.evaluated_depsgraph_get()
    actual = obj.evaluated_get(dg).data.attributes["cmd"].data[0].value
    assert actual == expected, (x, y, action, expected, actual)


cases = 0
for button in BUTTONS:
    for action in [0, 4, 5, 10]:
        for u, v in [(-.49,-.49), (-.49,.49), (.49,-.49), (.49,.49), (0,0)]:
            command = button["cmd"]
            enabled = command != 6 or action in (4, 5)
            check(button["x"]+u*button["w"], button["y"]+v*button["h"],
                  action, command if enabled else 0)
            cases += 1
check(0, 0, 4, 0)
check(-15, 4, 5, 0)
print("PASS hit test", cases + 2)
