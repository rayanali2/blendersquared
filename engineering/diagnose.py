"""Investigate the measured Array defect in an isolated 5.3.1 process."""

import json
from pathlib import Path
import sys
import bpy

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
from engineering.find_worker import sample, collides
from tool_maker.author import Planner, choices, obj


def upstream(group):
    stack = [n for n in group.nodes if n.type == "GROUP_OUTPUT" and n.is_active_output]
    seen = set()
    while stack:
        node = stack.pop()
        if node.name in seen:
            continue
        seen.add(node.name)
        for socket in node.inputs:
            stack.extend(link.from_node for link in socket.links if link.is_valid)
    return {
        n.name: n.type
        for n in group.nodes
        if n.name in seen
        and n.type
        in (
            "SAMPLE_CURVE",
            "RESAMPLE_CURVE",
            "INPUT_SPLINE_CYCLIC",
            "INSTANCE_ON_POINTS",
        )
    }


def projected(points, plane):
    return [[round(point["XYZ".index(axis)], 5) for axis in plane] for point in points]


def investigate(ob):
    mod = ob.modifiers[0]
    guide = mod.properties.inputs.Socket_27.value
    spline = guide.data.splines[0]
    if (
        len(guide.data.splines) != 1
        or not spline.use_cyclic_u
        or mod.properties.inputs.Socket_35.value
    ):
        return dict(
            status="uncertain",
            reason="Expected one cyclic guide with Per Curve disabled",
        )
    groups = json.loads(
        (
            Path(__file__).resolve().parents[1] / "regression/cases/third.json"
        ).read_text()
    )
    if mod.node_group.name != groups["old"]:
        return dict(status="uncertain", reason="Unrecognized graph revision")
    before = sample(ob, mod, groups["old"])
    if not collides(before):
        return dict(status="uncertain", reason="No coincident centers")
    info = dict(
        schema=1,
        object=ob.name,
        guide=guide.name,
        source=before,
        controls=dict(closed=True, per_curve=False, count=len(before)),
        upstream=upstream(mod.node_group),
        experiments=[],
        views={},
    )
    planner = Planner("Investigate coincident centers", [], {}, port=18097)
    pending = ["toggle_closure", "toggle_per_curve", "change_count"]
    while pending:
        plan = planner.infer(
            "Investigate placement. Choose one remaining intervention. Request a projection of centers for comparison.",
            dict(observations=info, remaining=pending),
            obj(action=choices(pending), plane=choices(["XY", "YZ", "XZ"])),
            "probe",
        )
        action = plan["action"]
        pending.remove(action)
        plane = plan["plane"]
        info["views"][plane] = projected(before, plane)
        target, key, value = {
            "toggle_closure": (spline, "use_cyclic_u", False),
            "toggle_per_curve": (mod.properties.inputs.Socket_35, "value", True),
            "change_count": (mod.properties.inputs.Socket_5, "value", len(before) + 1),
        }[action]
        saved = getattr(target, key)
        try:
            setattr(target, key, value)
            guide.update_tag()
            points = sample(ob, mod, groups["old"])
            info["experiments"].append(
                dict(
                    action=action,
                    positions=points,
                    duplicates=collides(points),
                    view=projected(points, plane),
                    plane=plane,
                )
            )
        finally:
            setattr(target, key, saved)
            guide.update_tag()
        assert sample(ob, mod, groups["old"]) == before
    info["interpretation"] = planner.infer(
        "Which hypothesis do the experiments support? Consider which interventions remove duplicates.",
        info,
        obj(cause=choices(["cyclic sampling", "count alone", "uncertain"])),
        "diagnose",
    )
    observations = {r["action"]: r["duplicates"] for r in info["experiments"]}
    supported = observations == dict(
        toggle_closure=False, toggle_per_curve=False, change_count=True
    )
    info["status"] = (
        "narrowed"
        if supported and info["interpretation"]["cause"] == "cyclic sampling"
        else "uncertain"
    )
    info["usage"] = [a["usage"] for a in planner.attempts]
    return info


if __name__ == "__main__":
    report = investigate(bpy.context.scene.objects["Cyclic"])
    Path(sys.argv[-1]).write_text(json.dumps(report, indent=2))
    print("DIAGNOSIS", report["status"])
