"""Exercise the actual Blender modifier. No simulator or tool invocation here.

Each step copies a newly evaluated mesh back to a temporary carrier. The tool/UI
tests are separate because applying a modifier cannot prove native tool support.
"""
import math
from pathlib import Path
import sys

import bpy
from mathutils import Matrix, Vector

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
from src.nodes import CFG

TOL = 1e-5


class Harness:
    def __init__(self, tree):
        data = bpy.data.meshes.new("temporary carrier")
        self.obj = bpy.data.objects.new("engine fixture", data)
        bpy.context.scene.collection.objects.link(self.obj)
        self.mod = self.obj.modifiers.new("run one transition", "NODES")
        self.mod.node_group = tree
        self.args = {s.name:s.identifier for s in tree.interface.items_tree
                     if s.item_type == "SOCKET" and s.in_out == "INPUT"}

    def step(self, command, ident=0):
        self.mod[self.args["Command"]] = command
        self.mod[self.args["ID"]] = ident
        self.obj.update_tag()
        dg = bpy.context.evaluated_depsgraph_get()
        mesh = bpy.data.meshes.new_from_object(self.obj.evaluated_get(dg),
                                                preserve_all_data_layers=True, depsgraph=dg)
        old = self.obj.data
        self.obj.data = mesh
        if old.users == 0:
            bpy.data.meshes.remove(old)
        return mesh

    def close(self):
        m = self.obj.data
        bpy.data.objects.remove(self.obj, do_unlink=True)
        if m.users == 0:
            bpy.data.meshes.remove(m)


def attr(mesh, name):
    return [v.value for v in mesh.attributes["b2_" + name].data]


def state(mesh):
    kinds = attr(mesh, "kind")
    assert kinds.count(1) == 1 and kinds.count(0) == len(kinds)-1, kinds
    s = kinds.index(1)
    return {name:attr(mesh, name)[s] for name in
            ("active", "axis", "count", "next", "yaw", "pitch", "distance")}


def vertices(mesh, owner):
    return [v.co.copy() for v, k in zip(mesh.vertices, attr(mesh,"object")) if k == owner]


def selected(mesh):
    if not mesh.polygons:return []
    return [p for p,k in zip(mesh.polygons, attr(mesh,"selected")) if k == 1]


def topology(mesh):
    return len(mesh.vertices)-1, len(mesh.edges), len(mesh.polygons)


def check(mesh):
    st = state(mesh)
    ids = attr(mesh, "object")
    assert ids.count(0) == 1 and ids[attr(mesh,"kind").index(1)] == 0
    assert len(set(ids)) == st["count"] + 1 and st["active"] in ids, (ids, st)
    assert all(0 <= i < st["next"] for i in ids)
    assert 0 <= st["count"] <= CFG["max_objects"]
    assert len(ids) - 1 <= CFG["max_vertices"] and len(mesh.polygons) <= CFG["max_faces"]
    assert all(math.isfinite(c) for v in mesh.vertices for c in v.co)
    for p in mesh.polygons:
        owners = {ids[i] for i in p.vertices}
        assert len(owners) == 1 and 0 not in owners, owners
    if mesh.polygons:
        assert set(attr(mesh, "selected")) <= {0,1} and len(selected(mesh)) <= 1
        for p in selected(mesh):
            assert ids[p.vertices[0]] == st["active"]
    return st


def same(actual, expected):
    assert len(actual) == len(expected)
    assert all((a-b).length < TOL for a,b in zip(actual, expected)), (actual, expected)


def exercise(h):
    result = {}
    def passed(key, msg):
        result[key] = msg
        print("PASS", key, msg)

    def step(*args):
        mesh = h.step(*args)
        check(mesh)
        return mesh

    m = step(1)
    init = state(m)
    assert init["active"] == init["count"] == 1 and init["next"] == 2
    assert all(abs(init[k]-CFG[k]) < TOL for k in ("yaw", "pitch", "distance"))
    assert topology(m) == (8,12,6) and all(len(p.vertices)==4 for p in m.polygons)
    original = vertices(m,1)
    assert all(abs(abs(c)-1) < TOL for v in original for c in v)
    passed("T01", "Reset from empty mesh gives 8 V / 12 E / 6 quads, plus one metadata point.")

    step(2)
    m = step(2)
    assert topology(m)==(24,36,18) and state(m)["active"]==3
    assert {k:attr(m,"object").count(k) for k in (1,2,3)}=={1:8,2:8,3:8}
    same(vertices(m,1), original)
    passed("T02", "Added cubes 2 and 3. ID 1 coordinates unchanged.")

    m = step(3,2)
    assert state(m)["active"] == 2 and not selected(m)
    before, other, st = vertices(m,2), vertices(m,3), state(m)
    m = step(5)
    same(vertices(m,2), [v+Vector((0.5,0,0)) for v in before])
    same(vertices(m,1), original)
    same(vertices(m,3), other)
    assert state(m)==st
    passed("T03", "Selected ID 2 translates by +0.5 X. Other vertices and metadata unchanged.")

    before = vertices(m,2)
    pivot = sum(before, Vector())/len(before)
    rotation = Matrix.Rotation(math.radians(15),3,"Z")
    m = step(6)
    same(vertices(m,2), [pivot+rotation @ (v-pivot) for v in before])
    same(vertices(m,3), other)
    passed("T04", "15 degree Z turn around nonzero mean pivot matches matrix oracle within 1e-5.")

    before = vertices(m,2)
    m = step(7)
    same(vertices(m,2), [pivot+(v-pivot)*1.2 for v in before])
    same(vertices(m,1), original)
    same(vertices(m,3), other)
    m = step(18)
    same(vertices(m,2), before)
    passed("T05", "Pivot scale by 1.2 and inverse scale agree with vector oracle. Other IDs fixed.")

    ids = attr(m,"object")
    target = next(p.index for p in m.polygons if ids[p.vertices[0]]==3)
    for cmd, ident in [(4,target),(4,-1),(4,999),(3,0),(3,9)]:
        m = step(cmd,ident)
        assert state(m)["active"]==3 and [p.index for p in selected(m)]==[target]
    passed("T06", "Current global face index selects its owner. Invalid face and object IDs are inert.")

    step(1)
    m = step(4,2)
    for i in range(2):
        p, = selected(m)
        center, normal = p.center.copy(), p.normal.copy()
        m = step(8)
        assert topology(m) == (12+4*i,20+8*i,10+4*i), topology(m)
        assert all(len(f.vertices)==4 for f in m.polygons)
        top, = selected(m)
        assert (top.center-center-normal*0.6).length<TOL
        assert (top.normal-normal).length<TOL
        if i==0:
            passed("T07", "Single face region extruded +0.6 normal. 12 V / 20 E / 10 quads.")
    before = vertices(m,1)
    pivot = sum(before, Vector())/len(before)
    m = step(6)
    same(vertices(m,1), [pivot+rotation @ (v-pivot) for v in before])
    passed("T08", "Second extrusion retains top selection and owner. 16 V / 28 E / 14 quads rotate about their mean.")

    step(1)
    m = step(9)
    assert topology(m) == (26,48,24) and not selected(m), topology(m)
    assert all(len(p.vertices)==4 for p in m.polygons)
    passed("T09", "One all-edge subdivision gives 26 V / 48 E / 24 quads.")

    before = vertices(m,1)
    step(2)
    m = step(10)
    assert topology(m)==(26,48,24) and state(m)["active"]==0
    same(vertices(m,1), before)
    step(3,1)
    m = step(10)
    assert topology(m)==(0,0,0) and state(m)["count"]==0
    for cmd in (5,6,7,8,9,10):
        m = step(cmd)
        assert topology(m)==(0,0,0) and state(m)["count"]==0
    m = step(2)
    assert state(m)["active"]==3
    passed("T10", "Delete keeps subdivided neighbor. Last delete leaves sentinel. Add after empty uses fresh ID.")

    for cmd in (11,12,15,5,7,9,2,1):
        m = step(cmd)
    assert state(m)==init and topology(m)==(8,12,6)
    same(vertices(m,1), original)
    passed("T11", "Reset restores camera, initial geometry, ID allocator, count and active selection.")

    for cmd in (0,5,17,11,13,15,16,12,14,8):
        m = step(cmd)
    same(vertices(m,1),original)
    assert all(abs(state(m)[key]-init[key])<TOL for key in init)
    assert topology(m)==(8,12,6)
    for cmd, angle, n in ((15,80,10),(16,-80,20)):
        for _ in range(n):
            m = step(cmd)
        assert abs(state(m)["pitch"]-math.radians(angle))<TOL
    for _ in range(30):
        m = step(12)
    assert state(m)["distance"]==4
    for _ in range(30):
        m = step(14)
    assert state(m)["distance"]==24
    for _ in range(7):
        m = step(9)
    assert topology(m)==(1538,3072,1536), topology(m)
    step(1)
    for _ in range(CFG["max_objects"]+2):
        m = step(2)
    assert state(m)["count"]==CFG["max_objects"] and state(m)["next"]==CFG["max_objects"]+1
    passed("T18", "No-face extrude inert. Zoom bounded 4–24, subdivision stops at 1538 vertices, object cap enforced.")

    step(1)
    m = step(20)
    sphere = vertices(m,2)
    assert len(sphere)==42 and topology(m)==(50,132,86)
    assert all(abs((p-Vector((2.4,0,0))).length-1)<TOL for p in sphere)
    ids = attr(m,"object")
    step(4,next(p.index for p in m.polygons if ids[p.vertices[0]]==2))
    m = step(8)
    assert topology(m)==(53,138,89)
    same(vertices(m,1), original)
    shape = vertices(m,2)
    m = step(19)
    assert state(m)["active"]==3 and not selected(m)
    same(vertices(m,2), shape)
    same(vertices(m,3), [p+Vector((2.4,0,0)) for p in shape])
    m = step(9)
    same(vertices(m,1), original)
    same(vertices(m,2), shape)
    assert len(vertices(m,3)) == 45+126+83
    step(10)
    m = step(19)
    assert state(m)["count"]==2 and state(m)["active"]==0
    step(1)
    for _ in range(4):
        m = step(9)
    m = step(19)
    assert state(m)["count"]==1 and state(m)["next"]==2 and topology(m)==(1538,3072,1536)
    print("PASS extra: Icosphere, triangle extrusion, arbitrary duplicate, isolated subdivision and rollback")
    return result


def run(tree):
    h = Harness(tree)
    try:
        return exercise(h)
    finally:
        h.close()


def stress(tree, n=1000, seed=32127):
    """Optional seeded long run. Check identity and unaffected points at every step."""
    import random
    rng = random.Random(seed)
    h = Harness(tree)
    try:
        mesh = h.step(1)
        # Favor topology and selection while still covering every non-reset command.
        population = list(range(2,21)) + [9,8,8,8,4,4,4,10,10,3,3,10]
        peak = 0
        for _ in range(n):
            cmd = rng.choice(population)
            ids = attr(mesh,"object")
            ident = rng.choice(ids) if cmd==3 else rng.randrange(max(1,len(mesh.polygons)))
            active = state(mesh)["active"]
            old = {k:vertices(mesh,k) for k in set(ids)-{0,active}}
            mesh = h.step(cmd,ident)
            for k, coords in old.items():
                same(coords,vertices(mesh,k))
            check(mesh)
            peak = max(peak, topology(mesh)[0])
        print(f"PASS stress: {n} transitions, seed {seed}, peak {peak} model vertices.")
    finally:
        h.close()


if __name__ == "__main__":
    from src import commands
    tree = commands.build()
    run(tree)
    if "--stress" in sys.argv:
        stress(tree)
