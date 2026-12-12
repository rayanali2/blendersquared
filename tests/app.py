"""Exercise the actual application groups headlessly with auto-run disabled.

Run against the built .blend. Copying a depsgraph result to the next test
fixture is a test harness convenience. GUI persistence is tested separately.
"""
import sys
from pathlib import Path
from tempfile import TemporaryDirectory
from time import perf_counter

import bpy

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
from app import PERSIST, WORDS, EMIT

TOL = 1e-5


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


def model(mesh):
    tags = attr(mesh, "b2_kind")
    assert tags.count(1) == 1 and tags.count(0) == len(tags)-1
    assert all(owner == 1-tag for owner, tag in zip(attr(mesh, "b2_object"), tags))
    sentinel = tags.index(1)
    for key, value in (("b2_active", 1), ("b2_count", 1), ("b2_next", 2)):
        assert attr(mesh, key)[sentinel] == value
    return [tuple(v.co) for v, tag in zip(mesh.vertices, tags) if tag == 0]


def geometry(mesh):
    return (model(mesh), [tuple(e.vertices) for e in mesh.edges],
            [tuple(p.vertices) for p in mesh.polygons],
            {a.name: tuple(d.value for d in a.data)
             for a in mesh.attributes if a.name.startswith("b2_")})


def counts(mesh):
    return len(model(mesh)), len(mesh.edges), len(mesh.polygons)


def bounds(mesh):
    return tuple(max(axis)-min(axis) for axis in zip(*model(mesh)))


def close(a, b):
    assert all(abs(x-y) < TOL for x, y in zip(a, b)), (a,b)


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
        out = bpy.data.meshes.new_from_object(obj.evaluated_get(dg),
                                              preserve_all_data_layers=True, depsgraph=dg)
        self.ms = 1e3*(perf_counter()-start)
        old = obj.data
        obj.data = out
        mod.node_group = None
        if not old.users:
            bpy.data.meshes.remove(old)
        return out

    def step(self, command):
        return self.evaluate("BC Command", Command=command)

    def parse(self, words):
        args = {k: 0 for k in WORDS}
        args.update(Status=1, Count=4, Steps=100, T0=1, T1=2, T2=4, T3=6)
        args.update(words)
        return self.evaluate("BC Parse and Install", **args)

    def close(self):
        mesh = self.obj.data
        bpy.data.objects.remove(self.obj, do_unlink=True)
        bpy.data.meshes.remove(mesh)


def prompts(h):
    import json
    import machine
    weights = json.loads((Path(__file__).resolve().parents[1]/"weights.json").read_text())
    m = h.step(5)
    assert counts(m) == (8,12,6) and record(m)["bc_action"] == 4
    for prompt in (1, 4, 2, 3):
        p, a = divmod(prompt-1, 2)
        previous = record(m)
        shape = geometry(m)
        m = h.step(prompt)
        assert geometry(m) == shape
        assert record(m) == dict(previous, bc_p=p, bc_a=a)
        m = h.step(5)
        boot_ms = h.ms
        state = record(m)
        tokens = [state[f"bc_t{i}"] for i in range(4)]
        assert state["bc_status"] == 1 and state["bc_error"] == 0 and state["bc_count"] == 4
        assert tokens == [1, 2+p, 4+a, 6], (prompt, state)
        assert (state["bc_shape"],state["bc_action"]) == (tokens[1],tokens[2])
        assert all(state[f"bc_op{i}"] == EMIT for i in range(4))
        steps = [state[f"bc_step{i}"] for i in range(4)]
        reference = machine.run(machine.FIRMWARE, weights, p, a)
        emitted = [tuple(state[f"bc_{key}{i}"] for key in ("t","pc","r","step"))
                   for i in range(4)]
        assert reference["output"] == emitted and state["bc_steps"] == reference["steps"]
        assert 0 < steps[0] < steps[1] < steps[2] < steps[3] <= state["bc_steps"]
        assert counts(m) == ((8,12,6),(42,120,80))[p]
        sizes = [counts(m)]
        spans = [bounds(m)]
        times = []
        for i in range(2):
            m = h.step(6)
            times.append(round(h.ms,3))
            assert record(m) == state
            sizes.append(counts(m))
            spans.append(bounds(m))
            if a:
                expected = (((26,48,24),(98,192,96)), ((242,480,240),(962,1920,960)))
                assert sizes[-1] == expected[p][i], sizes
                close(spans[-1], spans[0])
            else:
                assert sizes[-1] == sizes[0]
                close(spans[-1], [1.2*x for x in spans[-2]])
        print("PASS preset", prompt, "bytes", tokens, "emissions at", steps,
              "PC", [state[f"bc_pc{i}"] for i in range(4)],
              "score", [state[f"bc_r{i}"] for i in range(4)], "steps", state["bc_steps"],
              "counts", sizes, "spans", spans, "boot ms", round(boot_ms,3),
              "edits ms", times, flush=True)
        before = geometry(m)
        m = h.step(0)
        assert geometry(m) == before
        assert record(m) == state


def invalid(h):
    # Guard the entire previous installed application, trace and model against
    # early/late termination, wrong token classes and a failed machine.
    m = h.obj.data
    valid = record(m)
    before = geometry(m)
    bad = [({"Count": 3},3), ({"Count": 5},3), ({"Status":0},2), ({"Status":-1},2),
           ({"T0":0,"T1":0,"T2":0,"T3":0},4)]
    for i, allowed in enumerate(({1}, {2,3}, {4,5}, {6})):
        for token in range(-1, 8):
            if token not in allowed:
                bad.append(({f"T{i}": token},4))
    for words, err in bad:
        m = h.parse(words)
        assert record(m) == dict(valid, bc_error=err), words
        assert geometry(m) == before
    print("PASS",len(bad),"malformed programs, only the diagnostic changed")
    for key, value in (("bc_p", 2), ("bc_a", -1)):
        for field in ("bc_p","bc_a"):
            for row in m.attributes[field].data:
                row.value = value if field == key else valid[field]
        m.update()
        m = h.step(5)
        assert record(m) == dict(valid, bc_error=1, **{key:value})
        assert geometry(m) == before
    print("PASS unsupported primitive and action preserve model, app and trace")

    # Counterfactual: install Sphere/Subdivide even though pending is Cube/Grow.
    h.step(1)
    m = h.parse({"T1":3, "T2":5})
    installed = record(m)
    assert (installed["bc_p"],installed["bc_a"],installed["bc_error"]) == (0,0,0)
    assert (installed["bc_shape"],installed["bc_action"]) == (3,5)
    assert counts(m) == (42,120,80)
    m = h.step(6)
    assert counts(m) == (242,480,240)
    for _ in range(3):
        m = h.step(6)
        assert counts(m) == (962,1920,960) and record(m) == installed
    print("PASS tokens override pending choices and subdivision guard refuses over-budget edits")


def persistence(h):
    h.step(1)
    h.step(5)
    m = h.step(6)
    attrs, shape = record(m), geometry(m)
    with TemporaryDirectory() as scratch:
        dst = str(Path(scratch)/"restore.blend")
        bpy.ops.wm.save_as_mainfile(filepath=dst, copy=True)
        bpy.ops.wm.open_mainfile(filepath=dst, use_scripts=False)
        assert record(h.obj.data) == attrs and geometry(h.obj.data) == shape
        m = h.step(6)
        assert record(m) == attrs and counts(m) == (8,12,6)
        close(bounds(m), (2.88,)*3)
    print("PASS headless save/reopen and second Grow", bounds(m))


def causality(h):
    """Change only ROM weights in this disposable Blender session, then restore."""
    import json
    import cpu
    import machine

    rom = bpy.data.node_groups["BC Program ROM"]
    columns = {int(n.label.split()[-1]):n for n in rom.nodes
               if n.label.startswith("Weight column ")}
    assert set(columns) == set(range(7))
    cells = {(i,j):columns[j].inputs[i+1] for i in range(7) for j in range(7)}
    original = json.loads((Path(__file__).resolve().parents[1]/"weights.json").read_text())
    assert all(socket.default_value == original[i][j] for (i,j),socket in cells.items())

    # Test-only debug tap observes all 28 unmasked scores on the same CPU and ROM.
    g = cpu.G("Test ROM trace", {}, {"Geometry":"GEOMETRY"})
    out = g.call("BC CPU", {"ROM":g.call(rom).outputs[0], "Gas":machine.GAS,
                            "P":0, "A":0, "Debug":True}).outputs
    trace = g.store(out["Trace"], "total", out["Steps"])
    probe = g.finish({"Geometry":trace})
    probe.use_fake_user = False

    def observe(label, weights):
        for (i,j), socket in cells.items():
            socket.default_value = weights[i][j]
        rom.update_tag()
        mesh = cpu.evalmesh(probe)
        steps = attr(mesh,"total")[0]
        ops, scores = attr(mesh,"op")[:steps], attr(mesh,"R9")
        logits = [scores[i] for i,op in enumerate(ops) if op==machine.OPS.index("DOT")]
        tokens = [t for t in attr(mesh,"emit")[:steps] if t>=0]
        expected = machine.run(machine.FIRMWARE, weights)
        assert len(logits)==28 and logits==expected["logits"]
        assert tokens == [row[0] for row in expected["output"]]
        bpy.data.meshes.remove(mesh)
        print(label, "Cube/Grow native bytes", tokens, "action logits", logits[14:21],
              "steps", steps, flush=True)
        return tokens, logits

    try:
        h.step(1)
        h.step(5)
        m = h.step(6)
        stable, shape = record(m), geometry(m)
        baseline, scores = observe("Trained", original)
        assert baseline == [1,2,4,6]
        perturbed = [row[:] for row in original]
        assert original[4][6] == -2
        perturbed[4][6] = 2
        changed, logits = observe("W[4][6] = +2", perturbed)
        assert changed == [1,2,6,6] and scores[18] == 2 and logits[18] == -2
        m = h.step(5)
        assert record(m) == dict(stable, bc_error=4) and geometry(m) == shape

        # With the same changed weight, Subdivide now ties Grow. The lower
        # token wins and a valid but different binding must actually run.
        h.step(2)
        m = h.step(5)
        assert record(m)["bc_a"] == 1 and record(m)["bc_action"] == 4
        m = h.step(6)
        close(bounds(m), (2.4,)*3)
        assert counts(m) == (8,12,6)
        print("PASS perturbed Cube/Subdivide installed Grow on a 2:2 tie, extent", bounds(m))
        m = h.step(1)
        stable, shape = record(m), geometry(m)
        zero, logits = observe("All weights zero", [[0]*7 for _ in range(7)])
        assert zero == [0]*4 and logits == [0]*28
        m = h.step(5)
        assert record(m) == dict(stable, bc_error=4) and geometry(m) == shape
    finally:
        for (i,j), socket in cells.items():
            socket.default_value = original[i][j]
        rom.update_tag()
        bpy.data.node_groups.remove(probe)
    m = h.step(5)
    assert record(m)["bc_error"] == 0 and record(m)["bc_action"] == 4
    close(bounds(m), (2,)*3)
    print("PASS invalid boots rolled back, trained weights restored")


def benchmark(h):
    """Time a fresh Boot and its first edit for rotating prompt choices."""
    from statistics import median
    from math import ceil
    samples = {"Boot": [], "Edit": []}
    for i in range(24):
        h.step(1+i%4)
        m = h.step(5)
        p, a = divmod(i%4, 2)
        state = record(m)
        assert (state["bc_shape"],state["bc_action"]) == (2+p, 4+a)
        assert state["bc_error"] == 0
        if i >= 4:
            samples["Boot"].append(h.ms)
        shape = counts(m)
        size = bounds(m)
        m = h.step(6)
        if i >= 4:
            samples["Edit"].append(h.ms)
        if a:
            assert counts(m)[0] > shape[0]
        else:
            close(bounds(m),[x*1.2 for x in size])
    print("Headless dependency graph + mesh copy. No UI, setup or redraw.")
    for key, values in samples.items():
        p95 = sorted(values)[ceil(.95*len(values))-1]
        print(key, "4 warmups, 20 trials. Median / p95 ms",
              round(median(values),3), round(p95,3),
              "series", [round(v,3) for v in values], flush=True)


def run():
    print("Blender", bpy.app.version_string, bpy.app.build_hash.decode(),
          "file", Path(bpy.data.filepath).name, flush=True)
    h = Harness()
    try:
        prompts(h)
        invalid(h)
        causality(h)
        if "--benchmark" in sys.argv:
            benchmark(h)
        persistence(h)
    finally:
        h.close()


if __name__ == "__main__":
    run()
