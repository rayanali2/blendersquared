"""Background integration test using actual Blender operators and isolated files."""
import hashlib
import json
from pathlib import Path
import sys
import tempfile

import bpy

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))
if '--installed' in sys.argv:
    from bl_ext.user_default import gn_regression as extension
else:
    import extension


def denied(fn, **kwargs):
    try:
        result = fn(**kwargs)
    except RuntimeError as error:
        print("Blocked as intended:", error)
    else:
        assert "CANCELLED" in result, result


def group(label, offset):
    tree = bpy.data.node_groups.new(label, "GeometryNodeTree")
    for direction in ["INPUT", "OUTPUT"]:
        tree.interface.new_socket(name="Geometry", in_out=direction, socket_type="NodeSocketGeometry")
    src = tree.nodes.new("NodeGroupInput")
    dst = tree.nodes.new("NodeGroupOutput")
    move = tree.nodes.new("GeometryNodeSetPosition")
    move.inputs["Offset"].default_value = (offset, 0, 0)
    tree.links.new(src.outputs[0], move.inputs[0])
    tree.links.new(move.outputs[0], dst.inputs[0])
    return tree


def check(tmp):
    op = bpy.ops.gnreg
    s = bpy.context.window_manager.gnreg
    bpy.ops.mesh.primitive_cube_add()
    obj = bpy.context.active_object
    mod = obj.modifiers.new("Translation", "NODES")
    mod.node_group = group("Original", 0)
    original = tmp / "current.blend"
    bpy.ops.wm.save_as_mainfile(filepath=str(original))
    initial = hashlib.sha256(original.read_bytes()).digest()
    candidate = group("Modified", 1.25)
    bpy.context.scene.frame_set(21)
    s.directory = str(tmp)
    s.case_name = "../unsafe"
    s.modifier = mod.name
    s.old = mod.node_group.name
    s.new = candidate.name
    s.samples = 512
    s.bounds = .0002
    denied(op.capture_case)
    s.case_name = "translate"
    assert "FINISHED" in op.capture_case()
    case = tmp / "cases" / "translate.json"
    data = json.loads(case.read_text())
    assert data["object"] == obj.name and data["modifier"] == mod.name
    assert data["old"] == "Original" and data["new"] == "Modified"
    assert data["frame"] == 21 and data["samples"] == 512
    assert abs(data["tolerances"]["bounds"] - .0002) < 1e-9
    assert not candidate.use_fake_user
    assert (case.parent / data["fixture"]).is_file()
    denied(op.capture_case)
    denied(op.accept_change, confirm=True)
    assert bpy.data.filepath == str(original)
    assert hashlib.sha256(original.read_bytes()).digest() == initial
    assert obj == bpy.context.active_object and mod.node_group.name == "Original"
    assert bpy.context.scene.frame_current == 21
    print("PASS capture, validation, source preserved, no overwrite, unreviewed approval guard")
    if "--capture-only" in sys.argv:
        return
    summary = tmp / "reports" / "extension" / "summary.json"
    try:
        assert "FINISHED" in op.run_suite()
        row, = json.loads(summary.read_text())
        assert row["status"] == "different", row
        sig = row["signature"]
        assert "FINISHED" in op.open_difference()
        denied(op.accept_change, expected=sig)
        denied(op.accept_change, confirm=True, expected="0"*64)
        for path in [case, summary, case.parent / data["fixture"], Path(row["difference"])]:
            prior = path.read_bytes()
            path.write_bytes(prior + b"\n")
            denied(op.accept_change, confirm=True, expected=sig)
            path.write_bytes(prior)
        assert "FINISHED" in op.accept_change(confirm=True, expected=sig)
        assert json.loads(case.read_text())["accepted_signature"] == sig
        assert "FINISHED" in op.run_suite()
        row, = json.loads(summary.read_text())
        assert row["status"] == "pass", row
        assert bpy.data.filepath == str(original)
        assert hashlib.sha256(original.read_bytes()).digest() == initial
        assert obj == bpy.context.active_object and mod.node_group.name == "Original"
        print("PASS Run Suite, background Open Difference, stale and confirmation guards, approval, rerun, source preserved")
    except Exception:
        log = summary.with_name("run.log")
        if log.exists():
            print(log.read_text())
        raise


if '--installed' not in sys.argv:extension.register()
try:
    with tempfile.TemporaryDirectory(prefix="gn-regression-") as path:
        check(Path(path))
finally:
    if '--installed' not in sys.argv:extension.unregister()
