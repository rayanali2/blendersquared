from pathlib import Path
import sys
import bpy

sys.path.insert(0, str(Path(__file__).resolve().parents[2]))
from tool_maker.runtime import compile_tool
from tool_maker.contract import EXAMPLES


def coll(name):
    c = bpy.data.collections.new(name)
    bpy.context.scene.collection.children.link(c)
    return c


a, b = coll("A"), coll("B")
for c in [a, b]:
    bpy.ops.mesh.primitive_cube_add()
    cube = bpy.context.object
    c.objects.link(cube)
cube.location.x = 1


def inspect(obj):
    m = obj.evaluated_get(bpy.context.evaluated_depsgraph_get()).data
    assert len(m.vertices) > 0
    return tuple(
        m.attributes[k].data[0].value for k in ["tm_status", "tm_steps", "tm_mask"]
    )


o = compile_tool(EXAMPLES[0], a, b)
FAIL = (1, 6, 63)
PASS = (0, 5, 47)
REVIEW = (2, 5, 47)
assert inspect(o) == FAIL
cube.location.x = 3
assert inspect(o) == PASS
cube.location.x = 0
assert inspect(o) == REVIEW
cube.scale = (0.3, 0.3, 0.3)
assert inspect(o) == FAIL


def bind(obj, key, value):
    mod = obj.modifiers[0]
    mod[mod.node_group.interface.items_tree[key].identifier] = value
    obj.update_tag()


bind(o, "Monitor", False)
assert inspect(o) == FAIL
assert len(o.evaluated_get(bpy.context.evaluated_depsgraph_get()).data.vertices) > 50
bind(o, "Metres per unit", 0.0)
assert inspect(o) == REVIEW
for key, default in [("Metres per unit", 1.0), ("Tolerance m", 0.01)]:
    for invalid in [float("nan"), float("inf"), -1.0]:
        bind(o, key, invalid)
        assert inspect(o) == REVIEW
    bind(o, key, default)
bind(o, "B", None)
assert inspect(o) == REVIEW
bind(o, "B", b)
assert inspect(o) == FAIL
c, d = coll("sites"), coll("tips")
m = bpy.data.meshes.new("site")
m.from_pydata([(0, 0, 0)], [], [])
site = bpy.data.objects.new("site", m)
c.objects.link(site)
u = bpy.data.curves.new("rail", "CURVE")
u.dimensions = "3D"
s = u.splines.new("POLY")
s.points.add(1)
s.points[0].co = (0, 0, 0, 1)
s.points[1].co = (3, 0, 0, 1)
rail = bpy.data.objects.new("rail", u)
d.objects.link(rail)
r = compile_tool(EXAMPLES[1], c, d)
assert inspect(r) == PASS
rail.location.x = 2
assert inspect(r) == FAIL
rail.location.x = 0
s.use_cyclic_u = True
assert inspect(r) == REVIEW
s.use_cyclic_u = False
s.points[1].co = (0.08, 0, 0, 1)
assert inspect(r) == REVIEW
s.points[1].co = (3, 0, 0, 1)
assert inspect(r) == PASS
s.points.add(1)
s.points[2].co = (4, 0, 0, 1)
assert inspect(r) == PASS
rail.location.x = -3
assert inspect(r) == FAIL  # Interior control points cannot cover a required tip.
rail.location.x = 0
s.type = "BEZIER"
assert inspect(r) == REVIEW
s.type = "POLY"
assert inspect(r) == PASS
bind(r, "B", b)
assert inspect(r) == REVIEW
bind(r, "B", d)
assert inspect(r) == PASS
for i in range(8):
    b.objects.link(cube.copy())
assert inspect(o) == REVIEW
for other in list(b.objects):
    if other != cube:
        bpy.data.objects.remove(other, do_unlink=True)
assert inspect(o) == FAIL
try:
    compile_tool(EXAMPLES[0] | dict(code=["load"] * 4), a, b)
except ValueError:
    pass
else:
    raise AssertionError("invalid bytecode accepted")
plain = compile_tool(
    EXAMPLES[0] | dict(code=EXAMPLES[0]["code"][:3] + ["report"]), a, b
)
bind(plain, "Monitor", False)
assert inspect(plain) == (1, 4, 15)
assert (
    len(plain.evaluated_get(bpy.context.evaluated_depsgraph_get()).data.vertices) == 2
)
bpy.data.objects.remove(plain, do_unlink=True)
print("Native dispatch and spatial kernels PASS")
if "--" in sys.argv:
    target = Path(sys.argv[sys.argv.index("--") + 1])
    assert not target.exists()
    o.name = "Clearance"
    r.name = "Coverage"
    cube.name = "Obstacle"
    bpy.ops.wm.save_as_mainfile(filepath=str(target))
