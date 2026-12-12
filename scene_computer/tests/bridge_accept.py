"""Native controls on disposable scenes. Run in stock Blender with -Y and --offline-mode."""

from pathlib import Path
import sys, bpy, json
from zipfile import ZipFile

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))
import extension, fixtures, studio
from extension.bridge import Session
from extension.contract import call
from extension.revision import fingerprint
from extension.wire import transaction, measurement, read


def passed(name):
    print("PASS", name, flush=True)


def good(s, c):
    r = s.execute(c)
    assert r["code"] == "OK" and r["native"]["cycles"] == 10, (c, r)
    return r


with ZipFile(ROOT / "dist/blender_squared_bridge-0.4.0.zip") as z:
    expected = {
        "COPYING", "blender_manifest.toml", "bridge.blend", "__init__.py",
        "bridge.py", "contract.py", "intent.py", "monitor.py", "planner.py",
        "proposal.py", "revision.py", "wire.py",
    }
    assert len(z.namelist()) == len(expected) and set(z.namelist()) == expected
    assert z.testzip() is None
    for name in z.namelist():
        assert (ROOT / "extension" / name).read_bytes() == z.read(name)
        if name.endswith(".py"):
            assert b"bmesh" not in z.read(name).lower()
passed("installed archive source parity and absence of legacy modeling code")
C = bpy.context
o = C.object
s = Session(C, control=True)
fp = fingerprint(o.data)
assert s.initial["native"]["executed"] == 15 and s.observe()[1]["min"] == [-1] * 3
assert s.execute(call("move", 1, vector=[1, float("nan"), 2]))["code"] == "INVALID_ARGUMENT"
assert s.execute(call("move", 2, vector=[1, 2, 3]))["code"] == "BAD_HANDLE"
assert s.execute(call("bevel", 1, value=0.1))["code"] == "UNSUPPORTED_NATIVE"
assert s.execute(call("inspect", 1) | {"extra": 0})["code"] == "INVALID_SCHEMA"
assert s.apply()["code"] == "NOT_ACCEPTED" and fingerprint(o.data) == fp
passed("strict schema, out-of-scope handle, nonfinite vector and unsupported native op")
with transaction(s.scene, s.originals, 1, [call("move", 1, vector=[3, 0, 0])], "") as port:
    assert measurement(port.sample(0))["center"] == [3, 0, 0]
    # No session change. Vary the program bits on the carrier and read back native state.
    port.rom.attributes["vector"].data[0].vector = (-2, 0, 0)
    port.rom.update()
    assert measurement(port.sample(0))["center"] == [-2, 0, 0]
    port.rom.attributes["target"].data[0].value = 3
    port.rom.update()
    fault = port.trace()[0]
    assert fault["executed"] == 0 and fault["result"] == 0 and fault["cycles"] == 7, fault
    assert measurement(port.sample(0))["center"] == [0, 0, 0]
    print("CPU BAD BINDING", fault)
passed("native program substitution and physical CPU fault branch")
r = s.execute(call("prune", 1))
assert r["code"] == "NO_PROGRESS" and r["native"]["result"] == 2 and not s.program
good(s, call("duplicate", 1))
good(s, call("scale", 2, value=0.5))
good(s, call("move", 2, vector=[0, 0, 2]))
good(s, call("accept"))
assert s.apply()["code"] == "OK" and fingerprint(o.data) == fp
assert tuple(C.object.dimensions) == (1, 1, 1) and tuple(C.object.location) == (0, 0, 2)
assert len(bpy.data.node_groups) == 0
passed("prune no-op rollback, duplicate, scale, move, accept and evaluated Apply")
s.discard()
C.object.select_set(False)
C.view_layer.objects.active = o
C.scene.unit_settings.scale_length = 0.01
s = Session(C, control=True)
good(s, call("move", 1, vector=[0.1, 0, 0]))
good(s, call("accept"))
o.location.z += 0.5
assert s.apply()["code"] == "STALE" and fingerprint(o.data) == fp and o.location.x == 0
s.discard()
s = Session(C, control=True)
good(s, call("move", 1, vector=[0.1, 0, 0]))
good(s, call("accept"))
assert s.apply()["code"] == "OK" and abs(o.location.x - 10) < 1e-5
passed("centimetre units, stale transform and second Apply")
s.discard()
bpy.ops.wm.read_factory_settings(use_empty=True)
a, b = [
    fixtures.object_of(n, d, C.scene.collection)
    for n, d in zip(("Damaged", "Fixed"), fixtures.pair(0))
]
for obj in (a, b):
    obj.hide_set(False)
    obj.select_set(True)
s = Session(C)
s.request = "Repair Damaged against Fixed"
s.bind({"steps": [dict(op="match", target="Damaged", reference="Fixed")]})
before = fingerprint(b.data)
for c in [
    call("split", 1),
    call("snap", 1, 2, value=0.25),
    call("weld", 1, value=0.00005),
    call("verify", 1, 2),
    call("accept"),
]:
    good(s, c)
print("HISTORICAL TRACE", s.rows)
assert s.apply()["code"] == "OK"
assert fingerprint(b.data) == before and len(a.data.vertices) == 12 and len(a.data.polygons) == 6
passed("historical Curve to Tube with untouched reference and 12 vertices")
s.discard()
print("RESOURCES", [(x.name, x.users) for x in bpy.data.libraries], list(bpy.data.node_groups))
assert not bpy.data.libraries and not bpy.data.node_groups
print("BRIDGE PASS", bpy.app.version_string, bpy.app.build_hash)
