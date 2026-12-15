"""Offline rule replay in a dedicated Blender process."""

from pathlib import Path
import hashlib
import json
import sys
import bpy

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
from engineering.measurements import measure
from engineering.rules import verdict


def replay(rule, revision):
    try:
        if (
            not isinstance(rule, dict)
            or type(rule.get("schema")) is not int
            or not isinstance(rule.get("binding"), dict)
            or not isinstance(rule.get("when"), dict)
            or set(rule["when"]) != {"frame"}
            or type(rule["when"]["frame"]) is not int
            or rule.get("evidence") != ["value", "geometry_hash"]
        ):
            raise ValueError("Invalid rule or unsupported conditions")
        if rule["schema"] != 1 or rule["environment"] != dict(
            blender=bpy.app.version_string.split()[0], build=bpy.app.build_hash.decode()
        ):
            raise ValueError("Unsupported rule version or Blender build")
        binding = rule["binding"]
        if binding.get("modifier"):
            target = bpy.context.scene.objects[binding["object"]]
            mod = target.modifiers[binding["modifier"]]
            if (
                mod.type != "NODES"
                or not mod.node_group
                or not mod.show_viewport
                or "revision" in binding
            ):
                raise ValueError("Expected a named Geometry Nodes candidate")
        elif binding["revision"] != revision:
            raise ValueError("Different source revision")
        ob = bpy.context.scene.objects[binding["object"]]
        bpy.context.scene.frame_set(rule["when"]["frame"])
        if bpy.context.scene.frame_current != rule["when"]["frame"]:
            raise ValueError("Unsupported frame")
        evaluated = ob.evaluated_get(bpy.context.evaluated_depsgraph_get())
        if any(
            w.type == "ERROR"
            for m in evaluated.modifiers
            for w in getattr(m, "node_warnings", [])
        ):
            raise ValueError("Modifier failed evaluation")
        result = measure(ob, binding.get("reference"))
        return dict(verdict(rule, result), measurements=result, object=ob.name)
    except (KeyError, TypeError, ValueError, RuntimeError, OverflowError) as error:
        return dict(status="inconclusive", reason=str(error))


if __name__ == "__main__":
    source, target = sys.argv[-2:]
    revision = hashlib.sha256(Path(bpy.data.filepath).read_bytes()).hexdigest()
    try:
        rules = json.loads(Path(source).read_text())
        if isinstance(rules, dict):
            rules = [rules]
        if not isinstance(rules, list) or not rules:
            raise ValueError("Empty or malformed suite")
        rows = [replay(rule, revision) for rule in rules]
    except (OSError, ValueError) as error:
        rows = [dict(status="inconclusive", reason=str(error))]
    Path(target).write_text(
        json.dumps(dict(schema=1, revision=revision, results=rows), indent=2)
    )
    print("RULES", [row["status"] for row in rows])
