"""Portable test contracts. Interpreter output is a proposal until validated."""

import math
import re
from tool_maker.author import Planner, choices, obj

COUNTS = (
    "vertices",
    "faces",
    "components",
    "nonfinite_count",
    "missing_dependencies",
    "duplicate_centers",
    "intersections",
    "empty",
    "changed",
)
DISTANCES = ("min_center_distance", "extent_x", "extent_y", "extent_z")
DISTANCES += tuple(prefix + axis for prefix in ("min_", "max_") for axis in "xyz")
REGISTRY = {
    name: dict(
        input="bound mesh",
        output="integer" if name in COUNTS else "metres",
        backend="evaluated Blender mesh",
        requires="finite geometry unless checking validity",
        failure="inconclusive",
    )
    for name in COUNTS + DISTANCES
}
OPS = ("==", "<=", ">=")
FORM = obj(
    metric=choices([*REGISTRY, "clarify", "unsupported"]),
    comparison=choices(OPS),
    value={"type": "number"},
    tolerance={"type": "number"},
)
PROMPT = """Interpret a single Blender test. Use one metric. vertices and faces are counts.
components counts connected mesh islands. duplicate_centers counts excess coincident island centers.
min_center_distance is minimum spacing between island bounding box centers.
extent_x, extent_y, extent_z are world width, depth and height in metres.
missing_dependencies and nonfinite_count count defects. intersections counts overlapping box pairs.
empty and changed are binary indicators (1 means empty or changed). Convert cm /100, mm /1000.
Use == for exactly, <= for caps, >= for minimums. Use zero tolerance unless explicitly given.
Use clarify for missing thresholds and unsupported for an unavailable metric."""


def validate(test):
    if not isinstance(test, dict) or set(test) != {
        "metric",
        "comparison",
        "value",
        "tolerance",
    }:
        raise ValueError("Malformed assertion")
    if test["metric"] not in REGISTRY or test["comparison"] not in OPS:
        raise ValueError("Unknown metric or comparison")
    for field in ("value", "tolerance"):
        x = test[field]
        if (
            type(x) not in (int, float)
            or not math.isfinite(x)
            or (x < 0 and (field == "tolerance" or test["metric"] not in DISTANCES[4:]))
        ):
            raise ValueError("Expected a finite non-negative limit")
        if test["metric"] in COUNTS and int(x) != x:
            raise ValueError("Count limits must be integral")
    return test


def interpret(request, port=18097):
    model = Planner(request, [], {}, port=port)
    rule = model.infer(PROMPT, dict(expectation=request), FORM, "assertion")
    if rule["metric"] == "clarify":
        return {"question": "What numerical limit and units should this test use?"}
    if rule["metric"] == "unsupported":
        return {"gap": "No registered measurement matches the expectation"}
    # Bind explicit numeric literals before treating a model proposal as executable.
    text = re.sub(r"(?<=\d),(?=\d{3}\b)", "", request.lower())
    numbers = re.findall(
        r"(?<![a-z0-9.])([+-]?\d*\.?\d+)\s*(millimeters?|millimetres?|centimeters?|centimetres?|metres?|meters?|mm|cm|m)?\b",
        text,
    )
    if not numbers:
        if rule["value"] not in (0, 1):
            return {"question": "What numerical limit should I check?"}
    elif len(numbers) > 2 or (
        len(numbers) == 2 and not re.search(r"tolerance|±|plus or minus|\+/-", text)
    ):
        return {"question": "Which single limit should this rule check?"}
    else:
        rule["tolerance"] = 0
        for field, (amount, unit) in zip(("value", "tolerance"), numbers):
            if unit and rule["metric"] in COUNTS:
                return {"question": "Is this a count or a distance?"}
            factor = (
                0.001
                if unit.startswith(("mm", "milli"))
                else 0.01 if unit.startswith(("cm", "centi")) else 1
            )
            rule[field] = float(amount) * factor
    return validate(rule)


def save_rule(request, binding, test, frame=1):
    return dict(
        schema=1,
        expectation=request,
        binding=binding,
        assertion=validate(test),
        when={"frame": frame},
        evidence=["value", "geometry_hash"],
        environment={"blender": "4.5.17", "build": "2f5ec98689b8"},
    )


def verdict(rule, readings):
    test = validate(rule["assertion"])
    observed = readings.get(test["metric"])
    if observed is None or not math.isfinite(observed):
        return dict(status="inconclusive", reason="Measurement unavailable")
    delta = observed - test["value"]
    tol = test["tolerance"]
    passed = {"==": abs(delta) <= tol, "<=": delta <= tol, ">=": delta >= -tol}[
        test["comparison"]
    ]
    return dict(
        status="pass" if passed else "fail",
        metric=test["metric"],
        observed=observed,
        expected=test,
        geometry_hash=readings.get("geometry_hash"),
    )
