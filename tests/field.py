"""Functional trials. Blender executes all three policies and their mesh tools.

The comparison wrappers are temporary. They are never saved into the product.
Python generates input variations and independently checks final connectivity.
"""

from collections import Counter
from copy import deepcopy
import json
import math
from pathlib import Path
import random
import sys
from time import perf_counter

import bpy

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))
import fixtures
from cpu import G

NORMAL = (0.0, (0.0, 0.0, 0.0))
MODES = ("snap-only", "rules", "learned")
ACCEPT, REFUSE, FAILED, CLEAN = 1, 2, 3, 4


def combine(a, b):
    offset = len(a["vertices"])
    return dict(
        vertices=a["vertices"] + b["vertices"],
        faces=a["faces"] + [[i + offset for i in face] for face in b["faces"]],
    )


def pentagon(branch):
    """Two five-sided hollow profiles. In training all profiles had four sides."""
    points, faces, seam = [], [], {}
    for sign in (-1, 1):
        ids = {}
        for z in (0.0, 1.6):
            for j in range(5):
                angle = j * math.tau / 5
                x = sign * (0.58 - 0.5 * math.cos(angle))
                if j == 0 and branch:
                    if z in seam:
                        ids[j, z] = seam[z]
                        continue
                    x, seam[z] = 0.0, len(points)
                ids[j, z] = len(points)
                points.append((x, 0.5 * math.sin(angle), z))
        for j in range(5):
            k = (j + 1) % 5
            faces.append([ids[j, 0.0], ids[k, 0.0], ids[k, 1.6], ids[j, 1.6]])
    return dict(vertices=points, faces=faces)


def permuted(data, seed):
    order = list(range(len(data["vertices"])))
    random.Random(seed).shuffle(order)
    return dict(
        vertices=[data["vertices"][i] for i in order],
        faces=[[order.index(i) for i in face] for face in data["faces"][::-1]],
    )


def trials():
    for i, name, status in (
        (0, "historic", ACCEPT),
        (1, "inset", ACCEPT),
        (2, "clean", CLEAN),
        (3, "detached", ACCEPT),
        (4, "overlap", REFUSE),
    ):
        yield name, *fixtures.pair(i), NORMAL, status
    s, t = fixtures.pair(0)
    yield "translated", s, t, (0.0, (2.0, -1.75, 4.0)), ACCEPT
    yield "rotated", s, t, (0.83, (0.75, 1.4, 0.1)), ACCEPT
    yield "permuted", permuted(s, 21), permuted(t, 32), NORMAL, ACCEPT
    remote = dict(vertices=[(3.0, 0.0, 1.0), (4.0, 0.0, 1.0), (3.0, 1.0, 1.0)], faces=[[0, 1, 2]])
    yield "independent-open-triangle", combine(s, remote), combine(t, remote), NORMAL, ACCEPT
    moved = deepcopy(t)
    for index in (7, 10):
        moved["vertices"][index][0] = 0.25
    yield "relocated-inset", moved, t, NORMAL, ACCEPT
    yield "pentagon-junction", pentagon(True), pentagon(False), NORMAL, ACCEPT
    loose = pentagon(False)
    for j, i in enumerate(loose["faces"][3]):
        x, y, z = loose["vertices"][i]
        loose["faces"][3][j] = len(loose["vertices"])
        loose["vertices"].append((x, y, z + 0.065))
    yield "pentagon-detached", loose, pentagon(False), NORMAL, ACCEPT
    yield "pentagon-clean", pentagon(False), pentagon(False), NORMAL, CLEAN
    far = deepcopy(t)
    far["vertices"][2][1] += 0.42
    yield "outside-snap-radius", far, t, NORMAL, REFUSE
    yield "outside-domain", s, t, (0.0, (31.0, 0.0, 0.0)), REFUSE
    # Same vertex set, wrong connectivity. Tools must not claim success.
    bad = deepcopy(t)
    bad["faces"][0][2], bad["faces"][0][3] = bad["faces"][0][3], bad["faces"][0][2]
    yield "miswired-face", bad, t, NORMAL, FAILED


def reference(data, transform):
    angle, (dx, dy, dz) = transform
    c, s = math.cos(angle), math.sin(angle)
    return [(x * c - y * s + dx, x * s + y * c + dy, z + dz) for x, y, z in data["vertices"]], data[
        "faces"
    ]


def canonical(loop):
    seq = tuple(loop)
    return min(order[i:] + order[:i] for order in (seq, seq[::-1]) for i in range(len(order)))


def equal(actual, expected):
    """Require a bijection within 1e-5 AND the same polygon cycles, ignoring winding."""
    verts, faces = actual
    ref, loops = expected
    if len(verts) != len(ref) or len(faces) != len(loops):
        return False
    mapping = []
    for point in verts:
        d, k = min((math.dist(point, q), i) for i, q in enumerate(ref))
        if d > 1e-5:
            return False
        mapping.append(k)
    return len(set(mapping)) == len(ref) and Counter(
        canonical([mapping[j] for j in f]) for f in faces
    ) == Counter(map(canonical, loops))


def baseline(g, src, dst, mode):
    """Reuse AG Tools and AG Verify. Rules have at most three mesh operations."""

    def observe(geo):
        return g.call("AG Scan", dict(Geometry=geo, Target=dst)).outputs

    def verify(geo):
        return g.call("AG Verify", dict(Geometry=geo, Target=dst)).outputs["Pass"]

    first = observe(src)
    decline = g.bool("NOT", first["Valid"])
    if mode == "rules":
        decline = g.bool("OR", decline, g.cmp("GREATER_THAN", first["Delta"], 0.25, "FLOAT"))
    preview = src
    calls = []
    for i in range(3 if mode == "rules" else 1):
        if mode == "snap-only":
            op = 3
        else:
            scan = observe(preview) if i else first
            branch = g.call("AG Summary", {"Geometry": preview}).outputs["Branch"]
            op = g.switch("INT", scan["Unique"], 4, 1)
            op = g.switch("INT", g.cmp("GREATER_THAN", scan["Delta"], 0.001, "FLOAT"), op, 3)
            op = g.switch("INT", g.cmp("GREATER_THAN", branch, 0), op, 2)
        calls.append(g.switch("INT", decline, op, 0))
        preview = g.call(
            "AG Tools", dict(Geometry=preview, Target=dst, Opcode=op, Handle=1)
        ).outputs["Geometry"]
    passed = verify(preview)
    initial = verify(src)
    status = g.switch("INT", passed, FAILED, ACCEPT)
    status = g.switch("INT", initial, status, CLEAN)
    status = g.switch("INT", decline, status, REFUSE)
    result = g.switch("GEOMETRY", g.cmp("EQUAL", status, ACCEPT), src, preview)
    return result, status, calls


def wrapper(source, target, mode):
    g = G("Field test " + mode, {}, {"Geometry": "GEOMETRY"})

    def info(obj):
        return g.node(
            "GeometryNodeObjectInfo",
            {"Object": obj, "As Instance": False},
            transform_space="RELATIVE",
        ).outputs["Geometry"]

    src, dst = info(source), info(target)
    if mode == "learned":
        out = g.call("AG Agent", dict(Geometry=src, Target=dst, Handle=1)).outputs
        result, status = out["Geometry"], out["Status"]
        calls = [out["Call" + str(i)] for i in range(1, 6)]
    else:
        result, status, calls = baseline(g, src, dst, mode)
    result = g.store(result, "probe_status", status)
    for i, code in enumerate(calls):
        result = g.store(result, "probe_call" + str(i), code)
    return g.finish(dict(Geometry=result))


def new(name):
    obj = bpy.data.objects.new(name, bpy.data.meshes.new(name))
    bpy.context.scene.collection.objects.link(obj)
    return obj


def load(obj, data, transform):
    mesh = bpy.data.meshes.new("Input")
    mesh.from_pydata(data["vertices"], [], data["faces"])
    mesh.update()
    previous, obj.data = obj.data, mesh
    bpy.data.meshes.remove(previous)
    angle, offset = transform
    obj.rotation_euler = (0, 0, angle)
    obj.location = offset
    obj.update_tag()


def evaluate(probe, tree):
    probe.modifiers[0].node_group = tree
    probe.update_tag()
    start = perf_counter()
    m = probe.evaluated_get(bpy.context.evaluated_depsgraph_get()).data
    read = lambda k: m.attributes[k].data[0].value
    status = read("probe_status")
    ms = round((perf_counter() - start) * 1e3, 3)
    assert status in (ACCEPT, REFUSE, FAILED, CLEAN), status
    calls = [read("probe_call" + str(i)) for i in range(5) if "probe_call" + str(i) in m.attributes]
    shape = ([tuple(v.co) for v in m.vertices], [tuple(f.vertices) for f in m.polygons])
    return shape, status, calls, ms


def run():
    if bpy.data.filepath:
        assert "AG Agent" in bpy.data.node_groups, "Agent absent from supplied fixture"
        assert not bpy.context.preferences.filepaths.use_scripts_auto_execute
    else:
        import eyes, sensor, operations, agent

        eyes.build()
        sensor.build()
        operations.dispatch()
        operations.verify()
        agent.loop()
    print(
        "Blender",
        bpy.app.version_string,
        bpy.app.build_hash.decode(),
        "saved file" if bpy.data.filepath else "source build",
    )
    print("Status codes: 1 verified edit, 2 refusal, 3 failed verification, 4 already clean.")
    print("Single-run times include dependency graph work and are not isolated benchmarks.")
    s, t, probe = map(new, ("Source", "Target", "Trial"))
    probe.modifiers.new("Trial", "NODES")
    trees = {mode: wrapper(s, t, mode) for mode in MODES}
    rows = []
    for label, source, target, transform, expected in trials():
        load(s, source, transform)
        load(t, target, transform)
        src, dst = reference(source, transform), reference(target, transform)
        for mode, tree in trees.items():
            actual, status, calls, ms = evaluate(probe, tree)
            original = equal(actual, src)
            matched = equal(actual, dst)
            correct = (status == expected) and (matched if expected == ACCEPT else original)
            if expected == CLEAN:
                correct = correct and matched
            rows.append(
                dict(
                    case=label,
                    mode=mode,
                    expected=expected,
                    status=status,
                    calls=calls,
                    matched=matched,
                    unchanged=original,
                    correct=correct,
                    ms=ms,
                )
            )
            print(
                label,
                mode,
                "status",
                status,
                "calls",
                calls,
                "target",
                matched,
                "original",
                original,
                "ok",
                correct,
                "ms",
                ms,
                flush=True,
            )
    for mode in MODES:
        data = [r for r in rows if r["mode"] == mode]
        repairs = [r for r in data if r["expected"] == ACCEPT]
        print(
            mode,
            sum(r["correct"] for r in data),
            "/",
            len(data),
            "overall",
            sum(r["correct"] for r in repairs),
            "/",
            len(repairs),
            "repairs",
        )
    if "--report" in sys.argv:
        (ROOT / "reports/field.json").write_text(json.dumps(rows, indent=2) + "\n")
    assert all(r["correct"] for r in rows if r["mode"] == "learned")


if __name__ == "__main__":
    run()
