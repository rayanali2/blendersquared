"""Run the saved panel services or compile them headlessly, then verify physical fits.

The coordinate oracle transforms the original input vertices mathematically. It
does not ask Blender for evaluated bounds or read any service dimensions.
"""

import bpy
import math
from pathlib import Path
import sys
from itertools import product
from time import perf_counter
from statistics import median

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))
from cpu import G
import fit

ROUTES = {2: (7,), 3: (7, 8, 9), 5: (7, 8)}
BASE = (
    [(0.0, 0.0, 0.0), (1.4, 0.0, 0.0), (0.0, 0.83, 0.0), (0.16, 0.24, 1.1)],
    [[0, 2, 1], [0, 1, 3], [1, 2, 3], [2, 0, 3]],
)
DEFAULT = ((0.0, 0.0, 0.0), (1.0, 1.0, 1.0), 0.0)


def prism(n):
    vertices = [
        (math.cos(i * math.tau / n), 0.78 * math.sin(i * math.tau / n), z)
        for z in (-0.7, 0.55)
        for i in range(n)
    ]
    faces = [[i, (i + 1) % n, (i + 1) % n + n, i + n] for i in range(n)]
    return vertices, faces


def new(name):
    obj = bpy.data.objects.new(name, bpy.data.meshes.new(name))
    bpy.context.scene.collection.objects.link(obj)
    return obj


def load(scope, shape):
    mesh = bpy.data.meshes.new("Scope mesh")
    mesh.from_pydata(shape[0], shape[2] if len(shape) > 2 else [], shape[1])
    mesh.update()
    old, scope.data = scope.data, mesh
    bpy.data.meshes.remove(old)
    scope.update_tag()


def test_wrapper(scope):
    pins = dict(
        Geometry="GEOMETRY",
        Gap="FLOAT",
        Intent="INT",
        Damage="INT",
        Op1="INT",
        Op2="INT",
        Op3="INT",
        Op4="INT",
    )
    g = G("Panel tests", pins, {"Geometry": "GEOMETRY"})
    geo, gap, intent, damage = (g.i[k] for k in ("Geometry", "Gap", "Intent", "Damage"))
    target = g.node(
        "GeometryNodeObjectInfo",
        {"Object": scope, "As Instance": False},
        transform_space="RELATIVE",
    ).outputs["Geometry"]
    args = dict(Scope=target, Clearance=gap)
    for i in range(1, 5):
        geo = g.call("AG Panels", dict(Geometry=geo, Opcode=g.i[f"Op{i}"], **args)).outputs[0]

    # Corrupt only the candidate, never the target or installed groups.
    def candidate(kind, changed):
        return g.switch("GEOMETRY", g.eq(damage, kind), geo, changed)

    geo = candidate(
        1,
        g.node(
            "GeometryNodeSetPosition",
            {"Geometry": geo, "Selection": g.eq(g.index, 0), "Offset": (0.02, 0.0, 0.0)},
        ).outputs[0],
    )
    geo = candidate(2, g.store(geo, "ag_part", 1))
    geo = candidate(3, g.node("GeometryNodeFlipFaces", {"Mesh": geo}).outputs[0])
    geo = candidate(
        4,
        g.node(
            "GeometryNodeSetPosition",
            {"Geometry": geo, "Selection": g.eq(g.attr("ag_part"), 2), "Offset": (0.01, 0.0, 0.0)},
        ).outputs[0],
    )
    geo = candidate(
        5,
        g.node(
            "GeometryNodeSetPosition",
            {"Geometry": geo, "Selection": g.eq(g.attr("ag_part"), 4), "Offset": (0.0, 0.0, 0.03)},
        ).outputs[0],
    )
    ver_args = dict(
        args, Clearance=g.switch("FLOAT", g.eq(damage, 6), gap, g.math("ADD", gap, 0.02))
    )
    moved = g.node(
        "GeometryNodeTransform", {"Geometry": target, "Translation": (0.2, 0.0, 0.0)}
    ).outputs[0]
    ver_args["Scope"] = g.switch("GEOMETRY", g.eq(damage, 7), target, moved)
    fits = g.call("AG Fit Check", dict(Geometry=geo, Intent=intent, **ver_args)).outputs["Pass"]
    valid = g.call("AG Fit Limits", args).outputs["Valid"]
    record = g.store(g.store(g.store(g.line(1), "row", 1), "fits", fits), "valid", valid)
    return g.finish(dict(Geometry=g.join(record, geo)))


def expected(shape, transform, gap):
    (dx, dy, dz), (sx, sy, sz), angle = transform
    c, s = math.cos(angle), math.sin(angle)
    coords = [
        (x * sx * c - y * sy * s + dx, x * sx * s + y * sy * c + dy, z * sz + dz)
        for x, y, z in shape[0]
    ]
    x, y, z = zip(*coords)
    left, right = min(x) - gap, max(x) + gap
    back, front = min(y) - gap, max(y) + gap
    floor = min(z)
    rim = floor + max(0.12, min(0.8, 0.35 * (max(z) - floor)))
    return {
        1: ((left - 0.1, right + 0.1), (back - 0.1, front + 0.1), (floor - 0.1, floor)),
        2: ((left - 0.1, left), (back - 0.1, front + 0.1), (floor, rim)),
        3: ((right, right + 0.1), (back - 0.1, front + 0.1), (floor, rim)),
        4: ((left, right), (back - 0.1, back), (floor, rim)),
        5: ((left, right), (front, front + 0.1), (floor, rim)),
    }


class Harness:
    def __init__(self):
        self.scope = new("Scope")
        self.obj = new("Observer")
        self.mod = self.obj.modifiers.new("Actual services", "NODES")
        self.mod.node_group = test_wrapper(self.scope)
        self.address = {
            s.name: s.identifier
            for s in self.mod.node_group.interface.items_tree
            if s.in_out == "INPUT"
        }
        self.n = 0

    def evaluate(self, transform, gap, intent, ops, damage=0):
        self.scope.location, self.scope.scale, angle = transform
        self.scope.rotation_euler = (0.0, 0.0, angle)
        self.scope.update_tag()
        params = dict(Intent=intent, Gap=float(gap), Damage=damage)
        for i, op in enumerate([*ops] + [0] * (4 - len(ops)), 1):
            params[f"Op{i}"] = op
        for key, value in params.items():
            self.mod[self.address[key]] = value
        self.obj.update_tag()
        t = perf_counter()
        mesh = self.obj.evaluated_get(bpy.context.evaluated_depsgraph_get()).data
        (row,) = [i for i, k in enumerate(mesh.attributes["row"].data) if k.value]
        passed = bool(mesh.attributes["fits"].data[row].value)
        valid = bool(mesh.attributes["valid"].data[row].value)
        self.ms = (perf_counter() - t) * 1000
        return mesh, row, valid, passed

    def check(
        self,
        label,
        shape=BASE,
        transform=DEFAULT,
        gap=0.1,
        intent=3,
        ops=None,
        damage=0,
        valid=True,
        passed=True,
        verbose=True,
    ):
        ops = ROUTES.get(intent, (7,)) if ops is None else ops
        load(self.scope, shape)
        mesh, row, allowed, actual = self.evaluate(transform, gap, intent, ops, damage)
        assert (allowed, actual) == (valid, passed), (label, allowed, actual)
        if valid and passed:
            parts = mesh.attributes["ag_part"]
            assert parts.domain == "POINT" and parts.data_type == "INT"
            tags = [item.value for item in parts.data]
            n = {2: 1, 5: 3, 3: 5}[intent]
            assert tags[row] == 0 and len(tags) == 8 * n + 1
            assert len(mesh.edges) == 12 * n and len(mesh.polygons) == 6 * n
            for polygon in mesh.polygons:
                assert len(polygon.vertices) == 4
                assert len({tags[i] for i in polygon.vertices}) == 1
            oracle = expected(shape, transform, gap)
            for tag in range(1, n + 1):
                points = [tuple(v.co) for v in mesh.vertices if tags[v.index] == tag]
                assert len(points) == 8
                for corner in product(*oracle[tag]):
                    assert sum(math.dist(corner, p) < 2e-5 for p in points) == 1, (
                        label,
                        tag,
                        corner,
                        points,
                    )
        if not valid:
            assert len(mesh.vertices) == 1 and len(mesh.polygons) == 0
        assert len(self.scope.data.vertices) == len(shape[0]) and len(
            self.scope.data.polygons
        ) == len(shape[1])
        assert all(math.dist(v.co, shape[0][v.index]) < 1e-5 for v in self.scope.data.vertices)
        self.n += 1
        if verbose:
            print(
                "PASS",
                label,
                "intent",
                intent,
                "gap",
                gap,
                "valid",
                int(valid),
                "verified",
                int(actual),
                "V/F",
                len(mesh.vertices) - 1,
                len(mesh.polygons),
                flush=True,
            )


def run():
    print("Blender", bpy.app.version_string, bpy.app.build_hash.decode())
    if bpy.data.filepath:
        assert "AG Panels" in bpy.data.node_groups and "AG Fit Check" in bpy.data.node_groups
        print("Checking saved groups", Path(bpy.data.filepath).name)
    else:
        print("Checking fresh build")
        fit.build()
    h = Harness()
    for intent in ROUTES:
        h.check("tetrahedron", intent=intent)
        h.check(
            "moved-and-rotated",
            transform=((2.4, -3.0, 1.5), (1.3, 1.7, 0.9), 0.67),
            gap=0.075,
            intent=intent,
        )
        h.check(
            "heptagon",
            shape=prism(7),
            transform=((-3.0, 1.0, -1.0), (0.4, 1.1, 3.5), -0.92),
            gap=0.5,
            intent=intent,
        )
        h.check(
            "thin-nine-sided",
            shape=prism(9),
            transform=((0.1, 0.5, 0.0), (2.0, 0.8, 0.08), 0.45),
            gap=0.01,
            intent=intent,
        )
    h.check("reverse-pairs", ops=(7, 9, 8))
    h.check("workpiece-limit", ops=(7, 8, 9, 8))
    h.check("non-panel-opcodes", ops=(2, 7, 6, 999), intent=2)
    for label, gap in (
        ("low-clearance", 0.009),
        ("high-clearance", 0.501),
        ("negative-clearance", -0.1),
    ):
        h.check(label, gap=gap, valid=False, passed=False)
    for label, shape in (
        ("empty", ([], [])),
        ("no-faces", ([(0.0, 0.0, 0.0), (1.0, 1.0, 1.0)], [], [(0, 1)])),
        ("flat", ([(0, 0, 0), (1, 0, 0), (0, 1, 0)], [[0, 1, 2]])),
        ("loose", ([*BASE[0], (1.0, 1.0, 1.0)], BASE[1])),
        ("over-budget", prism(2050)),
    ):
        h.check(label, shape=shape, valid=False, passed=False)
    h.check(
        "out-of-domain",
        transform=((30.0, 0.0, 0.0), (1.0, 1.0, 1.0), 0.0),
        valid=False,
        passed=False,
    )
    h.check(
        "too-small", transform=((0.0, 0.0, 0.0), (1.0, 1.0, 0.04), 0.0), valid=False, passed=False
    )
    for label, operations in (
        ("empty-output", ()),
        ("missing-ends", (7, 8)),
        ("missing-base", (8, 9)),
        ("duplicate-pair", (7, 8, 8)),
        ("duplicated-base", (7, 7)),
    ):
        h.check(label, ops=operations, passed=False)
    h.check("wrong-intent", intent=7, passed=False)
    for i, label in enumerate(
        (
            "moved-corner",
            "wrong-tags",
            "inverted-faces",
            "rail-clearance",
            "floating-end",
            "stale-clearance",
            "stale-scope",
        ),
        1,
    ):
        h.check(label, damage=i, passed=False)
    print("PASS", h.n, "independent geometry and refusal checks")
    times = []
    load(h.scope, prism(7))
    for i in range(25):
        transform = ((2.0 + i * 0.05, 1.0, -1.0), (1.0, 1.0, 1.0), 0.0)
        mesh, row, valid, passed = h.evaluate(transform, 0.1, 3, ROUTES[3])
        assert (
            valid
            and passed
            and abs(
                min(v.co.x for v in mesh.vertices if v.index != row)
                - (2.0 + i * 0.05 + math.cos(6 * math.pi / 7) - 0.2)
            )
            < 2e-5
        )
        if i >= 5:
            times.append(h.ms)
    print("Tray with transformed Object Info, dispatch and validation. 5 warmups, 20 trials.")
    print(
        "Median/p95 ms",
        round(median(times), 3),
        round(sorted(times)[18], 3),
        "series",
        [round(t, 3) for t in times],
    )


if __name__ == "__main__":
    run()
