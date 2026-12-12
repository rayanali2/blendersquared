"""Headless verification using the saved app's actual Geometry Nodes groups.

The harness copies evaluated output into a disposable carrier after each step.
GUI tool invocation is covered separately. Bytecode mutation tests start from
a live Boot and edit only the input sockets of the standalone parser.
"""

from math import ceil
from pathlib import Path
from statistics import median
import sys
from tempfile import TemporaryDirectory
from time import perf_counter

import bpy

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
from app import CAMERA, LENGTH, PERSIST, PROMPTS, WORDS

TOL = 2e-5


def attr(mesh, name):
    field = mesh.attributes[name]
    assert field.domain == "POINT" and field.data_type == "INT"
    return [v.value for v in field.data]


def record(mesh):
    values = {}
    for key in PERSIST:
        row = attr(mesh, key)
        assert len(set(row)) == 1, (key, set(row))
        values[key] = row[0]
    return values


def program(mesh):
    return {key: attr(mesh, "bc_" + key.lower())[0] for key in WORDS}


def installed(mesh):
    state = record(mesh)
    assert state["bc_count"] == LENGTH and state["bc_status"] == 1
    assert state["bc_error"] == 0 and state["bc_steps"] > 0
    t = [state[f"bc_t{i}"] for i in range(LENGTH)]
    assert t[0] == 1 and t[-1] == 10
    for start, opcode, label in ((1, 2, "shape"), (7, 7, "action")):
        assert t[start] == t[start + 3] == opcode
        entries = dict((t[i + 1], t[i + 2]) for i in (start, start + 3))
        assert set(entries) == {3, 4}
        assert all(entries[i + 3] == state[f"bc_{label}{i}"] for i in range(2))
    return tuple(state["bc_" + k] for k in ("shape0", "shape1", "action0", "action1"))


def part(mesh, target):
    """Return positions and local topology of one object, independent of island order."""
    ids = attr(mesh, "b2_object")
    indices = {v.index: i for i, v in enumerate(v for v in mesh.vertices if ids[v.index] == target)}
    points = [tuple(mesh.vertices[k].co) for k in indices]

    def local(items):
        rows = []
        for item in items:
            owners = {ids[i] for i in item.vertices}
            assert len(owners) == 1 and 0 not in owners
            if target in owners:
                rows.append(tuple(indices[i] for i in item.vertices))
        return rows

    return points, local(mesh.edges), local(mesh.polygons)


def counts(mesh, target):
    return tuple(map(len, part(mesh, target)))


def bounds(mesh, target):
    xyz = list(zip(*part(mesh, target)[0]))
    return tuple(max(axis) - min(axis) for axis in xyz)


def close(a, b):
    assert len(a) == len(b) and all(abs(x - y) < TOL for x, y in zip(a, b)), (a, b)


def check(mesh):
    tags = attr(mesh, "b2_kind")
    ids = attr(mesh, "b2_object")
    assert tags.count(1) == ids.count(0) == 1 and set(ids) == {0, 3, 4}
    s = tags.index(1)
    assert tags.count(0) == len(tags) - 1 and ids[s] == 0
    assert attr(mesh, "b2_active")[s] in (3, 4)
    assert attr(mesh, "b2_count")[s] == 2 and attr(mesh, "b2_next")[s] == 5
    for key, value in CAMERA.items():
        assert abs(mesh.attributes["b2_" + key.lower()].data[s].value - value) < TOL
    for target, x in ((3, -1.6), (4, 1.6)):
        points = part(mesh, target)[0]
        close([(max(axis) + min(axis)) / 2 for axis in zip(*points)], (x, 0, 0))


def geometry(mesh):
    return (
        [tuple(v.co) for v in mesh.vertices],
        [tuple(e.vertices) for e in mesh.edges],
        [tuple(p.vertices) for p in mesh.polygons],
        {
            a.name: tuple(d.value for d in a.data)
            for a in mesh.attributes
            if a.name.startswith("b2_")
        },
    )


class Harness:
    def __init__(self):
        obj = bpy.data.objects.new("Application test", bpy.data.meshes.new("Empty"))
        bpy.context.scene.collection.objects.link(obj)
        self.name = obj.name
        obj.modifiers.new("Transition", "NODES")

    @property
    def obj(self):
        return bpy.data.objects[self.name]

    def evaluate(self, group, **params):
        obj = self.obj
        mod = obj.modifiers["Transition"]
        mod.node_group = bpy.data.node_groups[group]
        for key, value in params.items():
            mod[mod.node_group.interface.items_tree[key].identifier] = value
        obj.update_tag()
        start = perf_counter()
        dg = bpy.context.evaluated_depsgraph_get()
        out = bpy.data.meshes.new_from_object(
            obj.evaluated_get(dg), preserve_all_data_layers=True, depsgraph=dg
        )
        self.ms = 1e3 * (perf_counter() - start)
        old = obj.data
        obj.data = out
        mod.node_group = None
        if not old.users:
            bpy.data.meshes.remove(old)
        return out

    def step(self, command):
        return self.evaluate("BC Command", Command=command)

    def parse(self, words):
        return self.evaluate("BC Parse and Install", **words)

    def close(self):
        mesh = self.obj.data
        bpy.data.objects.remove(self.obj, do_unlink=True)
        bpy.data.meshes.remove(mesh)


def edit(h, i):
    target, other = 3 + i, 4 - i
    m = h.obj.data
    state, untouched = record(m), part(m, other)
    size = bounds(m, target)
    v, e, f = counts(m, target)
    m = h.step(6 + i)
    check(m)
    assert attr(m, "b2_active")[attr(m, "b2_kind").index(1)] == target
    assert state == record(m)
    assert untouched == part(m, other)
    if state[f"bc_action{i}"] == 8:
        assert counts(m, target) == (v, e, f)
        close(bounds(m, target), [1.2 * d for d in size])
    else:
        assert state[f"bc_action{i}"] == 9
        assert counts(m, target) == (v + e + f, 4 * e, 2 * e)
        close(bounds(m, target), size)
    return m


def summary(mesh):
    return {k: (counts(mesh, k), tuple(round(v, 5) for v in bounds(mesh, k))) for k in (3, 4)}


def prompts(h):
    m = h.step(5)
    assert installed(m) == PROMPTS[0] and record(m)["bc_prompt"] == 0
    print("PASS empty carrier boot", summary(m), flush=True)
    for i, factors in enumerate(PROMPTS):
        previous, before = record(m), geometry(m)
        m = h.step(i + 1)
        assert geometry(m) == before and record(m) == dict(previous, bc_prompt=i)
        m = h.step(5)
        check(m)
        assert installed(m) == factors, record(m)
        for k, shape in enumerate(factors[:2]):
            assert counts(m, 3 + k) == {5: (8, 12, 6), 6: (42, 120, 80)}[shape]
            close(bounds(m, 3 + k), {5: (2, 2, 2), 6: (1.902116, 2, 2)}[shape])
        state = record(m)
        print(
            "PASS prompt",
            i + 1,
            factors,
            "bytes",
            [state[f"bc_t{k}"] for k in range(LENGTH)],
            "steps",
            state["bc_steps"],
            "boot ms",
            round(h.ms, 3),
            summary(m),
            flush=True,
        )
        for slot in (0, 1, 0, 1):
            m = edit(h, slot)
            print("  control", chr(65 + slot), "ms", round(h.ms, 3), summary(m))
        before = geometry(m)
        m = h.step(0)
        assert geometry(m) == before and state == record(m)
    print("PASS 16 edits target the bound ID and preserve the other object's geometry")


def malformed(h):
    # Start from the actual pending and installed state, including previous edits.
    m = h.obj.data
    valid, words, before = record(m), program(m), geometry(m)
    bad = [({"Count": n}, 3) for n in (0, LENGTH - 1, LENGTH + 1)]
    bad.extend(({"Status": n}, 2) for n in (0, 2, -1))
    for k in range(LENGTH):
        key = f"T{k}"
        # Every other ID is a duplicate, since both object slots must be filled.
        allowed = {words[key]}
        if k in (3, 6):
            allowed = {5, 6}
        elif k in (9, 12):
            allowed = {8, 9}
        bad.extend(({key: v}, 4) for v in range(-1, 12) if v not in allowed)
    for change, error in bad:
        m = h.parse({**words, **change})
        assert record(m) == dict(valid, bc_error=error), change
        assert geometry(m) == before, change
    print(
        "PASS",
        len(bad),
        "malformed programs including duplicate IDs, extra bytes and incomplete output",
    )
    for prompt in (-1, 4):
        for row in m.attributes["bc_prompt"].data:
            row.value = prompt
        m.update()
        m = h.step(5)
        assert record(m) == dict(valid, bc_error=1, bc_prompt=prompt)
        assert geometry(m) == before
    print("PASS unsupported profiles change only the diagnostic on Boot")


def rebindings(h):
    h.step(1)
    m = h.step(5)
    live = program(m)
    expected = installed(m)
    for reverse_creates, reverse_binds in ((True, False), (False, True), (True, True)):
        changed = live.copy()
        for reverse, start in ((reverse_creates, 1), (reverse_binds, 7)):
            if reverse:
                for k in range(3):
                    a, b = f"T{start+k}", f"T{start+k+3}"
                    changed[a], changed[b] = changed[b], changed[a]
        m = h.parse(changed)
        assert installed(m) == expected and program(m) == changed
        edit(h, 1)
        edit(h, 0)
    # Exchange only the binding targets. The controls must follow the IDs.
    m = h.parse(dict(live, T8=live["T11"], T11=live["T8"]))
    assert installed(m) == (*expected[:2], expected[3], expected[2])
    m = edit(h, 0)
    m = edit(h, 1)
    print("PASS independently reordered records and swapped binding targets", summary(m))
    # Keep a different pending prompt throughout an edit to prove isolation.
    h.step(4)
    edit(h, 0)
    print("PASS pending prompt did not change either installed binding")
    # Drive the subdividable cube up to the modelling engine's vertex guard.
    for _ in range(2):
        edit(h, 0)
    before = geometry(h.obj.data)
    m = h.step(6)
    assert geometry(m) == before and counts(m, 3) == (1538, 3072, 1536)
    print("PASS subdivision guard rejects an over-budget mesh", summary(m))


def interventions(h):
    """Modify only the in-memory head of the actual graph, then restore it."""
    from app import FIELDS
    from src.nodes import Graph

    head = bpy.data.node_groups["BC Linear HEAD"]
    sockets = {n.label: n.inputs[1] for n in head.nodes if n.label.startswith("head[")}
    assert len(sockets) == 11 * 12 and all(not socket.is_linked for socket in sockets.values())
    original = {k: socket.default_value for k, socket in sockets.items()}

    # The parser intentionally hides invalid output. Use a separate, disposable
    # probe of the exact same firmware to inspect what the decoder emitted.
    g = Graph("Inspect failed stream", {}, {"Geometry": "GEOMETRY"})
    out = g.call("BC Firmware", dict(zip(FIELDS, PROMPTS[0]))).outputs
    geo = g.node("GeometryNodeMeshLine", {"Count": 1}).outputs[0]
    for key in WORDS:
        geo = g.store(geo, key, out[key])
    probe = g.finish({"Geometry": geo})
    probe.use_fake_user = False
    h.step(1)
    m = h.step(5)
    base = installed(m)
    baseline = program(m)
    try:
        for i in range(12):
            for a, b in ((8, 9), (9, 8)):
                sockets[f"head[{a},{i}]"].default_value = original[f"head[{b},{i}]"]
        head.update_tag()
        m = h.step(5)
        changed = installed(m)
        assert changed == (*base[:2], base[3], base[2])
        assert record(m)["bc_prompt"] == 0
        assert {key for key, value in program(m).items() if baseline[key] != value} == {"T9", "T12"}
        edit(h, 0)
        m = edit(h, 1)
        print(
            "PASS swapping head rows 8/9 reverses both actions on the same prompt",
            base,
            "->",
            changed,
            summary(m),
            flush=True,
        )

        state, model = record(m), geometry(m)
        for socket in sockets.values():
            socket.default_value = 0.0
        head.update_tag()
        tap = Harness()
        try:
            sample = tap.evaluate(probe.name)
            assert attr(sample, "Count") == [LENGTH] and attr(sample, "Status") == [1]
            tokens = [attr(sample, f"T{i}")[0] for i in range(LENGTH)]
            assert tokens == [0] * LENGTH
        finally:
            tap.close()
        m = h.step(5)
        assert record(m) == dict(state, bc_error=4) and geometry(m) == model
        print("PASS zeroed head emitted", tokens, "and Boot rejected without changing either model")
    finally:
        for key, socket in sockets.items():
            socket.default_value = original[key]
        head.update_tag()
        bpy.data.node_groups.remove(probe)
    m = h.step(5)
    assert installed(m) == base and program(m) == baseline
    print("PASS restored head reproduces original bytecode")


def persistence(h):
    h.step(1)
    h.step(5)
    m = edit(h, 0)
    m = edit(h, 1)
    attrs, shape = record(m), geometry(m)
    with TemporaryDirectory() as scratch:
        dst = str(Path(scratch) / "restore.blend")
        bpy.ops.wm.save_as_mainfile(filepath=dst, copy=True)
        bpy.ops.wm.open_mainfile(filepath=dst, use_scripts=False)
        assert record(h.obj.data) == attrs and geometry(h.obj.data) == shape
        edit(h, 0)
        m = edit(h, 1)
    print("PASS saved edited carrier reopened and both controls still work", summary(m))


def benchmark(h):
    samples = {"Boot": [], "Edit": []}
    for i in range(24):
        h.step(1 + i % 4)
        m = h.step(5)
        assert installed(m) == PROMPTS[i % 4]
        if i >= 4:
            samples["Boot"].append(h.ms)
        edit(h, (i // 4) % 2)
        if i >= 4:
            samples["Edit"].append(h.ms)
    print("Headless dependency graph + mesh copy. Excludes setup, UI and redraw.")
    for key, values in samples.items():
        p95 = sorted(values)[ceil(0.95 * len(values)) - 1]
        print(
            key,
            "4 warmups, 20 trials. Median / p95 ms",
            round(median(values), 3),
            round(p95, 3),
            "series",
            [round(v, 3) for v in values],
            flush=True,
        )


def run():
    print(
        "Blender",
        bpy.app.version_string,
        bpy.app.build_hash.decode(),
        "file",
        Path(bpy.data.filepath).name,
    )
    h = Harness()
    try:
        prompts(h)
        malformed(h)
        rebindings(h)
        interventions(h)
        if "--benchmark" in sys.argv:
            benchmark(h)
        persistence(h)
    finally:
        h.close()


if __name__ == "__main__":
    run()
