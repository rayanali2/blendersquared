"""Blender² tool contract 1. SI metres, world frame, handles scoped to one revision."""

import math

VERSION = "B2/1"
NATIVE = (
    "invalid",
    "inspect",
    "split",
    "snap",
    "weld",
    "accept",
    "refuse",
    "base",
    "sides",
    "ends",
    "prune",
)
HOST = (
    "list",
    "inspect",
    "measure",
    "box",
    "duplicate",
    "move",
    "scale",
    "join",
    "prune",
    "weld",
    "snap",
    "split",
    "verify",
    "accept",
    "refuse",
    "bevel",
    "color",
)
FIELDS = ("op", "target", "other", "vector", "value")
SCHEMA = {
    "type": "object",
    "properties": {
        "op": {"type": "string", "enum": list(HOST)},
        "target": {"type": "integer", "minimum": 0, "maximum": 16},
        "other": {"type": "integer", "minimum": 0, "maximum": 16},
        "vector": {"type": "array", "items": {"type": "number"}, "minItems": 3, "maxItems": 3},
        "value": {"type": "number"},
    },
    "required": list(FIELDS),
    "additionalProperties": False,
}


def check(ok, code="INVALID_ARGUMENT"):
    if not ok:
        raise ValueError(code)


def num(x, low, high):
    return type(x) in (int, float) and low <= x <= high and math.isfinite(x)


def validate(call, profile="host"):
    check(type(call) is dict and set(call) == set(FIELDS), "INVALID_SCHEMA")
    op, t, b, v, x = [call[k] for k in FIELDS]
    check(
        profile in ("native", "host") and op in (HOST if profile == "host" else NATIVE[1:]),
        "UNSUPPORTED",
    )
    check(
        all(type(k) == int and 0 <= k <= (16 if profile == "host" else 2) for k in (t, b)),
        "BAD_HANDLE",
    )
    check(type(v) == list and len(v) == 3 and all(num(i, -100, 100) for i in v))
    check(num(x, -100, 100))
    if op in ("list", "accept", "refuse", "box", "base", "sides", "ends"):
        check(t == b == 0)
    elif op == "verify":
        check((t == b == 0) or (t > 0 and b != t))
    elif op in ("join", "measure", "snap"):
        check(t and b and t != b)
    else:
        check(t and b == 0, "BAD_HANDLE")
    if op == "box":
        check(min(v) >= 0.001)
    elif op == "color":
        check(min(v) >= 0 and max(v) <= 1)
    elif op == "move":
        check(any(v), "NO_PROGRESS")
    else:
        check(not any(v))
    if op in ("snap", "weld", "bevel"):
        check(0.000001 <= x <= 1)
    elif op == "scale":
        check(0.01 <= x <= 10)
    elif op == "verify":
        check(0 <= x <= 1)
    elif op in ("base", "sides", "ends"):
        check(0.01 <= x <= 0.5)
    else:
        check(x == 0)
    if profile == "native":
        check(
            t <= 1 and (op != "snap" or x == 0.25) and (op != "weld" or x == 0.00005), "UNSUPPORTED"
        )
    return dict(op=op, target=t, other=b, vector=list(v), value=x)


def call(op, target=0, other=0, vector=(0, 0, 0), value=0):
    return dict(op=op, target=target, other=other, vector=list(vector), value=value)


def native_word(row):
    return NATIVE.index(validate(row, "native")["op"])


def constrained_schema():
    choices = []
    for op in HOST:
        fields = dict(SCHEMA["properties"])
        fields["op"] = {"const": op}
        if op in ("list", "accept", "refuse", "box"):
            fields["target"] = {"const": 0}
        else:
            fields["target"] = {"type": "integer", "minimum": 1, "maximum": 16}
        if op not in ("snap", "join", "verify", "measure"):
            fields["other"] = {"const": 0}
        if op not in ("box", "color", "move"):
            fields["vector"] = {"const": [0, 0, 0]}
        if op not in ("scale", "weld", "snap", "bevel"):
            fields["value"] = {"const": 0}
        choices.append({**SCHEMA, "properties": fields})
    return {"oneOf": choices}


# B2/1 wire format. Preserve native repair IDs, extend with parametric operations.
BRIDGE = {
    k: NATIVE.index(k) for k in ("inspect", "split", "snap", "weld", "accept", "refuse", "prune")
}
BRIDGE.update(box=11, duplicate=12, move=13, scale=14, list=15, measure=16, verify=17, join=18)
MAX_PROGRAM = 16


def instruction(row):
    c = validate(row)
    check(c["op"] in BRIDGE, "UNSUPPORTED_NATIVE")
    if c["op"] == "snap":
        check(c["value"] == 0.25, "Native snap uses 0.25 m")
    if c["op"] == "weld":
        check(c["value"] <= 0.01, "Maximum weld is 0.01 m")
    if c["op"] == "verify":
        check(c["other"] and not c["value"], "Specify a reference")
    return c
