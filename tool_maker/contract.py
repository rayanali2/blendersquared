"""Tool Maker ABI 1. JSON only. Never resolve scene names from model output."""

import math

OPS = {
    "bounds": 1,
    "vertices": 2,
    "tips": 3,
    "overlap": 4,
    "nearest": 5,
    "if_fail": 6,
    "highlight": 7,
    "report": 8,
}
MAX_OBJECTS = 8
MAX_SITES = 64
PASS, FAIL, REVIEW = 0, 1, 2
EXAMPLES = [
    dict(
        version=1,
        a="mesh",
        b="mesh",
        tolerance_m=0.01,
        code=["bounds", "bounds", "overlap", "if_fail", "highlight", "report"],
    ),
    dict(
        version=1,
        a="mesh",
        b="curve",
        tolerance_m=0.1,
        code=["vertices", "tips", "nearest", "if_fail", "highlight", "report"],
    ),
]


def validate(p):
    if type(p) == dict and type(p.get("version")) == int and p["version"] == 2:
        return validate_mesh(p)

    def require(ok, why):
        if not ok:
            raise ValueError(why)

    require(
        type(p) is dict and set(p) == set(EXAMPLES[0]),
        "Unknown fields or missing parameters",
    )
    require(type(p["version"]) is int and p["version"] == 1, "Expected version 1")
    t = p["tolerance_m"]
    require(
        type(t) in (int, float) and 0 <= t <= 10 and math.isfinite(t),
        "Use metres in [0,10]",
    )
    code = p["code"]
    require(
        type(code) is list
        and 4 <= len(code) <= 6
        and all(type(op) is str and op in OPS for op in code),
        "Opcode or instruction budget",
    )
    for role, op in zip(("a", "b"), code):
        require(
            op in ("bounds", "vertices", "tips")
            and p[role] == ("curve" if op == "tips" else "mesh"),
            "Feature and slot types disagree",
        )
    test = "overlap" if code[:2] == ["bounds", "bounds"] else "nearest"
    require(
        code[2] == test and (test == "overlap" or "bounds" not in code[:2]),
        "Incompatible predicate",
    )
    require(
        code[3:] in (["report"], ["if_fail", "highlight", "report"]),
        "Expected report or conditional evidence then report",
    )
    return p


# Mesh -> mesh operations, with an optional vector parameter in metres.
MESH_OPS = {"envelope": (9, False), "translate": (10, True), "duplicate": (11, True)}


def validate_mesh(p):
    if set(p) != {"version", "input", "steps"} or p["input"] != "A":
        raise ValueError("Expected a mesh stream from A")
    if type(p["steps"]) != list or not 1 <= len(p["steps"]) <= 4:
        raise ValueError("Use one to four mesh operations")
    if any(
        type(s) == dict and type(s.get("op")) == str and s["op"] in PROCEDURAL
        for s in p["steps"]
    ):
        return validate_curve(p)
    for step in p["steps"]:
        if (
            type(step) != dict
            or type(step.get("op")) != str
            or step["op"] not in MESH_OPS
        ):
            raise ValueError("Unknown mesh operation")
        if not MESH_OPS[step["op"]][1]:
            if set(step) != {"op"}:
                raise ValueError("Envelope takes no arguments")
            continue
        v = step.get("offset_m")
        if (
            set(step) != {"op", "offset_m"}
            or type(v) != list
            or len(v) != 3
            or any(type(x) not in (int, float) or not -10000 <= x <= 10000 for x in v)
            or not any(v)
        ):
            raise ValueError("Expected nonzero XYZ displacement in metres")
    return p


# Opcode, input stream, output stream, control, lower and upper bound.
PROCEDURAL = {
    "sample": (12, "curve", "sites", "count", 2, 128),
    "above": (13, "sites", "sites", "min_z_m", -1000, 1000),
    "blocks": (14, "sites", "mesh", "size_m", 0.001, 100),
    "pipe": (15, "curve", "mesh", "radius_m", 0.001, 100),
    "lift": (16, "mesh", "mesh", "height_m", -1000, 1000),
    "hull_box": (17, "mesh", "mesh", "padding_m", 0, 100),
    "below": (18, "sites", "sites", "max_z_m", -1000, 1000),
}
MESH_OPS.update({op: (spec[0], False) for op, spec in PROCEDURAL.items()})


def validate_curve(program):
    stream = "curve"
    for step in program["steps"]:
        if (
            type(step) != dict
            or type(step.get("op")) != str
            or step["op"] not in PROCEDURAL
        ):
            raise ValueError("Unknown curve instruction")
        _, before, after, key, lo, hi = PROCEDURAL[step["op"]]
        if stream != before or set(step) != {"op", key}:
            raise ValueError("Invalid stream or instruction parameters")
        value = step[key]
        if (
            type(value) not in (float, int)
            or not lo <= value <= hi
            or (key == "count" and type(value) != int)
        ):
            raise ValueError(f"Use {key} between {lo} and {hi}")
        stream = after
    if stream == "curve":
        raise ValueError("Consume the curve")
    return program
