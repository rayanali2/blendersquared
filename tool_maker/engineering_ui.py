"""Active-object controls. Keep proposals in transient state and rules on their owner."""

import json, textwrap
from pathlib import Path
import bpy
from bpy.props import StringProperty, EnumProperty

ACTIONS = dict(
    inspect="Inspect Tool",
    create="Create Test",
    remove="Remove Last Test",
    run="Run Checks",
    investigate="Investigate",
    view="View Failure",
    preview="Preview Repair",
    apply="Apply Verified Repair",
    save="Save Suite",
)


def suite(ob):
    return json.loads(ob.get("engineering_tests", "[]")) + (
        [json.loads(ob["engineering_rule"])] if "engineering_rule" in ob else []
    )


def describe(rows):
    return " • ".join(
        f"{r['status']} {r.get('metric','?')} {r.get('observed','?')}" for r in rows
    )


def act(context, task):
    if __package__ == "tool_maker":
        from engineering.inspect_tool import inspect_object
        from engineering.rules import interpret, save_rule
        from engineering.repair import inspect_candidate, apply_verified, propose_repair
    else:
        from .engineering.inspect_tool import inspect_object
        from .engineering.rules import interpret, save_rule
        from .engineering.repair import (
            inspect_candidate,
            apply_verified,
            propose_repair,
        )

    ob = context.active_object
    s = context.scene.tm_author
    if not ob or not ob.select_get() or ob.type != "MESH":
        raise ValueError("Select a mesh with a Geometry Nodes modifier")
    if task not in ("apply", "save", "view"):
        s.patch = ""
    if task == "remove":
        records = json.loads(ob.get("engineering_tests", "[]"))
        if records:
            records.pop()
            ob["engineering_tests"] = json.dumps(records)
        elif "engineering_rule" in ob:
            del ob["engineering_rule"]
        else:
            raise ValueError("No tests on this object")
        return f"{len(suite(ob))} tests remain on {ob.name}"
    if task == "inspect":
        data = inspect_object(ob, "live")
        controls = [
            p.name
            for m in ob.modifiers
            if m.type == "NODES" and m.node_group
            for p in m.node_group.interface.items_tree
            if getattr(p, "in_out", None) == "INPUT"
            and p.socket_type != "NodeSocketGeometry"
        ]
        return (
            f"{ob.name} • {len(data['graphs'])} graphs • {data['output']['faces']} faces. Inputs "
            + ", ".join(controls)
        )
    if task == "create":
        if not s.expectation.strip():
            raise ValueError("Describe the expected result")
        test = interpret(s.expectation, s.port)
        if "metric" not in test:
            raise ValueError(next(iter(test.values())))
        records = json.loads(ob.get("engineering_tests", "[]"))
        item = dict(expectation=s.expectation, assertion=test)
        if test["metric"] == "changed":
            item["reference"] = inspect_candidate(ob, [])["measurements"][
                "geometry_hash"
            ]
        if item not in records:
            records.append(item)
        ob["engineering_tests"] = json.dumps(records)
        s.patch = ""
        return f"Added {test['metric']} {test['comparison']} {test['value']:g} ± {test['tolerance']:g}"
    rules = suite(ob)
    if not rules:
        raise ValueError("Create a test for this object first")
    checks = [
        (
            dict(r["assertion"], reference=r["reference"])
            if r.get("reference")
            else r["assertion"]
        )
        for r in rules
    ]
    if task == "save":
        if not ob.modifiers or ob.modifiers[-1].type != "NODES":
            raise ValueError("Expected final Geometry Nodes modifier")
        path = Path(bpy.path.abspath(s.destination))
        if path.suffix != ".json":
            raise ValueError("Use a new .json file")
        binding = dict(object=ob.name, modifier=ob.modifiers[-1].name)
        output = [
            save_rule(
                r["expectation"],
                (
                    dict(binding, reference=r["reference"])
                    if r.get("reference")
                    else binding
                ),
                r["assertion"],
                context.scene.frame_current,
            )
            for r in rules
        ]
        with path.open("x") as f:
            json.dump(output, f, indent=2)
        return f"Saved {len(output)} checks for {ob.name} at frame {context.scene.frame_current}"
    if task == "apply":
        p = json.loads(s.patch)
        if p["checks"] != checks:
            raise ValueError("Tests changed")
        apply_verified(ob, p)
        s.patch = ""
        return "Applied • " + describe(p["after"]["checks"])
    rows = inspect_candidate(ob, checks)["checks"]
    if task == "run" or not any(x["status"] == "fail" for x in rows):
        return describe(rows)
    if task == "view":
        area = next(a for a in context.screen.areas if a.type == "VIEW_3D")
        with context.temp_override(
            area=area, region=next(r for r in area.regions if r.type == "WINDOW")
        ):
            bpy.ops.object.select_all(action="DESELECT")
            ob.select_set(True)
            bpy.ops.view3d.view_selected()
        return describe(rows)
    if (
        not ob.modifiers
        or ob.modifiers[-1].type != "NODES"
        or not ob.modifiers[-1].node_group
    ):
        raise ValueError("Expected a final Geometry Nodes modifier")
    s.patch = ""
    attempts = propose_repair(ob, checks)
    if not attempts or not attempts[-1]["verified"]:
        return f"No verified change in {len(attempts)} trials. " + describe(rows)
    p = attempts[-1]
    if task == "preview":
        s.patch = json.dumps(p)
    return f"{len(attempts)} trials. {describe(rows)} → {describe(p['after']['checks'])}. {p['changes']}"


class TM_OT_engineering(bpy.types.Operator):
    bl_idname = "tm.engineering"
    bl_label = "Engineering"
    bl_options = {"UNDO"}
    action: EnumProperty(items=[(k, v, v) for k, v in ACTIONS.items()])

    def execute(self, context):
        s = context.scene.tm_author
        try:
            s.finding = act(context, self.action)
        except (
            RuntimeError,
            ValueError,
            OSError,
            KeyError,
            TypeError,
            StopIteration,
            IndexError,
        ) as exc:
            s.finding = str(exc)
            self.report({"WARNING"}, s.finding)
            return {"CANCELLED"}
        return {"FINISHED"}


class TM_PT_engineering(bpy.types.Panel):
    bl_space_type = "VIEW_3D"
    bl_region_type = "UI"
    bl_category = "Blender²"
    bl_label = "Geometry Checks"
    bl_order = -1

    def draw(self, context):
        s = context.scene.tm_author
        layout = self.layout
        layout.label(
            text=(
                context.active_object.name if context.active_object else "Select a mesh"
            )
        )
        try:
            records = suite(context.active_object) if context.active_object else []
            for record in records:
                test = record["assertion"]
                layout.label(
                    text=f"{test['metric']} {test['comparison']} {test['value']:g} ± {test['tolerance']:g}"
                )
        except (TypeError, AttributeError, ValueError, KeyError):
            layout.label(text="Unreadable saved rule", icon="ERROR")
            return
        for k, v in ACTIONS.items():
            if k == "remove" and not records:
                continue
            if k == "create":
                layout.prop(s, "expectation", text="")
                layout.prop(s, "port")
            if k == "save":
                layout.prop(s, "destination", text="")
            if k == "apply" and (
                not s.patch
                or not context.active_object
                or json.loads(s.patch)["object"] != context.active_object.name
            ):
                continue
            layout.operator("tm.engineering", text=v).action = k
        for line in textwrap.wrap(s.finding, 32):
            layout.label(text=line)
