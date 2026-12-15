# SPDX-License-Identifier: GPL-3.0-or-later
"""Blender sidebar for the shared, isolated Geometry Nodes regression runner."""
import hashlib
import json
import os
from pathlib import Path
import re
import subprocess
import tempfile

import bpy
from bpy.props import BoolProperty, FloatProperty, IntProperty, PointerProperty, StringProperty

SAFE_NAME = re.compile(r"[A-Za-z0-9][A-Za-z0-9_-]{0,79}")
RUNNER = Path(__file__).resolve().with_name("runner.py")
# A signature may be accepted only from this Blender session's latest run.
_review = {}
_running = False


def read(path):
    return json.loads(path.read_text(encoding="utf-8"))


def digest(path):
    with path.open("rb") as f:
        return hashlib.file_digest(f, "sha256").hexdigest()


def require(test, message):
    if not test:
        raise ValueError(message)


def root(state):
    name = state.directory.strip()
    require(name, "Choose a suite directory")
    require(not name.startswith("//") or bpy.data.filepath,
            "Choose an absolute suite directory for an unsaved file")
    path = Path(bpy.path.abspath(name)).expanduser()
    require(path.is_absolute(), "Use an absolute or Blender-relative directory")
    return path.resolve()


def manifest(state):
    require(SAFE_NAME.fullmatch(state.case_name), "Use letters, digits, _ or - in the case name")
    return root(state) / "cases" / (state.case_name + ".json")


def stamp(case):
    fixture = (case.parent / read(case)["fixture"]).resolve()
    return (digest(case), digest(fixture))


def fail(op, error):
    op.report({"ERROR"}, str(error))
    return {"CANCELLED"}


class GNREG_Settings(bpy.types.PropertyGroup):
    directory: StringProperty(name="Suite", subtype="DIR_PATH", default="//gn-regression")
    case_name: StringProperty(name="Case", default="example")
    modifier: StringProperty(name="Modifier", description="Leave blank to use the active nodes modifier")
    old: StringProperty(name="Before", description="Defaults to the modifier's current node group")
    new: StringProperty(name="After")
    distance: FloatProperty(name="Distance", min=0, precision=6, default=.00001)
    bounds: FloatProperty(name="Bounds", min=0, precision=6, default=.00001)
    samples: IntProperty(name="Samples", min=1, max=1000000, default=2048)
    message: StringProperty(options={"SKIP_SAVE"})


class GNREG_OT_capture(bpy.types.Operator):
    bl_idname = "gnreg.capture_case"
    bl_label = "Capture Case"
    bl_description = "Save an independent snapshot of the current scene without switching files"

    def execute(self, context):
        try:
            s = context.window_manager.gnreg
            require(not _running, "Wait for the suite to finish")
            case = manifest(s)
            snapshot = root(s) / "fixtures" / (case.stem + ".blend")
            require(not any(os.path.lexists(p) for p in (case, snapshot)),
                    "Case or fixture already exists. Choose a new case name")
            obj = context.active_object
            require(obj and obj.mode == "OBJECT", "Select an object in Object Mode")
            mod = obj.modifiers.get(s.modifier) if s.modifier else obj.modifiers.active
            require(mod and mod.type == "NODES" and mod.node_group, "Choose a Geometry Nodes modifier")
            before = s.old or mod.node_group.name
            require(before != s.new, "Choose distinct before and after groups")
            groups = []
            for name in (before, s.new):
                matches = [g for g in bpy.data.node_groups if g.name == name and g.type == "GEOMETRY"]
                require(name and len(matches) == 1, "Choose a unique geometry node group for each version")
                groups.append(matches[0])
            data = {"fixture": "../fixtures/" + snapshot.name, "object": obj.name,
                    "modifier": mod.name, "old": before, "new": s.new,
                    "frame": context.scene.frame_current, "samples": s.samples,
                    "tolerances": {"distance": s.distance, "bounds": s.bounds}}
            case.parent.mkdir(parents=True, exist_ok=True)
            snapshot.parent.mkdir(parents=True, exist_ok=True)
            # Unassigned alternatives would otherwise be purged on reopening.
            pins = [g for g in groups if not g.users and not g.library]
            try:
                for group in pins:
                    group.use_fake_user = True
                result = bpy.ops.wm.save_as_mainfile(filepath=str(snapshot), copy=True,
                                                      relative_remap=True, check_existing=True)
                require("FINISHED" in result and snapshot.is_file(), "Could not save snapshot")
            finally:
                for group in pins:
                    group.use_fake_user = False
            with case.open("x", encoding="utf-8") as file:
                json.dump(data, file, indent=2)
                file.write("\n")
            s.message = "Captured " + case.stem
            self.report({"INFO"}, s.message)
            return {"FINISHED"}
        except Exception as exc:
            return fail(self, exc)


class GNREG_OT_run(bpy.types.Operator):
    bl_idname = "gnreg.run_suite"
    bl_label = "Run Suite"
    bl_description = "Compare all saved cases in a clean Blender process with scripts disabled"

    def execute(self, context):
        global _running
        try:
            require(not _running, "Already running")
            s = context.window_manager.gnreg
            folder = root(s)
            cases = folder / "cases"
            require(any(cases.glob("*.json")), "No cases in this suite")
            require(RUNNER.is_file(), "Install the complete extension including runner.py")
            self.out = folder / "reports" / "extension"
            self.out.mkdir(parents=True, exist_ok=True)
            _review.clear()
            self.before = {}
            for case in cases.glob("*.json"):
                try:
                    self.before[case] = stamp(case)
                except (ValueError, KeyError, OSError, TypeError):
                    continue  # Let the shared runner report malformed cases.
            self.summary = self.out / "summary.json"
            self.summary.unlink(missing_ok=True)
            with (self.out / "run.log").open("w") as log:
                self.process = subprocess.Popen(
                    [bpy.app.binary_path, "-b", "--factory-startup", "-Y",
                     "--python-exit-code", "1", "--python", str(RUNNER), "--",
                     str(cases), "--out", str(self.out)], stdout=log, stderr=subprocess.STDOUT)
            _running = True
            s.message = "Running saved cases…"
            if bpy.app.background:
                self.process.wait()
                return self.finish_run(context)
            wm = context.window_manager
            self.timer = wm.event_timer_add(.3, window=context.window)
            wm.modal_handler_add(self)
            return {"RUNNING_MODAL"}
        except Exception as exc:
            return fail(self, exc)

    def modal(self, context, event):
        if event.type != "TIMER" or self.process.poll() is None:
            return {"PASS_THROUGH"}
        context.window_manager.event_timer_remove(self.timer)
        return self.finish_run(context)

    def finish_run(self, context):
        global _running
        _running = False
        s = context.window_manager.gnreg
        try:
            require(self.process.returncode in (0, 2, 3) and self.summary.is_file(),
                    "Runner failed. See " + str(self.out / "run.log"))
            rows = read(self.summary)
            different = [r for r in rows if r["status"] == "different"]
            errors = sum(r["status"] not in {"pass", "different"} for r in rows)
            for row in different:
                case = self.out.parents[1] / "cases" / (row["case"] + ".json")
                if case in self.before and row.get("difference"):
                    diff = Path(row["difference"]).resolve()
                    if diff.is_file() and diff.suffix == ".blend":
                        _review[case] = (self.before[case], self.summary, digest(self.summary),
                                         diff, digest(diff), row.get("signature"))
            if different:
                s.case_name = different[0]["case"]
            s.message = f"{len(rows)} case{'s' if len(rows)!=1 else ''}, {len(different)} changed, {errors} errors"
            self.report({"WARNING"} if errors or different else {"INFO"}, s.message)
            if context.area:
                context.area.tag_redraw()
            return {"FINISHED"}
        except Exception as exc:
            s.message = "Suite failed"
            return fail(self, exc)


def current(s):
    case = manifest(s)
    require(not _running and case in _review, "Run the suite and choose a changed case")
    before, summary, expected, diff, diff_hash, signature = _review[case]
    require(stamp(case) == before and digest(summary) == expected and digest(diff) == diff_hash,
            "Files changed since comparison. Run Suite again")
    return case, diff, signature


class GNREG_OT_open(bpy.types.Operator):
    bl_idname = "gnreg.open_difference"
    bl_label = "Open Difference"
    bl_description = "Inspect the difference in another Blender without closing this file"

    def execute(self, context):
        try:
            _, diff, _ = current(context.window_manager.gnreg)
            command = [bpy.app.binary_path, "--factory-startup", "-Y", str(diff)]
            if bpy.app.background:
                subprocess.run(command[:1] + ["-b"] + command[1:], check=True)
            else:
                subprocess.Popen(command)
            return {"FINISHED"}
        except Exception as exc:
            return fail(self, exc)


class GNREG_OT_accept(bpy.types.Operator):
    bl_idname = "gnreg.accept_change"
    bl_label = "Accept Intentional Change"
    bl_description = "Approve only this measured signature for the selected saved case"
    confirm: BoolProperty(name="I reviewed this difference and approve it", options={"SKIP_SAVE"})
    expected: StringProperty(options={"HIDDEN", "SKIP_SAVE"})

    def invoke(self, context, event):
        try:
            _, _, self.expected = current(context.window_manager.gnreg)
            self.confirm = False
            return context.window_manager.invoke_props_dialog(
                self, width=400, confirm_text="Accept signature", cancel_default=True)
        except Exception as exc:
            return fail(self, exc)

    def draw(self, context):
        self.layout.label(text=context.window_manager.gnreg.case_name + "  /  " + self.expected[:12])
        self.layout.label(text="This replaces the case's previous approval.")
        self.layout.prop(self, "confirm")

    def execute(self, context):
        try:
            s = context.window_manager.gnreg
            case, _, signature = current(s)
            require(self.confirm and signature and self.expected == signature
                    and re.fullmatch("[a-f0-9]{64}", signature),
                    "Explicit approval of the reviewed signature is required")
            data = read(case)
            data["accepted_signature"] = signature
            with tempfile.NamedTemporaryFile("w", dir=case.parent, delete=False, encoding="utf-8") as f:
                temp = Path(f.name)
                json.dump(data, f, indent=2)
                f.write("\n")
            try:
                current(s)
                temp.replace(case)
            finally:
                temp.unlink(missing_ok=True)
            del _review[case]
            s.message = "Accepted. Run Suite to verify"
            self.report({"INFO"}, s.message)
            return {"FINISHED"}
        except Exception as exc:
            return fail(self, exc)


class GNREG_PT_sidebar(bpy.types.Panel):
    bl_label = "Geometry Nodes Regression"
    bl_idname = "GNREG_PT_sidebar"
    bl_space_type = "VIEW_3D"
    bl_region_type = "UI"
    bl_category = "GN Tests"

    def draw(self, context):
        ui = self.layout
        s = context.window_manager.gnreg
        ui.enabled = not _running
        ui.prop(s, "directory")
        ui.prop(s, "case_name")
        box = ui.box()
        obj = context.active_object
        if obj:
            box.label(text=f"{obj.name}  /  frame {context.scene.frame_current}")
            box.prop_search(s, "modifier", obj, "modifiers")
            mod = obj.modifiers.get(s.modifier) if s.modifier else obj.modifiers.active
            if not s.modifier and mod and mod.type == "NODES":
                box.label(text="Using " + mod.name)
            box.prop_search(s, "old", bpy.data, "node_groups")
            if not s.old and mod and mod.type == "NODES" and mod.node_group:
                box.label(text="Before: " + mod.node_group.name)
            box.prop_search(s, "new", bpy.data, "node_groups")
            for key in ("distance", "bounds", "samples"):
                box.prop(s, key)
            box.operator("gnreg.capture_case")
        else:
            box.label(text="Select an object to capture")
        ui.operator("gnreg.run_suite")
        if s.message:
            ui.label(text=s.message)
        try:
            cases = [key for key in _review if key.parent == root(s) / "cases"]
            for key in cases:
                op = ui.operator("wm.context_set_string", text=key.stem, depress=s.case_name == key.stem)
                op.data_path = "window_manager.gnreg.case_name"
                op.value = key.stem
            actions = ui.column()
            actions.enabled = manifest(s) in cases
            actions.operator("gnreg.open_difference")
            actions.operator("gnreg.accept_change")
        except ValueError as exc:
            ui.label(text=str(exc))


CLASSES = (GNREG_Settings, GNREG_OT_capture, GNREG_OT_run, GNREG_OT_open,
           GNREG_OT_accept, GNREG_PT_sidebar)


def register():
    for cls in CLASSES:
        bpy.utils.register_class(cls)
    bpy.types.WindowManager.gnreg = PointerProperty(type=GNREG_Settings)


def unregister():
    _review.clear()
    del bpy.types.WindowManager.gnreg
    for cls in reversed(CLASSES):
        bpy.utils.unregister_class(cls)
