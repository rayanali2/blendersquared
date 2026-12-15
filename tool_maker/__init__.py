"""Blender² Tool Maker author controls. The recipient uses the stock modifier."""

import json
import textwrap

try:
    import bpy
except ImportError:
    bpy = None


if bpy:
    from bpy.props import StringProperty, PointerProperty, IntProperty
    from bpy.types import Operator, Panel, PropertyGroup
    from bpy_extras.io_utils import ExportHelper
    from .author import propose, observe, measure, share, check_inputs
    from .contract import validate
    from .engineering_ui import TM_PT_engineering, TM_OT_engineering

    def reset_program(self, context):
        self.program = ""

    class TM_Settings(PropertyGroup):
        request: StringProperty(
            name="Request", maxlen=1000, options={"SKIP_SAVE"}, update=reset_program
        )
        patch: StringProperty(options={"SKIP_SAVE"})
        finding: StringProperty(options={"SKIP_SAVE"})
        destination: StringProperty(
            name="Suite", subtype="FILE_PATH", default="//checks.json"
        )
        expectation: StringProperty(name="Expected result", maxlen=500)
        port: IntProperty(name="Local port", default=8097, min=1024, max=65535)
        a: PointerProperty(name="A", type=bpy.types.Collection)
        b: PointerProperty(name="B", type=bpy.types.Collection)
        program: StringProperty(options={"SKIP_SAVE"})
        feedback: StringProperty(
            name="Feedback", maxlen=1000, options={"SKIP_SAVE"}, update=reset_program
        )
        message: StringProperty(options={"SKIP_SAVE"})
        history: StringProperty(default="[]")
        preview: PointerProperty(type=bpy.types.Object)

    class TM_OT_generate(Operator):
        bl_idname = "tm.generate"
        bl_label = "Generate with local model"
        bl_description = (
            "Send the request and selected collection measurements to local llama.cpp"
        )

        def execute(self, context):
            s = context.scene.tm_author
            history = json.loads(s.history)
            request = s.feedback.strip() or s.request
            previous = None
            if s.feedback.strip() and history:
                previous = history[-1].copy()
                if s.preview and "program" in previous:
                    previous["result"] = measure(s.preview)
            s.message = ""
            try:
                scene = observe(s.a, s.b)
                p = propose(request, scene, previous, s.port)
                if "version" not in p:
                    key = next(iter(p))
                    s.message = key.title() + " — " + str(p[key])
                    history.append(dict(request=request, **p))
                    s.history = json.dumps(history)
                    s.program = ""
                    s.feedback = ""
                    return {"FINISHED"}
                check_inputs(p, s.a, s.b)
                s.program = json.dumps(p)
            except (ValueError, KeyError, TypeError, IndexError) as error:
                s.program = ""
                self.report({"ERROR"}, str(error))
                return {"CANCELLED"}
            return {"FINISHED"}

    class TM_OT_preview(Operator):
        bl_idname = "tm.preview"
        bl_label = "Preview in Geometry Nodes"
        bl_options = {"UNDO"}

        def execute(self, context):
            from .runtime import compile_tool

            s = context.scene.tm_author
            try:
                program = validate(json.loads(s.program))
                check_inputs(program, s.a, s.b)
            except ValueError as error:
                self.report({"ERROR"}, str(error))
                return {"CANCELLED"}
            obj = compile_tool(program, s.a, s.b)
            if s.preview and s.preview.name in context.view_layer.objects:
                s.preview.hide_set(True)
            s.preview = obj
            result = measure(obj)
            history = json.loads(s.history)
            history.append(
                dict(
                    request=s.feedback.strip() or s.request,
                    program=program,
                    result=result,
                )
            )
            s.history = json.dumps(history)
            s.feedback = ""
            s.program = json.dumps(program)
            s.message = (
                f"Preview • {result['vertices']} vertices, {result['faces']} faces"
            )
            for other in context.selected_objects:
                other.select_set(False)
            obj.select_set(True)
            context.view_layer.objects.active = obj
            return {"FINISHED"}

    def current(s):
        if not (s.preview and s.program and s.preview.modifiers):
            return False
        mod = s.preview.modifiers[0]
        if mod.type != "NODES" or not mod.node_group:
            return False
        try:
            return json.loads(s.preview["tm_program"]) == json.loads(s.program) and all(
                mod[mod.node_group.interface.items_tree[key].identifier] == value
                for key, value in (("A", s.a), ("B", s.b))
                if key == "A" or json.loads(s.program)["version"] == 1
            )
        except (KeyError, TypeError, ValueError):
            return False

    class TM_OT_share(Operator, ExportHelper):
        bl_idname = "tm.share"
        bl_label = "Share Tool"
        bl_description = "Save an editable .blend with empty inputs and no author scene"
        filename_ext = ".blend"
        filter_glob: StringProperty(default="*.blend", options={"HIDDEN"})

        def execute(self, context):
            s = context.scene.tm_author
            try:
                if not current(s):
                    raise ValueError("Preview these inputs before sharing")
                share(s.preview, self.filepath)
            except (OSError, RuntimeError, ValueError, KeyError) as error:
                self.report({"ERROR"}, str(error))
                return {"CANCELLED"}
            self.report({"INFO"}, "Tool saved. Bind inputs in the modifier")
            return {"FINISHED"}

    class TM_OT_test(Operator):
        bl_idname = "tm.test_preview"
        bl_label = "Create Test for Preview"
        bl_options = {"UNDO"}

        def execute(self, context):
            s = context.scene.tm_author
            if not current(s) or not s.expectation.strip():
                self.report(
                    {"WARNING"}, "Preview a tool and describe its expected result first"
                )
                return {"CANCELLED"}
            if __package__ == "tool_maker":
                from engineering.rules import interpret, verdict
                from engineering.measurements import measure as inspect
            else:
                from .engineering.rules import interpret, verdict
                from .engineering.measurements import measure as inspect
            try:
                assertion = interpret(s.expectation, s.port)
                if "metric" not in assertion:
                    raise ValueError(next(iter(assertion.values())))
                rule = dict(expectation=s.expectation, assertion=assertion)
                readings = inspect(s.preview)
                if assertion["metric"] == "changed":
                    rule["reference"] = readings["geometry_hash"]
                    readings["changed"] = 0
                result = verdict(rule, readings)
            except (RuntimeError, ValueError, OSError) as error:
                self.report({"WARNING"}, str(error))
                return {"CANCELLED"}
            s.preview["engineering_rule"] = json.dumps(rule)
            s.message = f"{result['status']} • {assertion['metric']} {assertion['comparison']} {assertion['value']:g}, measured {result.get('observed','unknown')}"
            return {"FINISHED"}

    class TM_PT_author(Panel):
        bl_space_type = "VIEW_3D"
        bl_region_type = "UI"
        bl_category = "Blender²"
        bl_label = "Tool Maker"

        def draw(self, context):
            s = context.scene.tm_author
            layout = self.layout
            layout.prop(s, "a")
            layout.prop(s, "b", text="B for checks")
            layout.prop(s, "request")
            if s.history != "[]":
                layout.prop(s, "feedback", text="Reply or revise")
            layout.prop(s, "port")
            layout.operator("tm.generate")
            for line in textwrap.wrap(s.message, 34):
                layout.label(text=line)
            if not s.program:
                return
            p = json.loads(s.program)
            box = layout.box()
            if p["version"] == 2:
                box.label(text="A → separate mesh")
                for step in p["steps"]:
                    box.label(
                        text=step["op"]
                        + " "
                        + " ".join(f"{k} {v}" for k, v in step.items() if k != "op")
                    )
            else:
                box.label(text=f"Tolerance {p['tolerance_m']:g} m")
                for op in p["code"]:
                    box.label(text=op)
                box.label(
                    text=(
                        "World boxes only"
                        if p["code"][2] == "overlap"
                        else "Proximity only"
                    )
                )
            layout.operator("tm.preview")
            row = layout.row()
            row.enabled = current(s)
            if current(s):
                layout.prop(s, "expectation")
                layout.operator("tm.test_preview")
            row.operator("tm.share", icon="EXPORT")
            layout.label(text="Shares tool only. Inputs cleared.")

    classes = (
        TM_OT_engineering,
        TM_PT_engineering,
        TM_Settings,
        TM_OT_generate,
        TM_OT_preview,
        TM_OT_share,
        TM_OT_test,
        TM_PT_author,
    )


def register():
    for cls in classes:
        bpy.utils.register_class(cls)
    bpy.types.Scene.tm_author = bpy.props.PointerProperty(type=TM_Settings)


def unregister():
    del bpy.types.Scene.tm_author
    for cls in reversed(classes):
        bpy.utils.unregister_class(cls)
