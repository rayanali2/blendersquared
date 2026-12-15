from pathlib import Path
import json
import sys
import bpy

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
from engineering.repair import apply_verified, preview, propose_repair, fingerprint
from engineering.measurements import measure
from engineering.rules import verdict

truth = json.loads(
    Path(__file__).with_name("fixtures").joinpath("repairs/truth.json").read_text()
)
controls = {
    o.name: fingerprint(o)
    for o in bpy.context.scene.objects
    if o.name.endswith("Control")
}
reports = []
for name, spec in truth["cases"].items():
    if not name.endswith("Fault"):
        continue
    ob = bpy.context.scene.objects[name]
    target = spec["expected"]
    checks = [
        dict(
            metric="components",
            comparison="==",
            value=target["components"],
            tolerance=0,
        )
    ]
    for bound, coords in zip(("min_", "max_"), target["bounds"]):
        for axis, number in zip("xyz", coords):
            checks.append(
                dict(metric=bound + axis, comparison="==", value=number, tolerance=1e-6)
            )
    result = propose_repair(ob, checks)[-1]
    assert result["verified"] and result["protected"]
    bad = preview(ob, result["changes"] + [dict(op="offset", xyz_m=[0, 10, 0])], checks)
    assert not bad["verified"]
    assert any(
        a["status"] == "pass" and b["status"] == "fail"
        for a, b in zip(bad["before"]["checks"], bad["after"]["checks"])
    )
    for rejected in (bad, dict(result, original="stale")):
        try:
            apply_verified(ob, rejected)
        except ValueError:
            continue
        raise AssertionError("unsafe candidate applied")
    apply_verified(ob, result)
    assert all(
        verdict(dict(assertion=c), measure(ob))["status"] == "pass" for c in checks
    )
    assert all(fingerprint(bpy.data.objects[k]) == v for k, v in controls.items())
    reports.append(dict(good=result, rejected=bad))
    print("REPAIRED", name, result["changes"], flush=True)
dest = Path(sys.argv[-1])
(dest / "repairs.json").write_text(json.dumps(reports, indent=2))
bpy.ops.wm.save_as_mainfile(filepath=str(dest / "verified.blend"), compress=True)
