"""Portable test contracts. Interpreter output is a proposal until validated."""

from decimal import Decimal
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
PROMPT = """Translate an artist's requirement into the condition for PASSING a geometry check.
Return the allowed range, never the alarm condition. Examples of logic:
Report excess or reject larger -> <=. Warn if too small or closer -> >=.
A nonempty mesh requires vertices >= 1. A numerical budget is an inclusive upper limit.
Count metrics: faces (polygons), vertices (verts), components (connected pieces or islands).
nonfinite_count == 0 means all coordinates finite, no infinity or NaN.
missing_dependencies == 0 means no missing external files or required inputs.
duplicate_centers == 0 means unique island centroids. min_center_distance is minimum spacing between centroids.
intersections counts overlapping box pairs. changed is 1 for modified geometry.
extent_x, extent_y and extent_z are world width, depth and height in metres.
min_x/y/z and max_x/y/z refer to world coordinates, never dimensions.
Convert units. Use == for exact. Default tolerance zero. Use clarify for vague limits or unsupported for unavailable metrics."""

SMALL = "zero one two three four five six seven eight nine ten eleven twelve thirteen fourteen fifteen sixteen seventeen eighteen nineteen".split()
WORDS = {word: i for i, word in enumerate(SMALL)}
WORDS.update(
    {
        word: i * 10
        for i, word in enumerate(
            "twenty thirty forty fifty sixty seventy eighty ninety".split(), 2
        )
    }
)
WORDS.update(hundred=100, thousand=1000)


def digits(text):
    def replace(match):
        total = part = 0
        for word in re.split(r"[ -]+", match.group()):
            n = WORDS[word]
            if n == 100:
                part = max(1, part) * 100
            elif n == 1000:
                total += max(1, part) * 1000
                part = 0
            else:
                part += n
        return str(total + part)

    word = "(?:" + "|".join(WORDS) + ")"
    return re.sub(r"\b" + word + "(?:[ -]+" + word + r")*\b", replace, text)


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


# Keep interpretation and acceptance separate. These are evidence requirements
# for model-selected measurements. No match can generate a test by itself.
EVIDENCE = {
    "vertices": r"vert(?:ex|ices|s)?|points?|empty|nonempty",
    "faces": r"faces?|polys?|polygons?|facets?",
    "components": r"components?|islands?|pieces?|parts?|connected|disconnected|shells?|chunks?|connectedness",
    "nonfinite_count": r"finite|nonfinite|infinite|infinities|infinity|nan|inf|nonfinite|numerical",
    "missing_dependencies": r"dependenc\w+|missing|unresolved|references?|files?|resources?|assets?|links?|inputs?|fonts?|textures?",
    "duplicate_centers": r"cent(?:er|re|roid)(?:s|ed|d)?|coincident|duplicate\w*|coincide\w*",
    "min_center_distance": r"cent(?:er|re|roid)(?:s|ed|d)?|spacing|clearance|apart|gap|distance|separation",
    "intersections": r"overlap\w*|intersect\w*|colli\w*|penetrat\w*|interior\w*|contact",
    "empty": r"empty|nonempty|nothing|geometry",
    "changed": r"chang\w*|same|match\w*|differ\w*|identical",
}
for axis, dimension in zip("xyz", ("width|wide", "depth|deep", "height|tall")):
    EVIDENCE["extent_" + axis] = axis + "|" + dimension
    for prefix in ("min_", "max_"):
        EVIDENCE[prefix + axis] = axis


def grounded(metric, text):
    if not re.search(r"\b(?:" + EVIDENCE[metric] + r")\b", text):
        return False
    if metric in DISTANCES[4:] and re.search(
        r"\b(span|extent|dimension|width|depth|height|size|length)\b", text
    ):
        return False
    if metric in DISTANCES[4:]:
        side = (
            r"minimum|min|lowest|leftmost|bottom|smallest|lower bound"
            if metric.startswith("min_")
            else r"maximum|max|highest|rightmost|top|largest|upper bound"
        )
        if not re.search(r"\b(?:" + side + r")\b", text):
            return False
    if metric in ("min_center_distance", "duplicate_centers") and re.search(
        r"bounding[ -]box|aabb", text
    ):
        return False
    if metric in ("vertices", "components") and re.search(
        r"\b(centroids?|centers?|centres?|nan|finite)\b", text
    ):
        return False
    return True


def interpret(request, port=18097):
    request = digits(request.lower())
    model = Planner(request, [], {}, port=port)
    rule = model.infer(PROMPT, dict(expectation=request), FORM, "assertion")
    return bind_proposal(request, rule)


def bind_proposal(request, proposal):
    """Bind and verify a model proposal. Also usable by offline safety tests."""
    rule = dict(proposal)
    if rule["metric"] == "clarify":
        return {"question": "What numerical limit and units should this test use?"}
    if rule["metric"] == "unsupported":
        return {"gap": "No registered measurement matches the expectation"}
    # Bind explicit numeric literals before treating a model proposal as executable.
    text = re.sub(r"(?<=\d),(?=\d{3}\b)", "", request.lower())
    if not grounded(rule["metric"], text):
        return {
            "question": f"I cannot confirm {rule['metric']} from the request. Which quantity should I measure?"
        }
    numbers = re.findall(
        r"(?<![a-z0-9.])([+-]?\d*\.?\d+)\s*(millimeters?|millimetres?|centimeters?|centimetres?|metres?|meters?|mm|cm|m)?\b",
        text,
    )
    defect = rule["metric"] in {
        "nonfinite_count",
        "duplicate_centers",
        "missing_dependencies",
        "intersections",
    }
    alarm = re.search(
        r"\b(reject\w*|warn\w*|alarm|alert|flag\w*|fail\w*|tell me|report|issue|error|invalid|forbid|disallow|violation|unacceptable)\b",
        text,
    )
    deviation = re.search(
        r"tolerance|±|plus or minus|give or take|\+/-|differ\w* from|deviat\w* from",
        text,
    )
    if not deviation:
        numbers = list(dict.fromkeys(numbers))
    if (
        rule["metric"] in ("vertices", "empty")
        and alarm
        and "empty" in text
        and not numbers
        and "not empty" not in text
    ):
        rule.update(metric="vertices", value=1, tolerance=0, comparison=">=")
    # Quantifiers such as "no two" describe pairs, not the acceptance limit.
    if (
        defect
        and re.search(r"\b(no|none|any|each|unique|never|every|without)\b", text)
        and (not numbers or numbers == [("0", "")] or "no 2 " in text)
    ):
        rule.update(value=0, tolerance=0, comparison="==")
        numbers = []
    if (
        rule["metric"] in ("vertices", "faces", "components")
        and numbers == [("0", "")]
        and alarm
        and not re.search(r"more|above|over|greater|exceed", text)
    ):
        rule.update(value=1, tolerance=0, comparison=">=")
        numbers = []
    if (
        rule["metric"] == "min_center_distance"
        and len(numbers) > 1
        and sum(bool(u) for _, u in numbers) == 1
        and not deviation
    ):
        numbers = [(x, u) for x, u in numbers if u]
    if not numbers:
        if rule["value"] not in (0, 1):
            return {"question": "What numerical limit should I check?"}
    elif len(numbers) > 2 or (len(numbers) == 2 and not deviation):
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
            rule[field] = float(Decimal(amount) * Decimal(str(factor)))
    # Validate polarity and dimensional consistency of an alarm phrased as a forbidden inequality.
    if alarm and not re.search(r"\b(no|not) (more|less|fewer|greater) than", text):
        if re.search(
            r"\b(more than|above|exceed\w*|over|greater than|larger than|higher than|beyond)\b",
            text,
        ):
            rule["comparison"] = "<="
        elif re.search(
            r"\b(less than|below|under|fewer than|closer(?: together)? than|shorter than|smaller than|nearer than)\b",
            text,
        ):
            rule["comparison"] = ">="
    # Direction contradictions require clarification even for a schema-valid proposal.
    if not deviation and not alarm:
        lower = re.search(
            r"\b(at least|no fewer than|no less than|minimum of|or more)\b", text
        )
        upper = re.search(
            r"\b(at most|no more than|no greater than|maximum of|or fewer)\b", text
        )
        if lower and upper:
            return {"question": "Which bound should I check first?"}
        if lower or upper:
            rule["comparison"] = ">=" if lower else "<="
    if len(numbers) == 2 and deviation:
        rule["comparison"] = "=="
    if rule["metric"] != "nonfinite_count" and re.search(
        r"\b(finite|nonfinite|infinite|infinity|nan)\b", text
    ):
        return {"question": "Should I require zero nonfinite coordinates?"}
    if (
        rule["metric"] in COUNTS + DISTANCES[:4]
        and rule["comparison"] == ">="
        and rule["value"] <= rule["tolerance"]
    ):
        return {
            "question": "This condition would accept every nonnegative value. What minimum should pass?"
        }
    if defect and (
        rule["comparison"] == ">=" or (rule["comparison"] == "==" and rule["value"] > 0)
    ):
        return {
            "question": "This would require defects to pass. What is the maximum allowed count?"
        }
    if defect and not numbers and (rule["comparison"] != "==" or rule["value"] != 0):
        return {"question": "How many defects are allowed?"}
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
    lo = test["value"] - test["tolerance"]
    hi = test["value"] + test["tolerance"]
    passed = {"==": lo <= observed <= hi, "<=": observed <= hi, ">=": observed >= lo}[
        test["comparison"]
    ]
    return dict(
        status="pass" if passed else "fail",
        metric=test["metric"],
        observed=observed,
        expected=test,
        geometry_hash=readings.get("geometry_hash"),
    )
