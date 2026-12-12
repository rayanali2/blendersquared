"""Independent checks against final Blender data. Run in disposable background Blender only."""

import sys, os, time, json, math
from pathlib import Path
import bpy

root = Path(__file__).resolve().parents[1]
sys.path[:0] = [str(root), str(root / "tests")]
from workflows import CASES, LAYOUTS
from full_cases import snapshot, bounds, faces
from extension.bridge import Session
from extension.planner import Planner
import fixtures, studio

# Explicit offline mode executes only checked synthetic programs. It cannot
# supply live planner results, and never enters the extension package.
offline = os.getenv("B2_OFFLINE") == "1"
if offline:
    programs = json.loads((root / "tests" / "programs.json").read_text())


def run(key, text, layout, expected):
    bpy.ops.wm.read_factory_settings(use_empty=True)
    C = bpy.context
    if layout.startswith("tube"):
        objs = [
            fixtures.object_of(n, d, C.scene.collection)
            for n, d in zip(("Fault", "Master"), fixtures.pair(int(layout[-1])))
        ]
    else:
        objs = [
            studio.example(C.scene.collection, n, p, d, loose=layout == "mess" and n == "Cedar")
            for n, p, d in LAYOUTS[layout]
        ]
    sentinel = studio.example(C.scene.collection, "Protected", (9, 9, 9), (1, 1, 1))
    for o in objs + [sentinel]:
        o.hide_set(False)
        o.select_set(o != sentinel)
        o.data.materials.append(bpy.data.materials.new(o.name + " paint"))
        uv = o.data.uv_layers.new(name="Atlas")
        for i, u in enumerate(uv.data):
            u.uv = (i / 100, 0.3)
    C.view_layer.objects.active = objs[0]
    C.view_layer.update()

    def snap():
        return {
            o.name: (
                snapshot(o),
                [m.name if m else None for m in o.data.materials],
                [[tuple(v.uv) for v in uv.data] for uv in o.data.uv_layers],
            )
            for o in C.scene.objects
        }

    before = snap()
    start = time.monotonic()
    s = Session(C)
    s.request = text
    if not offline:
        p = Planner(text, [], s.observe(), port=int(os.environ.get("B2_PORT", "8088")))
    else:
        s.bind(programs[key]["plan"])
    status = "budget"
    records = []
    try:
        for i in range(12):
            c = programs[key]["calls"][i][0] if offline else p.next()
            if not offline and not i and hasattr(p, "proposal"):
                s.bind(p.proposal)
            r = s.execute(c)
            records.append([c, r])
            if offline:
                if r["code"] != programs[key]["calls"][i][1]:
                    raise ValueError("Unexpected native return code")
            else:
                p.record(c, r, s.observe())
            if c["op"] == "refuse":
                status = "refuse"
                break
            if c["op"] == "accept" and r["code"] == "OK":
                status = s.apply()["code"]
                break
    except Exception as e:
        status = str(e)
    finally:
        s.discard()
    C.view_layer.update()
    after = snap()
    new = sorted(set(after) - set(before))
    preserve = True
    correct = True
    for name, (mesh, mat, uv) in before.items():
        if expected.get("match") and name == "Fault":
            correct &= (
                faces(C.scene.objects[name]) == faces(C.scene.objects["Master"])
                and len(after[name][0][0]) == 12
            )
            continue
        if name in expected.get("scale", {}):
            points = after[name][0][0]
            center = [(min(c) + max(c)) / 2 for c in zip(*mesh[0])]
            correct &= len(points) == len(mesh[0]) and all(
                math.dist([b + expected["scale"][name] * (a - b) for a, b in zip(v, center)], q)
                < 2e-5
                for v, q in zip(mesh[0], points)
            )
        elif name in expected.get("move", {}):
            delta = expected["move"][name]
            points = after[name][0][0]
            correct &= len(points) == len(mesh[0]) and all(
                math.dist([a + b for a, b in zip(v, delta)], q) < 2e-5
                for v, q in zip(mesh[0], points)
            )
        elif expected.get("clean") and name == "Cedar" and layout == "mess":
            correct &= len(after[name][0][0]) == 8 and after[name][0][1] == mesh[1]
        else:
            preserve &= after[name] == before[name]
        preserve &= after[name][1:] == (mat, uv)
    want = expected.get("new", [])
    correct &= len(want) == len(new) and all(
        len(C.scene.objects[n].data.polygons) == 6
        and all(math.dist(a, b) < 0.0001 for a, b in zip(bounds(C.scene.objects[n]), w))
        for n, w in zip(new, want)
    )
    if expected.get("join"):
        correct = (
            len(new) == 1
            and faces(C.scene.objects[new[0]]) == sorted(faces(objs[0]) + faces(objs[1]))
            and len(after[new[0]][0][0]) == 16
        )
    if expected.get("measure"):
        correct &= any(
            c["op"] == "measure" and r["code"] == "OK" and abs(r["distance"] - 3) < 1e-5
            for c, r in records
        )
    correct &= preserve
    passed = correct and status == ("refuse" if expected.get("stop") else "OK")
    return dict(
        key=key,
        request=text,
        status=status,
        passed=passed,
        preserved=preserve,
        wrong=status == "OK" and not passed,
        seconds=round(time.monotonic() - start, 2),
        profile="offline replay" if offline else "live",
        retries=None if offline else p.rejected + p.failed,
        records=records,
        trace=[] if offline else p.trace,
        attempts=[] if offline else getattr(p, "attempts", []),
        before=before,
        after=after,
    )


if not offline and os.getenv("B2_MIX"):
    from random import Random

    # Draw a composition after the implementation freeze. The oracle knows
    # the requested end state but never supplies a native program or order.
    rng = Random(int(os.environ["B2_MIX"]))
    size = rng.choice([1.25, 1.5, 2])
    n = rng.randint(11, 94)
    a, b = rng.sample(["Birch", "Larch"], 2)
    bits = [f"scale {a} by {size}", f"raise {b} by {n} cm", "remove loose vertices from Cedar"]
    rng.shuffle(bits)
    CASES = [
        (
            "draw",
            "Please " + ", ".join(bits[:2]) + " and " + bits[2] + ".",
            "mess",
            dict(clean=True, move={b: (0, 0, n / 100)}, scale={a: size}),
        ),
        (
            "combine",
            "Create a new mesh joining Cedar and Birch. Preserve both originals.",
            "blocks",
            dict(join=True),
        ),
        ("read", "Measure the distance between Birch and Cedar.", "blocks", dict(measure=True)),
    ]
if os.getenv("B2_FRESH") == "1":
    if offline or os.getenv("B2_MIX"):
        raise ValueError("Release trials require the live planner and a dedicated run")
    from release_cases import CASES, LAYOUTS

rows = []
out = root / "reports" / (os.getenv("B2_LABEL", "offline" if offline else "jobs") + ".json")
out.parent.mkdir(exist_ok=True)
for case in CASES:
    if "--" in sys.argv and case[0] not in sys.argv[sys.argv.index("--") + 1 :]:
        continue
    r = run(*case)
    rows.append(r)
    out.write_text(json.dumps(rows))
    print(
        "REPLAY" if offline else "JOB",
        r["key"],
        r["passed"],
        r["status"],
        r["retries"],
        r["seconds"],
        [(c["op"], v["code"]) for c, v in r["records"]],
        flush=True,
    )
assert rows and all(x["passed"] for x in rows)
