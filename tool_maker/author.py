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
