"""Blender² Tool Maker author controls. The recipient uses the stock modifier."""
import json
try:
    import bpy
except ImportError:
    bpy = None


if bpy:
    from bpy.props import StringProperty, PointerProperty, IntProperty
    from bpy.types import Operator, Panel, PropertyGroup
    from bpy_extras.io_utils import ExportHelper
    from .author import generate, share, check_inputs
    from .contract import validate

    def reset_program(self, context):
        self.program = ""

    class TM_Settings(PropertyGroup):
        request: StringProperty(name="Check", maxlen=1000, options={"SKIP_SAVE"}, update=reset_program)
        port: IntProperty(name="Local port", default=8097, min=1024, max=65535)
        a: PointerProperty(name="A", type=bpy.types.Collection)
        b: PointerProperty(name="B", type=bpy.types.Collection)
        program: StringProperty(options={"SKIP_SAVE"})
        preview: PointerProperty(type=bpy.types.Object)

    class TM_OT_generate(Operator):
        bl_idname = "tm.generate"
        bl_label = "Generate with local model"
        bl_description = "Send only your description to llama.cpp on this computer"

        def execute(self, context):
            s = context.scene.tm_author
            s.program = ""
            try:
                s.program = json.dumps(generate(s.request, port=s.port))
            except ValueError as error:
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
            self.report({"INFO"}, "Tool saved. Bind A and B in the modifier")
            return {"FINISHED"}

    class TM_PT_author(Panel):
        bl_space_type = "VIEW_3D"
        bl_region_type = "UI"
        bl_category = "Blender²"
        bl_label = "Tool Maker"

        def draw(self, context):
            s = context.scene.tm_author
            layout = self.layout
            layout.prop(s, "request")
            layout.prop(s, "port")
            layout.operator("tm.generate")
            if not s.program:
                layout.label(text="Include distance and units.")
                return
            p = json.loads(s.program)
            code = p["code"]
            box = layout.box()
            box.label(text=f"{code[2].title()} · {p['tolerance_m']:g} m")
            for i, key in enumerate(("a", "b")):
                box.label(text=f"{key.upper()}   {p[key]} → {code[i]}")
                box.prop(s, key, text="")
            box.label(text=" → ".join(code[3:]))
            if code[2] == "overlap":
                box.label(text="World boxes only", icon="INFO")
            else:
                box.label(text="Proximity only. Isolate B.", icon="INFO")
            layout.operator("tm.preview")
            row = layout.row()
            row.enabled = current(s)
            row.operator("tm.share", icon="EXPORT")
            layout.label(text="Shares tool only. Inputs cleared.")

    classes = (TM_Settings, TM_OT_generate, TM_OT_preview, TM_OT_share, TM_PT_author)


def register():
    for cls in classes:
        bpy.utils.register_class(cls)
    bpy.types.Scene.tm_author = bpy.props.PointerProperty(type=TM_Settings)


def unregister():
    del bpy.types.Scene.tm_author
    for cls in reversed(classes):
        bpy.utils.unregister_class(cls)
