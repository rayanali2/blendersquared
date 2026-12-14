"""Run on a fresh opened file. Assertions use only bpy and independent geometry."""

import sys, json
from pathlib import Path

sys.path.insert(0, str(Path(__file__).parent))
from scene import *

kind = sys.argv[-1]
rail = kind == "rail"
assert not bpy.app.autoexec_fail and not bpy.app.online_access
assert not bpy.data.libraries and not bpy.data.texts
assert not any("tool_maker" in name for name in C.preferences.addons.keys())
o = carrier()
rows = []


def check(label, want, valid=True):
    row = read(o)
    print("CASE", label, want, row, flush=True)
    assert row["status"] == want, label
    if valid:
        assert row["mask"] == (63 if want else 47) and row["steps"] == (6 if want else 5), label
    rows.append(dict(case=label, **row))


check("portable", 1)
setport(o, "Monitor", False)
a, b = inputs(kind)
x, y = a.objects[0], b.objects[0]
x.name = "Random.340"
y.name = "Furniture.072"
bind(o, a, b)
C.view_layer.update()
before = snapshot(a), snapshot(b)
check("rebound", 1)
assert before == (snapshot(a), snapshot(b))
if rail:
    p = y.data.splines[0].points
    for end in (3, 2.85, 3.04, 3.1):
        p[-1].co.x = end
        C.view_layer.update()
        check(str(end), gaps(x, y, 0.1))
    p[-1].co.x = 0
    p[0].co.x = 3
    check("reversed", 0)
    y.location.x = 5
    check("moved", 1)
    x.location.x = 5
    check("follow", 0)
    other = collection("Fork")
    z = path(other, "Near", [[(5, 0, 0), (6, 0, 0)], [(7, 0, 0), (8, 0, 0)]])
    bind(o, a, other)
    check("two splines", 0)
    path(other, "Other", [[(8.05, 0, 0), (11, 0, 0)]])
    check("ambiguous", 2, False)
else:
    for pos in (4.5, 4.1, 4.095, 4.08, 3.5):
        y.location.x = pos
        C.view_layer.update()
        check(str(pos), overlap(x, y, 0.01))
    parent = bpy.data.objects.new("Rig", None)
    C.scene.collection.objects.link(parent)
    y.parent = parent
    y.rotation_euler.z = 0.71
    for offset in (0, 1):
        parent.location.x = offset
        C.view_layer.update()
        check("rotated-parent-" + str(offset), overlap(x, y, 0.01))
    parent.location.x = 0
    setport(o, "Metres per unit", 0.01)
    check("cm units", 0)
    setport(o, "Metres per unit", 1.0)
    for i in range(8):
        box(b, str(i), (10 + i, 0, 0), (1, 1, 1))
    check("budget", 2, False)
bind(o, a, None)
check("unbound", 2, False)
bind(o, a, collection("Nothing"))
check("empty", 2, False)
bind(o, a, a)
check("same owner", 2, False)
wrong = collection("Bad")
if rail:
    box(wrong, "Wrong", (0, 0, 0), (1, 1, 1))
else:
    path(wrong, "Wrong", [[(0, 0, 0), (2, 0, 0)]])
bind(o, a, wrong)
check("wrong type", 2, False)
print("ORACLE PASS", kind, len(rows))
