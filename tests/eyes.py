"""Compare live GN mesh observations to independent topology and distance oracles.

Run under stock Blender with --factory-startup -Y --offline-mode.
The reference knows no asset-specific failure category. Its inputs are vertices,
faces and edges, and it uses no Blender query or acceleration primitives.
"""

from collections import Counter
from copy import deepcopy
import json
from math import cos, dist, sin, isclose
from pathlib import Path
import random
import statistics
import struct
import sys
from time import perf_counter_ns

import bpy

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))
import eyes
import fixtures
from src.nodes import Graph

FIX = json.loads((ROOT / "fixtures.json").read_text())
OLD, FIXED = FIX["old"], FIX["fixed"]
EMPTY = dict(vertices=[], faces=[])
IDENTITY = (0.0, (0.0, 0.0, 0.0), 1.0)


def float32(x):
    return struct.unpack("f", struct.pack("f", x))[0]


def positions(data, transform):
    angle, (x, y, z), scale = transform
    c, s = cos(angle), sin(angle)
    return [
        (x + scale * (c * u - s * v), y + scale * (s * u + c * v), z + scale * w)
        for u, v, w in data["vertices"]
    ]


def topology(data, points):
    def edge(a, b):
        return (min(a, b), max(a, b))

    counts = Counter(edge(u, v) for f in data["faces"] for u, v in zip(f, f[1:] + f[:1]))
    for u, v in data.get("edges", []):
        counts[edge(u, v)] += 0
    neighbors = {i: set() for i in range(len(points))}
    for u, v in counts:
        neighbors[u].add(v)
        neighbors[v].add(u)
    islands = 0
    while neighbors:
        islands += 1
        todo = {next(iter(neighbors))}
        while todo:
            todo.update(neighbors.pop(todo.pop(), set()))
    summary = dict(
        V=len(points),
        E=len(counts),
        F=len(data["faces"]),
        Islands=islands,
        Boundary=sum(n == 1 for n in counts.values()),
        Branch=sum(n > 2 for n in counts.values()),
        Min=tuple(map(min, zip(*points))) if points else (0.0,) * 3,
        Max=tuple(map(max, zip(*points))) if points else (0.0,) * 3,
    )
    supported = (
        0 < len(points) <= 4096
        and bool(data["faces"])
        and all(counts.values())
        and len({i for f in data["faces"] for i in f}) == len(points)
        and all(abs(axis) <= 30 for point in points for axis in point)
    )
    return summary, supported


def separate(points):
    # Sweep in X to avoid quadratic work on the 4096-vertex limit case.
    ordered = sorted(points)
    threshold = float32(0.0001)
    for i, p in enumerate(ordered):
        for j in range(i + 1, len(ordered)):
            q = ordered[j]
            if q[0] - p[0] >= threshold:
                break
            if dist(p, q) < threshold:
                return False
    return bool(points)


def reference(a, b, ta, tb):
    src, ref = positions(a, ta), positions(b, tb)
    summary, ok = topology(a, src)
    _, ref_ok = topology(b, ref)
    valid = ok and ref_ok and separate(ref)
    unique = ok and separate(src)
    if valid and set(src) != set(ref):
        forward = [min(dist(p, q) for q in ref) for p in src]
        reverse = [min(dist(q, p) for p in src) for q in ref]
        delta = max(forward + reverse)
        labels = [int(d > float32(0.001)) for d in forward]
    else:
        delta = 0.0
        labels = [0] * len(src)
    hits = [p for p, flag in zip(src, labels) if flag]
    site = tuple(statistics.fmean(axis) for axis in zip(*hits)) if hits else (0.0,) * 3
    return (
        dict(
            **summary, Delta=delta, Site=site, Hits=len(hits), Valid=int(valid), Unique=int(unique)
        ),
        labels,
    )


def mesh_object(name):
    obj = bpy.data.objects.new(name, bpy.data.meshes.new(name))
    bpy.context.scene.collection.objects.link(obj)
    return obj


def load(obj, data, transform):
    m = bpy.data.meshes.new("Input")
    m.from_pydata(data["vertices"], data.get("edges", []), data["faces"])
    m.update()
    tag = m.attributes.new("original", "INT", "POINT")
    if m.vertices:
        tag.data.foreach_set("value", list(range(1, len(m.vertices) + 1)))
    old, obj.data = obj.data, m
    bpy.data.meshes.remove(old)
    angle, offset, scale = transform
    obj.location = offset
    obj.rotation_euler = (0.0, 0.0, angle)
    obj.scale = (scale,) * 3
    obj.update_tag()


def wrapper(a, b, mode):
    # Probe the real mesh inputs through Object Info in the modifier's coordinate
    # frame. Store scalar outputs on one extra point so empty cases are readable.
    g = Graph("Probe " + mode, {}, eyes.MESH)

    def info(obj):
        return g.node(
            "GeometryNodeObjectInfo",
            {"Object": obj, "As Instance": False},
            transform_space="RELATIVE",
        ).outputs["Geometry"]

    src = info(a)
    row = g.node("GeometryNodeMeshLine", {"Count": 1}).outputs[0]
    row = g.store(row, "probe", 1)

    def export(geo, n, fields):
        for key, typ in fields.items():
            if typ != "GEOMETRY":
                field_type = {"BOOLEAN": "INT", "VECTOR": "FLOAT_VECTOR"}.get(typ, typ)
                geo = g.store(geo, "obs_" + key, n.outputs[key], field_type)
        return geo

    if mode != "Scan":
        row = export(row, g.call("AG Summary", {"Geometry": src}), eyes.SUMMARY)
    if mode != "Summary":
        n = g.call("AG Scan", {"Geometry": src, "Target": info(b)})
        row = export(row, n, eyes.SCAN)
        row = g.join(row, n.outputs["Marked"])
    return g.finish({"Geometry": row})


class Probe:
    def __init__(self):
        self.a, self.b, self.probe = map(mesh_object, ("Source", "Target", "Observation probe"))
        self.mod = self.probe.modifiers.new("Measurements", "NODES")
        self.mod.node_group = wrapper(self.a, self.b, "All")
        self.total = 0

    def evaluate(self):
        self.probe.update_tag()
        dg = bpy.context.evaluated_depsgraph_get()
        return self.probe.evaluated_get(dg).data

    def test(self, name, a, b, ta=IDENTITY, tb=IDENTITY):
        load(self.a, a, ta)
        load(self.b, b, tb)
        expected, flags = reference(a, b, ta, tb)
        mesh = self.evaluate()
        assert len(mesh.vertices) == 1 + len(flags)
        attrs = mesh.attributes
        (probe,) = [i for i, x in enumerate(attrs["probe"].data) if x.value]
        seen = {}
        for key, value in expected.items():
            field = attrs["obs_" + key].data[probe]
            if isinstance(value, tuple):
                got = tuple(field.vector)
                ok = dist(value, got) < 1e-5
            elif isinstance(value, float):
                got = field.value
                ok = isclose(value, got, abs_tol=1e-5)
            else:
                got = field.value
                ok = value == got
            assert ok, (name, key, value, got)
            seen[key] = got
        if flags:
            hit = attrs["ag_hit"]
            assert (hit.domain, hit.data_type) == ("POINT", "INT")
            indices = [i for i in range(len(mesh.vertices)) if i != probe]
            assert [attrs["original"].data[i].value for i in indices] == list(
                range(1, len(flags) + 1)
            )
            assert [hit.data[i].value for i in indices] == flags, name
            assert all(
                dist(mesh.vertices[i].co, p) < 1e-5 for i, p in zip(indices, positions(a, ta))
            )
            assert len(mesh.polygons) == len(a["faces"])
        self.total += 1
        print("PASS", name, " ".join(f"{k}={v}" for k, v in seen.items()), flush=True)
        return seen


def joined(a, b):
    return dict(
        vertices=a["vertices"] + b["vertices"],
        faces=a["faces"] + [[i + len(a["vertices"]) for i in f] for f in b["faces"]],
    )


def reordered(a):
    indices = list(range(len(a["vertices"])))
    random.Random(9917).shuffle(indices)
    return dict(
        vertices=[a["vertices"][i] for i in indices],
        faces=[[indices.index(i) for i in f] for f in a["faces"][::-1]],
    )


def grid(nx, ny):
    return dict(
        vertices=[(i * 0.05, j * 0.05, 0.0) for j in range(ny) for i in range(nx)],
        faces=[
            [u, u + 1, u + nx + 1, u + nx]
            for j in range(ny - 1)
            for u in range(j * nx, (j + 1) * nx - 1)
        ],
    )


def cases(p):
    test = p.test
    for i in range(5):
        test("shipped-scope-" + str(i + 1), *fixtures.pair(i))
    loose, dst = fixtures.pair(3)
    loose["vertices"][-4:] = [dst["vertices"][i] for i in dst["faces"][0]]
    restored = test("detached-face-after-snapping", loose, dst)
    assert restored["Delta"] == 0 and not restored["Unique"]
    test("clean", FIXED, FIXED)
    test("historical", OLD, FIXED)
    test("reorder-source", reordered(OLD), FIXED)
    test("reorder-target", OLD, reordered(FIXED))
    test("reorder-equal", reordered(FIXED), FIXED)
    test("swapped", FIXED, OLD)
    for name, t in [
        ("rotation+translation", (0.77, (2.0, 3.0, 4.0), 1.0)),
        ("small-units", (0.4, (0.7, 0.0, 0.0), 0.02)),
        ("below-tolerance", (0.4, (0.7, 0.0, 0.0), 0.01)),
        ("large-units", (-0.91, (5.0, 2.0, -3.0), 10.0)),
    ]:
        test(name, OLD, FIXED, t, t)
    test("independent-frames", OLD, FIXED, (0.67, (0.5, -0.3, 0.1), 1.0))
    remote = dict(vertices=[(5, 1, 0), (5, 2, 0), (6, 1, 0)], faces=[[0, 1, 2]])
    test("unrelated-open-boundary", joined(OLD, remote), joined(FIXED, remote))
    # Same forward vertices, different target. Only the reverse scan can detect this.
    test("target-only-component", FIXED, joined(FIXED, remote))
    gap = dict(
        vertices=[
            (-1, -1, 0),
            (-0.15, -1, 0),
            (-0.15, 1, 0),
            (-1, 1, 0),
            (0.15, -1, 0),
            (1, -1, 0),
            (1, 1, 0),
            (0.15, 1, 0),
        ],
        faces=[[0, 1, 2, 3], [4, 5, 6, 7]],
    )
    sheet = dict(
        vertices=[(-1, -1, 0), (0, -1, 0), (0, 1, 0), (-1, 1, 0), (1, -1, 0), (1, 1, 0)],
        faces=[[0, 1, 2, 3], [1, 4, 5, 2]],
    )
    test("synthetic-gap", gap, sheet)
    shifted = deepcopy(gap)
    shifted["vertices"] = [(x + 0.35 if abs(x) < 0.9 else x, y, z) for x, y, z in gap["vertices"]]
    test("relocated-seam", shifted, sheet)
    test("overlap-target", FIXED, joined(FIXED, FIXED))
    test("overlap-source", joined(FIXED, FIXED), FIXED)
    for amount in (0.00005, 0.0001, 0.00015):
        near = deepcopy(FIXED)
        for i in (1, 4):
            near["vertices"][i][0] = 0.0
        for i in (7, 10):
            near["vertices"][i][0] = float32(amount)
        test("target-separation-" + str(amount), FIXED, near)
    for amount in (0.00099, 0.001, 0.00100005, 0.00101):
        change = deepcopy(FIXED)
        change["vertices"][0][2] = float32(amount)
        test("hit-threshold-" + str(amount), change, FIXED)
    test("empty-source", EMPTY, FIXED)
    test("empty-target", FIXED, EMPTY)
    test("empty-both", EMPTY, EMPTY)
    test("no-faces", dict(vertices=[(0, 0, 0), (1, 1, 1)], edges=[[0, 1]], faces=[]), FIXED)
    test("loose-edge", dict(FIXED, edges=[[0, 6]]), FIXED)
    test("loose-target-edge", OLD, dict(FIXED, edges=[[0, 6]]))
    test("loose-vertex", dict(FIXED, vertices=FIXED["vertices"] + [(0, 0, 3)]), FIXED)
    for x in (29.0, 29.01, -29.01):
        test("coordinate-" + str(x), OLD, FIXED, (0.0, (x, 0.0, 0.0), 1.0))
    limit = grid(64, 64)
    test("vertex-limit", limit, limit)
    test("too-many-vertices", grid(65, 64), limit)
    test("too-many-target-vertices", limit, grid(65, 64))
    print("PASS", p.total, "cases, input geometry and per-vertex flags preserved")


def benchmark(p):
    """Force and verify independent requests to each observation service."""
    for mode in ("Summary", "Scan"):
        p.mod.node_group = wrapper(p.a, p.b, mode)
        cap = grid(64, 64)
        for label, a, b in (("historical", OLD, FIXED), ("4096 points", cap, cap)):
            load(p.a, a, IDENTITY)
            load(p.b, b, IDENTITY)
            elapsed = []
            for i in range(25):
                dz = 0.02 if i % 2 else 0.0
                p.a.location.z = dz
                p.a.update_tag()
                start = perf_counter_ns()
                mesh = p.evaluate()
                k = 0 if mesh.attributes["probe"].data[0].value else len(mesh.vertices) - 1
                if mode == "Summary":
                    x = mesh.attributes["obs_Min"].data[k].vector.z
                    expected = dz
                else:
                    x = mesh.attributes["obs_Delta"].data[k].value
                    expected = (0.09**2 + dz**2) ** 0.5 if a is OLD else dz
                ms = (perf_counter_ns() - start) / 1e6
                assert isclose(x, expected, abs_tol=1e-5), (mode, x, expected)
                if i >= 5:
                    elapsed.append(ms)
            print(
                "BENCH",
                mode,
                label,
                "5 warmups, 20 trials, median / p95 ms",
                round(statistics.median(elapsed), 3),
                round(sorted(elapsed)[18], 3),
                "series",
                [round(ms, 3) for ms in elapsed],
                flush=True,
            )


def run():
    print("Blender", bpy.app.version_string, bpy.app.build_hash.decode(), flush=True)
    if "AG Scan" not in bpy.data.node_groups:
        eyes.build()
    p = Probe()
    cases(p)
    benchmark(p)


if __name__ == "__main__":
    run()
