"""Local program generation. No scene data or Python code crosses this boundary."""

from .contract import validate

if __package__ == "tool_maker":  # Repository checkout
    from scene_computer.extension.planner import Planner, choices, obj
else:  # Installed Blender extension
    from .scene_computer.extension.planner import Planner, choices, obj


SYSTEM = """Compile a read-only spatial check into a Tool Maker version 1 program.
Two collection inputs A and B. No names in the program. Choose the feature instruction independently for each input. Either A or B may be a mesh collection or a curve collection.
Write code in execution order:
1. Extract A features. bounds = world axis-aligned bounding boxes of meshes, vertices = mesh points or individual sites, tips = ends of open splines (curves). Compare distances between sites and spline ends using vertices, tips and nearest. Never use bounding boxes for point distances.
2. Extract B features using the same instruction vocabulary.
3. Choose a predicate. overlap compares bounds with bounds ONLY. Fails for penetration exceeding tolerance on all axes, including containment. These are conservative boxes, never exact solids. Volumes must be supplied by the user.
nearest compares points with points (vertices or tips). Every required location goes in A, available matches in B. Fail for no match within tolerance, review multiple matches.
4. Use evidence="if_fail_highlight" by default for visible evidence. Use "none" if report-only requested.
5. Always finish with report.
Set tolerance_m in metres, 0 through 10. Divide mm by 1000 and cm by 100. Touching allowed means zero penetration tolerance.
If the request lacks a distance or asks for unsupported operations, return only a question clarifying the limitation. Never substitute a different check."""


FORM = {"oneOf": [
    obj(version={"const": 1}, tolerance_m={"type": "number"},
        extract_a=features, extract_b=features, predicate={"const": predicate},
        evidence=choices(["if_fail_highlight", "none"]), finish={"const": "report"})
    for features, predicate in ((choices(["vertices", "tips"]), "nearest"),
                                (choices(["bounds"]), "overlap"))
] + [
    obj(question={"type": "string"}),
]}


def assemble(result):
    if type(result) is not dict or set(result) != set(FORM["oneOf"][0]["properties"]):
        raise ValueError("Expected exactly the Tool Maker instructions")
    program = {k: result[k] for k in ("version", "tolerance_m")}
    code = [result[k] for k in ("extract_a", "extract_b", "predicate")]
    for slot, feature in zip(("a", "b"), code):
        program[slot] = "curve" if feature == "tips" else "mesh"
    if result["evidence"] == "if_fail_highlight":
        code.extend(["if_fail", "highlight"])
    elif result["evidence"] != "none":
        raise ValueError("Unknown conditional")
    program["code"] = code + [result["finish"]]
    return validate(program)


def generate(request, port=8097):
    """Return a validated dict, or raise ValueError without touching the scene."""
    planner = Planner(request, [], {}, port=port)
    context = {"request": request}
    for attempt in range(2):
        try:
            result = planner.infer(SYSTEM, context, FORM, "tool_program")
        except (IndexError, KeyError, TypeError) as exc:
            raise ValueError("Malformed local model response") from exc
        if isinstance(result, dict) and set(result) == {"question"}:
            raise ValueError(str(result["question"])[:240] or "Clarify the check and distance")
        try:
            return assemble(result)
        except ValueError as exc:
            if attempt:
                raise
            context.update(rejected=result, error=str(exc))


def check_inputs(program, a, b):
    from .contract import MAX_OBJECTS
    for slot, collection in (("a", a), ("b", b)):
        label = slot.upper()
        if not collection or collection.children or not 1 <= len(collection.objects) <= MAX_OBJECTS:
            raise ValueError(f"{label} needs a flat collection with 1–{MAX_OBJECTS} objects")
        kind = validate(program)[slot].upper()
        if any(o.type != kind for o in collection.objects):
            raise ValueError(f"{label} requires only {kind} objects")
    if set(a.objects).intersection(b.objects):
        raise ValueError("Use different objects for A and B")


def share(obj, filepath, include_inputs=False):
    """Export the editable graph. Only trusted sample builders opt in to source data."""
    import bpy
    import json
    from pathlib import Path

    target = Path(bpy.path.abspath(str(filepath))).resolve()
    if target.suffix.lower() != ".blend" or not target.parent.is_dir():
        raise ValueError("Choose an existing directory and a .blend filename")
    if target.exists():
        raise ValueError("Choose a new filename to avoid overwriting existing work")
    program = validate(json.loads(obj["tm_program"]))
    source = obj.modifiers[0]
    group = source.node_group
    sockets = group.interface.items_tree
    keys = {k: sockets[k].identifier for k in ("A", "B", "Tolerance m", "Metres per unit", "Monitor")}
    a, b = (source[keys[k]] for k in ("A", "B"))
    check_inputs(program, a, b)
    import math
    if not math.isclose(source[keys["Metres per unit"]], bpy.context.scene.unit_settings.scale_length, rel_tol=1e-6):
        raise ValueError("Units changed. Preview the program again before sharing")
    if not math.isclose(source[keys["Tolerance m"]], program["tolerance_m"], abs_tol=1e-6):
        raise ValueError("Tolerance changed. Preview the program again before sharing")
    scene = bpy.data.scenes.new("Blender² • Tool")
    mesh = bpy.data.meshes.new("Report carrier")
    copy = bpy.data.objects.new("Blender² • Check", mesh)
    try:
        scene.unit_settings.scale_length = source[keys["Metres per unit"]]
        if include_inputs:
            for collection in (a, b):
                scene.collection.children.link(collection)
        scene.collection.objects.link(copy)
        copy.lock_location = copy.lock_rotation = copy.lock_scale = (True, True, True)
        copy.show_in_front = True
        copy["tm_program"] = json.dumps(program)
        mod = copy.modifiers.new("Bind A and B • Spatial computer", "NODES")
        mod.node_group = group
        for name, key in keys.items():
            if name not in ("A", "B") or include_inputs:
                mod[key] = source[key]
        layer = scene.view_layers[0]
        layer.update()
        layer.objects.active = copy
        copy.select_set(True, view_layer=layer)
        bpy.data.libraries.write(str(target), {scene}, compress=True)
    finally:
        bpy.data.scenes.remove(scene)
        bpy.data.objects.remove(copy)
        bpy.data.meshes.remove(mesh)
    return target
