"""Fault injection at the model boundary. Runtime still validates every real call."""

import sys, json
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
from extension.planner import Planner
from extension.contract import call

obs = {1: dict(name="Red", center=[0, 0, 0], dimensions=[1] * 3)}
move = '{"op":"move","goal":"g1"}'
accept = '{"op":"accept","goal":"done"}'
inspect = '{"op":"inspect","goal":"g1"}'


def fake(seq):
    p = Planner("move Red up 1 m", [], obs)
    p.runtime = {"alias": "test"}
    p.infer = lambda system, context, form, stage: (
        dict(steps=[dict(op="move", target="Red", direction="+Z", metres=1)])
        if stage == "plan"
        else {"faithful": "yes"}
    )
    p._http = lambda route, data: {"choices": [{"message": {"content": seq.pop(0)}}]}
    return p


for raw in [
    "{}",
    "[]",
    "null",
    '{"op":"move","op":"accept","goal":"g1"}',
    move.replace("g1", "bad"),
    accept,
    move.replace('"g1"', "NaN"),
]:
    p = fake([raw, move])
    assert p.next() == call("move", 1, vector=[0, 0, 1])
    assert p.trace[0]["result"]["code"] == "REJECTED"
p = fake([inspect, inspect])
p.record(p.next(), dict(code="OK"), obs)
try:
    p.next()
except ValueError as e:
    assert "NO_PROGRESS" in str(e)
else:
    raise AssertionError("repeated unchanged effect")
p = fake([move])
p.started -= 200
try:
    p.next()
except ValueError as e:
    assert "BUDGET" in str(e)
else:
    raise AssertionError("timeout")
print(
    "PASS malformed JSON, extra keys, premature accept, invalid alias, bounded repair, repeat and timeout"
)
