"""Host-only adversarial and contextual checks. None of these tests count as inference."""

from pathlib import Path
import sys

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
from extension.proposal import compile_plan, schema
from extension.intent import Unresolved
from extension.planner import Planner


def sample(name, x):
    return dict(
        name=name,
        min=[x, 0, 0],
        max=[x + 2, 2, 2],
        center=[x + 1, 1, 1],
        dimensions=[2, 2, 2],
        loose=0,
        coincident=0,
    )


src = {1: sample("Spark", -2), 2: sample("Frost", 3)}
move = dict(op="move", target="Spark", direction="+Z", metres=0.2)
box = dict(op="box", anchor="all", shape="footprint", height=0.2, gap=0)
match = dict(op="match", target="Spark", reference="Frost")
for q, steps in [
    ("Move Spark up 20 cm", [move | {"direction": "+X"}]),
    ("Raise Spark by 20 cm", [move | {"target": "Frost"}]),
    ("Raise Spark by 20 cm", [move, box]),
    ("Move Spark up 20 cm", [move | {"metres": 2}]),
    ("Move Spark up 20 cm", [move | {"metres": float("nan")}]),
    ("Move Spark up 20 cm", [move | {"metres": True}]),
    ("Raise Spark by 20 cm", [move | {"target": "Unknown"}]),
    ("Lift it by 20 cm", [move]),
    (
        "Fix Spark using Frost as a reference",
        [dict(op="align", target="Spark", reference="Frost", direction="+Z", gap=0)],
    ),
    (
        "Move Spark above Frost by 20 cm",
        [dict(op="align", target="Spark", reference="Frost", direction="-Z", gap=0.2)],
    ),
    ("Bevel Spark by 20 cm", [box]),
    ("Add a 20 cm cube", [box | {"operator": "eval"}]),
    ("Measure the selection", [dict(op="unknown")]),
    ("Clean up Spark", [dict(op="ask", question="Which object?"), move]),
]:
    try:
        compile_plan(q, src, dict(steps=steps))
    except Unresolved:
        pass
    else:
        raise AssertionError((q, steps))
src[1]["last_applied"] = True
assert compile_plan("Lift it by 20 cm", src, dict(steps=[move])).goals[0].owner == 1
try:
    compile_plan("Lift it by 20 cm", src, dict(steps=[move | dict(target="Frost")]))
except Unresolved:
    pass
else:
    raise AssertionError("stale owner")
assert compile_plan("Repair Spark against Frost", src, dict(steps=[match])).goals[0].reference == 2
p = Planner("Unusual words from an artist", [], src)
received = []


def intercept(route, payload):
    received.append(payload)
    return dict(
        choices=[
            dict(message=dict(content='{"steps":[{"op":"ask","question":"Which operation?"}]}'))
        ]
    )


p._http = intercept
p.runtime = {}
assert p.next()["op"] == "refuse" and len(received) == 1
assert (
    p.request in received[0]["messages"][1]["content"]
    and "Frost" in received[0]["messages"][1]["content"]
)
assert received[0]["response_format"]["json_schema"]["schema"] == schema(src)
print("PASS raw-text dispatch, tampered proposals, unit and owner vetoes and contextual binding")

# An overreaching allocation may try an independent creation once. The schema
# cannot carry the conflicting write or more than one output on the retry.
from extension.proposal import ReadWriteConflict

try:
    compile_plan("A combined panel, 20 cm thick", src, dict(steps=[box, move]))
except ReadWriteConflict:
    limited = schema(src, True)["properties"]["steps"]
    assert limited["maxItems"] == 1
    by_op = {s["properties"]["op"]["const"]: s for s in limited["items"]["oneOf"]}
    assert set(by_op) == {"box", "copy", "join", "ask"}
    assert "each" not in by_op["box"]["properties"]["anchor"]["enum"]
else:
    raise AssertionError("Allocation wrote its own input")
print("PASS conflicting allocation reduces retry permissions")
# Symbolic references should survive a misleading first model choice.
from extension.proposal import SelectorConflict

for selector, correct, wrong in [("leftmost", "Spark", "Frost"), ("rightmost", "Frost", "Spark")]:
    try:
        compile_plan(
            f"Raise the {selector} object by 20 cm", src, {"steps": [move | dict(target=wrong)]}
        )
    except SelectorConflict as conflict:
        assert conflict.fact["name"] == correct
        assert set(schema(src, conflict=conflict)["properties"]["target"]["enum"]) == {
            selector,
            correct,
            "ask",
        }
        assert (
            compile_plan(
                f"Raise the {selector} object by 20 cm",
                src,
                {"steps": [move | dict(target=selector)]},
            )
            .goals[0]
            .owner
            == conflict.fact["handle"]
        )
    else:
        raise AssertionError("Wrong spatial binding")
print("PASS measured selector feedback and binding limits")

from extension.proposal import spatial_evidence

for phrase, name in [("furthest to the left", "Spark"), ("far right", "Frost")]:
    text = f"Lift the mesh {phrase} by 20 cm"
    assert list(spatial_evidence(text, src).values()) == [name]
    goal = compile_plan(text, src, {"steps": [move | dict(target=name)]}).goals[0]
    assert goal.offset == (0, 0, 0.2) and src[goal.owner]["name"] == name
for text, step in [
    ("Lift the far left mesh by 20 cm", move | dict(direction="-X")),
    ("Lift the far right mesh by 20 cm", move),
    ("Make a copy of Spark 20 cm below it", move | dict(op="copy")),
]:
    try:
        compile_plan(text, src, {"steps": [step]})
    except Unresolved:
        continue
    raise AssertionError((text, step))
print("PASS spatial description is distinct from motion and copy direction")

wide = {**src, 3: sample("Pebble", -5)}
assert spatial_evidence("Just the leftmost part", wide) == {"leftmost": "Pebble"}
assert spatial_evidence("The rightmost item", wide) == {"rightmost": "Frost"}
wide[2] = sample("Frost", -5)
assert spatial_evidence("The leftmost item", wide) == {"leftmost": None}
print("PASS measured superlatives include three-way comparisons and ties")

from extension.proposal import explain

plan = compile_plan(
    "Lower the rightmost mesh by 289 mm",
    src,
    {"steps": [move | dict(target="rightmost", direction="-Z", metres=0.289)]},
)
description = explain(plan, src, "Lower the rightmost mesh by 289 mm")[0]
assert "Frost" in description and "289 mm" in description and "-Z" in description
print("PASS semantic check includes resolved name, sign and millimetres")

for change, expected in [
    ({"direction": "+Y"}, True),
    ({"direction": "-Y"}, False),
    ({"direction": "ask"}, False),
    ({"direction": "+Y", "target": "Frost"}, False),
]:
    p = Planner("Move Spark 20 cm along positive Y", [], src)
    def infer_signed(system, context, form, stage):
        if stage == "plan":
            return {"steps": [move | dict(direction="-Y")]}
        if stage == "direction":
            assert form["properties"]["direction"]["enum"] == ["+Y", "ask"]
            return change
        assert stage == "crosscheck"
        return {"faithful": "yes"}

    p.infer = infer_signed
    p.propose()
    assert bool(p.plan.goals) == expected
    if expected:
        assert p.plan.goals[0].offset == (0, 0.2, 0) and p.plan.goals[0].owner == 1
print("PASS signed-axis retry cannot change ownership or bypass refusal")
