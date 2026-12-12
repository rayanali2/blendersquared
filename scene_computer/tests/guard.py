"""Run via bash run.sh tests/guard.py. Every case uses a fresh preview."""

from pathlib import Path
import sys, bpy

root = Path(__file__).resolve().parents[1]
sys.path[:0] = [str(root), str(root / "tests")]
from extension.bridge import Session
from extension.contract import call
from semantic_cases import FOCUSED
from full_cases import snapshot
import studio

C = bpy.context
bpy.ops.wm.read_factory_settings(use_empty=True)
for name, x in (("Finch", -1), ("Owl", 1)):
    o = studio.example(C.scene.collection, name, (x, 0, 0), (1, 1, 1))
    o.hide_set(False)
    o.select_set(True)
C.view_layer.update()


def freeze():
    return {o.name: snapshot(o) for o in C.scene.objects}


move = dict(op="move", target="Finch", direction="+Z", metres=0.35)
box = dict(op="box", anchor="each", shape="cube", height=0.5, gap=2)
plans = {
    2: [move],
    3: [dict(op="copy", target="Finch", direction=axis, metres=4) for axis in ("+X", "-X")],
    4: [box],
    6: [dict(op="ask", question="Unsupported operation")],
}
before = freeze()
for i, wrong in [
    (2, [move | dict(direction="+Y")]),
    (2, [move | dict(target="Owl")]),
    (2, [move, box]),
    (3, [move]),
    (6, [box]),
    (3, plans[3][:1]),
]:
    s = Session(C)
    s.request = FOCUSED[i].text
    try:
        s.bind(dict(steps=wrong))
    except ValueError:
        assert s.execute(call("accept"))["code"] == "NO_INTENT"
        assert s.apply()["code"] != "OK" and before == freeze()
    else:
        raise AssertionError(wrong)
    s.discard()
print("PASS contradictory typed plans before execution")
for i, c in [
    (2, call("move", 1, vector=[0, 0.35, 0])),
    (2, call("move", 2, vector=[0, 0, 0.35])),
    (3, call("move", 1, vector=[-4, 0, 0])),
    (6, call("box", vector=[2, 1, 0.1])),
    (2, call("box", vector=[2, 1, 0.1])),
]:
    s = Session(C)
    s.request = FOCUSED[i].text
    s.bind(dict(steps=plans[i]))
    assert s.execute(c)["code"] == "INTENT"
    assert s.execute(call("accept"))["code"] == "INTENT"
    assert s.apply()["code"] != "OK" and before == freeze()
    s.discard()
s = Session(C)
s.request = FOCUSED[2].text
s.bind(dict(steps=plans[2]))
assert not s.intent.reason
assert s.execute(call("move", 1, vector=[0, 0, 0.35]))["code"] == "OK"
assert s.execute(call("accept"))["code"] == "OK"
s.program[0]["vector"] = [0, 0.35, 0]
assert s.apply()["code"] != "OK" and freeze() == before
s.discard()
print(
    "PASS wrong axis, owner, original edit, unsupported creation, extra box, premature Accept and changed program"
)

for i, program in [
    (
        3,
        [
            call("duplicate", 1),
            call("move", 3, vector=[4, 0, 0]),
            call("duplicate", 1),
            call("move", 4, vector=[-4, 0, 0]),
        ],
    ),
    (
        4,
        [
            call("box", vector=[0.5] * 3),
            call("box", vector=[0.5] * 3),
            call("move", 3, vector=[-1, 0, 3.25]),
            call("move", 4, vector=[1, 0, 3.25]),
        ],
    ),
]:
    s = Session(C)
    s.request = FOCUSED[i].text
    s.bind(dict(steps=plans[i]))
    for c in program:
        assert s.execute(call("accept"))["code"] == "INTENT"
        result = s.execute(c)
        assert result["code"] == "OK", (c, result)
    assert s.execute(program[0])["code"] == "INTENT"
    assert s.execute(call("accept"))["code"] == "OK"
    assert before == freeze()
    s.discard()
print("PASS identical allocations, premature completion, count ceiling and measured anchor checks")
s = Session(C)
s.request = "Move Finch up 0.25 m and scale Owl by 2"
s.bind(dict(steps=[move | dict(metres=0.25), dict(op="scale", target="Owl", factor=2)]))
for c in (call("scale", 2, value=2), call("move", 1, vector=[0, 0, 0.25]), call("accept")):
    r = s.execute(c)
    assert r["code"] == "OK", r
assert s.apply()["code"] == "OK"
s.discard()
print("PASS independent goals completed in reverse order")
