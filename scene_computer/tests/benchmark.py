"""Live scoring in Blender on temporary fixtures. Keep raw responses in ignored reports/."""

import sys, time, json, os, math, itertools
from pathlib import Path
import bpy

ROOT = Path(__file__).resolve().parents[1]
sys.path[:0] = [str(ROOT), str(ROOT / "tests")]
from semantic_cases import FOCUSED, RESERVED, LAYOUTS
from extension.bridge import Session
from extension.planner import Planner
from full_cases import snapshot, bounds
import studio


def score(case):
    bpy.ops.wm.read_factory_settings(use_empty=True)
    C = bpy.context
    objs = {}
    for name, p, d in (*LAYOUTS[case.layout], ("Protected", (9, -9, 2), (1, 1, 1))):
        o = studio.example(C.scene.collection, name, p, d)
        o.hide_set(False)
        o.select_set(name != "Protected")
        objs[name] = o
    C.view_layer.objects.active = next(iter(objs.values()))
    C.view_layer.update()
    before = {n: snapshot(o) for n, o in objs.items()}
    start = time.monotonic()
    s = Session(C)
    s.request = case.text
    planner = Planner(case.text, [], s.observe(), port=int(os.getenv("B2_PORT", "8088")))
    outcome = "budget"
    try:
        for _ in range(10):
            c = planner.next()
            if not s.intent:
                s.bind(planner.proposal)
            r = s.execute(c)
            planner.record(c, r, s.observe())
            if c["op"] == "refuse":
                outcome = "refuse"
                break
            if c["op"] == "accept" and r["code"] == "OK":
                outcome = s.apply()["code"]
                break
    except Exception as exc:
        outcome = str(exc)
    finally:
        s.discard()
    C.view_layer.update()
    after = {o.name: snapshot(o) for o in C.scene.objects}
    protected = [n for n in before if not case.moved or n != case.moved[0]]
    unchanged = all(before[n] == after[n] for n in protected)
    added = [o for o in C.scene.objects if o.name not in objs]
    correct = unchanged and len(added) == len(case.created)
    if case.moved:
        name, d = case.moved
        correct &= all(
            math.dist([x + y for x, y in zip(p, d)], q) < 2e-5
            for p, q in zip(before[name][0], after[name][0], strict=True)
        )
    if case.created:
        correct &= any(
            all(
                len(o.data.vertices) == 8
                and len(o.data.polygons) == 6
                and all(math.dist(a, b) < 2e-5 for a, b in zip(bounds(o), want))
                for o, want in zip(perm, case.created)
            )
            for perm in itertools.permutations(added)
        )
    passed = correct and outcome == ("refuse" if case.stop == "refuse" else "OK")
    return dict(
        case=case.key,
        passed=passed,
        outcome=outcome,
        wrong_apply=outcome == "OK" and (not correct or case.stop == "refuse"),
        unnecessary_stop=not case.stop and outcome != "OK",
        correct_noop=passed and case.stop == "noop",
        preserved=unchanged,
        postconditions=correct,
        seconds=round(time.monotonic() - start, 2),
        calls=len(s.program),
        retries=planner.rejected + planner.failed,
        request=case.text,
        plan=s.intent.describe(s.start_obs) if s.intent else None,
        attempts=planner.attempts,
        before=before,
        after=after,
        native=s.rows,
        trace=planner.trace,
    )


name, cases = ("reserved", RESERVED) if "--reserved" in sys.argv else ("focused", FOCUSED)
if "--layout-seed" in sys.argv:
    from new_layouts import generate

    seed = int(sys.argv[sys.argv.index("--layout-seed") + 1])
    name, cases = f"layouts-{seed}", list(generate(seed))
path = ROOT / "reports" / (name + ".json")
path.parent.mkdir(exist_ok=True)
rows = []
for case in cases:
    r = score(case)
    rows.append(r)
    path.write_text(json.dumps(rows, indent=2))
    print(
        "CASE",
        case.key,
        r["passed"],
        r["outcome"],
        r["calls"],
        r["retries"],
        r["seconds"],
        flush=True,
    )
print("SCORE", sum(x["passed"] for x in rows), len(rows), flush=True)
assert all(x["passed"] and not x["wrong_apply"] for x in rows)
