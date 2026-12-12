"""No inference. Adversarial structured responses delivered to the real validator."""

from pathlib import Path
import json, sys

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
from extension.planner import Planner
from extension.contract import call


def fake(seq, request="Move Red by 1 m"):
    p = Planner(request, [], {1: dict(name="Red"), 2: dict(name="Other")})
    p.runtime = {"alias": "fixture"}

    def post(route, data):
        return {"choices": [{"message": {"content": seq.pop(0)}}]}

    p._http = post
    return p


valid = call("move", 1, vector=(1, 0, 0))
good = json.dumps(valid)
refuse = json.dumps(call("refuse"))
for raw in [
    "{}",
    "null",
    "[]",
    good.replace('"op":', '"op":"refuse","op":'),
    good.replace("move", "run_script"),
    good.replace("1, 0, 0", "NaN, 0, 0"),
]:
    p = fake([raw, refuse])
    assert p.next() == call("refuse") and p.trace[0]["result"]["code"] == "REJECTED"
p = fake([good, good])
p.record(p.next(), dict(code="OK"), {})
try:
    p.next()
except ValueError as e:
    assert "NO_PROGRESS" in str(e)
else:
    raise AssertionError("duplicate dispatch")
p = fake([good, refuse], "Move the unnamed one")
assert p.next() == call("refuse")
assert "AMBIGUOUS_TARGET" in p.trace[0]["result"]["message"]
p = fake([good])
p.started -= 200
try:
    p.next()
except ValueError as e:
    assert "BUDGET" in str(e)
else:
    raise AssertionError("time budget")
print(
    "PASS malformed, duplicate keys, unsupported tools, nonfinite, repeated action, grounding and timeout"
)
