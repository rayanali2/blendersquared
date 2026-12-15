"""Reproduce the first over-budget native-scale LED case and try the saved setting."""

import bpy, json, sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
from engineering.repair import preview, apply_verified
from engineering.measurements import measure
from engineering.rules import verdict
from engineering.inspect_tool import snapshot

report, destination = map(Path, sys.argv[-2:])
data = json.loads(report.read_text())
rules = json.loads(
    Path(__file__).with_name("fixtures").joinpath("led/suite.json").read_text()
)
ob = bpy.context.scene.objects[rules[0]["binding"]["object"]]
ob.select_set(True)
assert snapshot()["revision"] == rules[0]["binding"]["revision"]
key = data["control"]["id"]
mod = ob.modifiers[-1]
saved = mod[key]
assert saved == data["control"]["default"]
failed = next(
    r
    for r in data["scenarios"]
    if r["case"]["scale"] == 1
    and verdict(rules[0], r["measurements"])["status"] == "fail"
)
mod[key] = failed["case"]["value"]
ob.update_tag()
before = measure(ob)
assert before["faces"] == failed["measurements"]["faces"]
p = preview(
    ob, [dict(op="setting", socket=key, value=saved)], [r["assertion"] for r in rules]
)
assert p["verified"]
apply_verified(ob, p)
after = measure(ob)
assert after["faces"] == data["original"]["faces"]
print("EXTERNAL PASS", before["faces"], after["faces"])
destination.write_text(json.dumps(dict(case=failed, proposal=p), indent=2))
