"""Rebind the shipping clearance graph unchanged, without importing the compiler."""

from pathlib import Path
import sys, math, json

sys.path.insert(0, str(Path(__file__).parent))
from scene import *

assert not bpy.app.online_access and not C.preferences.filepaths.use_scripts_auto_execute
o = carrier()
code = o["tm_program"]
assert json.loads(code)["code"][2] == "overlap"
mod = o.modifiers[0]
graph = mod.node_group


def status(label, expected):
    result = read(o)
    print("ACCESS", label, result, flush=True)
    assert result["status"] == expected
    assert o["tm_program"] == code and mod.node_group == graph
    assert bool(result["faces"]) == (expected == 1)


def solid_intersection(a, b):
    # Independent separating-axis test for these two transformed cuboids.
    axes = lambda ob: [ob.matrix_world.to_3x3().col[j].normalized() for j in range(3)]
    u, v = axes(a), axes(b)
    for axis in u + v + [i.cross(j) for i in u for j in v]:
        if axis.length < 1e-6:
            continue

        def limits(ob):
            values = [axis.dot(ob.matrix_world @ p.co) for p in ob.data.vertices]
            return min(values), max(values)

        l1, h1 = limits(a)
        l2, h2 = limits(b)
        if h1 <= l2 or h2 <= l1:
            return False
    return True


setport(o, "Monitor", False)
if sys.argv[-1] == "reopen":
    status("reopened", 1)
    C.scene.objects["Cart"].location.x = 5
    status("moved after reopen", 0)
else:
    # Only the disposable example file contains the original two collections.
    for key in ("A", "B"):
        old = mod[graph.interface.items_tree[key].identifier]
        setport(o, key, None)
        for item in list(old.objects):
            bpy.data.objects.remove(item, do_unlink=True)
        bpy.data.collections.remove(old)
    a, b = collection("A • Service zone"), collection("B • Equipment")
    zone = box(a, "Maintenance envelope", (2, 1, 1), (4, 2, 2))
    zone.display_type = "WIRE"
    cart = box(b, "Cart", (3.5, 1, 1), (0.2,) * 3)
    context = collection("Context • Excluded")
    panel = box(context, "Service cabinet", (2, 2.25, 1), (3.6, 0.45, 2))
    cabinet = bpy.data.materials.new("Cabinet blue")
    cabinet.diffuse_color = (0.04, 0.23, 0.42, 1)
    panel.data.materials.append(cabinet)
    bind(o, a, b)
    status("contained", 1)
    assert solid_intersection(zone, cart)
    cart.location.x = 5
    status("clear", 0)
    assert not solid_intersection(zone, cart)
    setport(o, "A", None)
    status("disconnected", 2)
    bind(o, a, b)
    zone.rotation_euler.z = math.pi / 4
    cart.location = (3.8, 2.8, 1)
    status("rotated vacant corner", 1)
    assert overlap(zone, cart, 0.01) == 1 and not solid_intersection(zone, cart)
    print("ACCESS LIMIT confirmed bounds false positive against solid oracle")
    zone.rotation_euler.z = 0
    cart.location = (3.5, 1, 1)
    setport(o, "Monitor", True)
    bpy.ops.wm.save_as_mainfile(filepath=sys.argv[-1], compress=True)
print("ACCESS PASS")
