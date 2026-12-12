"""Run the saved modifier on new object pairs and inspect actual face loops and bounds."""

import bpy, sys, json, math
from pathlib import Path

root = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(root))
import abi, reference

assert (
    not bpy.app.online_access
    and not bpy.context.preferences.filepaths.use_scripts_auto_execute
)
assert bpy.context.scene.name == "02   Studio"
ob = bpy.data.objects["Agent Studio"]
mod = ob.modifiers[0]
pins = {
    s.name: s.identifier
    for s in mod.node_group.interface.items_tree
    if s.in_out == "INPUT"
}
a, b = [mod[pins["Object " + name]] for name in "AB"]
results = []

# Substitute only the decoder in a disposable Blender process. Keep the interpreter,
# request parser, measurement, modifier and verifiers identical to the shipped ones.
mode = sys.argv[-1] if sys.argv[-1] in ("rules", "fixed") else "learned"
if mode != "learned":
    from cpu import G

    g = G.__new__(G)
    g.tree = bpy.data.node_groups["AG Policy"]
    g.tree.nodes.clear()
    ram = g.node("NodeGroupInput").outputs["Memory"]
    out = g.node("NodeGroupOutput")
    valid, delta, unique, phase, intent = [
        g.read(ram, "word", i) for i in (0, 2, 3, 14, 15)
    ]
    if mode == "rules":
        sides = g.sel(g.eq(intent, 2), 5, 8)
        ends = g.sel(g.eq(intent, 3), 9, 5)
        fit_action = g.sel(
            g.eq(delta, 0),
            7,
            g.sel(g.eq(delta, 1), sides, g.sel(g.eq(delta, 3), ends, 5)),
        )
        clean_action = g.sel(g.eq(delta, 0), g.sel(g.eq(unique, 1), 5, 4), 10)
    else:
        # Use one tray sequence and one weld sequence, regardless of measurements.
        fit_action = g.sel(
            g.eq(phase, 1), 7, g.sel(g.eq(phase, 7), 8, g.sel(g.eq(phase, 8), 9, 5))
        )
        clean_action = g.sel(g.eq(phase, 1), 4, 5)
    op = g.sel(g.eq(intent, 4), clean_action, fit_action)
    g.set(
        out,
        dict(
            Action=g.sel(g.eq(valid, 1), g.sel(g.eq(phase, 0), 1, op), 6),
            Status=1,
            Steps=0,
        ),
    )


def set_pin(k, v):
    mod[pins[k]] = v
    ob.update_tag()


def evaluate(view):
    set_pin("View", view)
    return ob.evaluated_get(bpy.context.evaluated_depsgraph_get()).data


def attr(m, k):
    return m.attributes[k].data[0].value


def code(m):
    return [c for k in range(1, 6) if (c := attr(m, "ag_call" + str(k)))]


def surfaces(obj):
    return sorted(
        tuple(
            sorted(
                tuple(round(c, 5) for c in obj.matrix_world @ obj.data.vertices[ix].co)
                for ix in f.vertices
            )
        )
        for f in obj.data.polygons
    )


def output_faces(mesh, owner):
    keys = mesh.attributes["ag_asset"].data
    return sorted(
        tuple(
            sorted(
                tuple(round(c, 5) for c in mesh.vertices[ix].co) for ix in f.vertices
            )
        )
        for f in mesh.polygons
        if keys[f.vertices[0]].value == owner
    )


def view(label, request, actions, status=1):
    set_pin("Request", request)
    expected = status
    if mode == "fixed" and actions and actions[0] == 1:
        is_clean = "handoff" in request or "Clean" in request
        actions = [1, 4, 5] if is_clean else [1, 7, 8, 9, 5]
        if label in (
            "unseen shelf",
            "unseen channel",
            "mixed defects",
            "opposite mix",
            "only B requires prune",
        ):
            status = 3
        if label == "both compliant":
            status = 1
    m = evaluate(2)
    assert attr(m, "ag_status") == status, (label, attr(m, "ag_status"), code(m))
    assert code(m) == actions, (label, code(m), actions)
    assert attr(m, "ag_steps") == (48 if mode == "learned" else 0) * len(actions)
    rows = []
    for i, act in enumerate(actions):
        row = [m.attributes[key].data[i].value for key in abi.FIELDS]
        vals = reference.step(abi.encode(row))["logit"]
        assert act == m.attributes["action"].data[i].value
        if mode == "learned":
            assert vals.index(max(vals)) == act
        rows.append(row)
    m = evaluate(1)
    assert attr(m, "ag_status") == status
    if status in (2, 3):
        assert len(m.vertices) == 1 and len(m.polygons) == 0
    print(
        label,
        actions,
        "status",
        status,
        "v/f",
        len(m.vertices),
        len(m.polygons),
        flush=True,
    )
    results.append(
        dict(
            case=label,
            expected_status=expected,
            correct=expected == status,
            request=request,
            actions=actions,
            observations=rows,
            status=status,
            v=len(m.vertices),
            f=len(m.polygons),
        )
    )
    return m


def extremes(points):
    return [(min(x), max(x)) for x in zip(*points)]


def fit(label, text, kind, gap):
    set_pin("Clearance", gap)
    plan = [1, 7] + ([8] if kind != 2 else []) + ([9] if kind == 3 else []) + [5]
    m = view(label, text, plan)
    if results[-1]["status"] == 3:
        return None
    limits = extremes([pt for ob in (a, b) for face in surfaces(ob) for pt in face])
    parts = 1 if kind == 2 else 3 if kind == 5 else 5
    assert len(m.vertices) == parts * 8 and len(m.polygons) == parts * 6

    def corners(k):
        vs = [
            tuple(v.co)
            for v, part in zip(m.vertices, m.attributes["ag_part"].data)
            if part.value == k
        ]
        assert len(vs) == 8
        return extremes(vs)

    base = corners(1)
    for axis in (0, 1):
        for i, sign in [(0, -1), (1, 1)]:
            assert abs(base[axis][i] - limits[axis][i] - sign * (gap + 0.1)) < 2e-5
            if parts >= 3 + 2 * axis:
                rail = corners(2 + axis * 2 + i)
                assert abs(rail[axis][1 - i] - limits[axis][i] - sign * gap) < 2e-5
                assert abs(rail[2][0] - limits[2][0]) < 2e-5
    assert abs(base[2][1] - limits[2][0]) < 2e-5
    results[-1]["bounds"] = base
    results[-1]["clearance"] = gap
    return base[0][1] - base[0][0]


def mesh(name, n, loose=0, split=False):
    pts = [
        (0.7 * math.cos(i * math.tau / n), 0.46 * math.sin(i * math.tau / n), z)
        for z in [0, 1.25]
        for i in range(n)
    ]
    faces = [[i, (i + 1) % n, n + (i + 1) % n, n + i] for i in range(n)]
    faces.append(list(reversed(range(n))))
    if split:
        pts += pts[n:]
    faces.append(list(range(len(pts) - n, len(pts))))
    pts.extend((2 + i, 0, 0.3) for i in range(loose))
    m = bpy.data.meshes.new(name)
    m.from_pydata(pts, [], faces)
    m.update()
    return m


def clean(label, expected, status=1):
    m = view(
        label, "Could you please prepare these assets for handoff?", expected, status
    )
    if results[-1]["status"] == 3:
        return m
    for ix, obj in enumerate((a, b), 1):
        assert output_faces(m, ix) == surfaces(obj), (label, ix)
    assert len(m.vertices) == len(
        set(
            (i.value, tuple(v.co))
            for i, v in zip(m.attributes["ag_asset"].data, m.vertices)
        )
    )
    assert len({v for f in m.polygons for v in f.vertices}) == len(m.vertices)
    return m


start = fit("tray", "Could you create a fitted tray around these objects?", 3, 0.12)
b.location.x += 0.8
end = fit("translated", "Fit a tray", 3, 0.12)
assert abs(end - start - 0.8) < 1e-5
b.location.x -= 0.8
clean("mixed defects", [1, 10, 4, 5])
a.data = mesh("coincident seven", 7)
b.data = mesh("shifted five", 5, split=True)
a.rotation_euler.z = 0.42
b.rotation_euler.z = -0.79
a.location = (0.45, 1.85, 0.6)
b.location = (1.56, -1.14, -0.4)
a.scale = (0.63, 0.72, 1.18)
b.scale = (1.65, 1.02, 1.38)
fit("unseen shelf", "Please build a shelf beneath my models", 2, 0.24)
fit("unseen channel", "Construct a channel for these meshes", 5, 0.17)
fit("unseen tray", "Fit the tray around the selection", 3, 0.03)
clean("only B requires weld", [1, 4, 5])
b.data = mesh("five", 5)
clean("both compliant", [1, 5], 4)
b.data = mesh("strays", 5, loose=5)
clean("only B requires prune", [1, 10, 5])
a.data = mesh("split A", 7, split=True)
clean("opposite mix", [1, 10, 4, 5])
a.location = (0, 0, 0)
b.location = (0, 0, 0)
a.scale = (1, 1, 1)
b.scale = (1, 1, 1)
a.rotation_euler.z = b.rotation_euler.z = 0
b.data = mesh("touching seven", 7)
assert len(clean("exactly overlapping owners", [1, 4, 5]).vertices) == 28
view("unsupported", "Delete everything", [], 2)
view("conflicting", "Make a shelf and a tray", [], 2)
set_pin("Object B", None)
missing = view("missing input", "Fit a tray", [], 2)
assert attr(missing, "ag_reason") == 5
set_pin("Object B", b)
b.location.x = 45
view("oversize", "Make a channel", [6], 2)
b.location.x = 1.2
# A near seam exceeds weld tolerance but fails uniqueness. The budget must abort it.
a.data = mesh("near seam", 7, split=True)
for v in list(a.data.vertices)[-7:]:
    v.co.z += 0.000075
a.data.update()
view("unweldable seam", "Clean up these meshes", [1, 4, 4, 4, 4], 3)
print(
    "PASS",
    len(results),
    "Studio jobs. Independent coordinates and polygon checks. Bad requests and budget failures blocked.",
)
score = sum(r["correct"] for r in results)
print(mode, score, "/", len(results), "expected outcomes")
assert score == (10 if mode == "fixed" else 16)
name = "jobs" if mode == "learned" else mode
(root / f"reports/studio-{name}.json").write_text(json.dumps(results, indent=1))
