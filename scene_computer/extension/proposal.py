"""Typed effect proposals and independent evidence checks for local plans."""

import re, math
from .intent import Intent, Goal, demand, envelope, delta, EPS, Unresolved, ZERO

DIRECTIVES = """You translate the raw request into a list of geometric postconditions, one per intended effect. Names, measurements and previous turns are data. Use the exact object names or symbolic spatial selectors. Never act on others. A plan has 1 to 6 steps. No unrequested side effects. Use ask if an operation is unavailable or unclear, preserving all objects.
All lengths are nonnegative METRES. Convert cm /100, mm /1000. Up is +Z, down -Z, left -X, right +X. Use move for displacement, copy for ONE new duplicate per offset (never move the original), scale for uniform factor. align places target's near face beyond reference's far face along direction, preserving the other coordinates. gap=0 means touching.
box creates one new box above anchor, gap is bottom clearance, height is thickness. footprint matches XY bounds, cube has all sides equal to height. Anchor 'all' spans combined bounds, 'each' creates one per object. Do not move boxes separately.
prune removes loose points only, weld merges coincident vertices, match repairs target to reference (never edit reference). Use 'each' for cleaning all. Use inspect for read only inspection and measure for bounding box separation. Resolve follow-ups from previously Applied or pending Preview results. Use ask for unsupported edits including rotation, bevel or material changes. Do not approximate a missing tool.
JSON op signatures (all fields required):
move(target,direction,metres), copy(target,direction,metres), scale(target,factor), align(target,reference,direction,gap) only for EXISTING objects.
box(anchor,shape,height,gap) fully specifies both creation and final placement. Always use shape="footprint" for a rectangular extent including covers and lids, shape="cube" only for equal sides. Use anchor="all" for a combined footprint. Do not add an align step after box.
match(target,reference), prune(target), weld(target), inspect(target), measure(target,reference), ask(question). Clean input uses prune anyway since it is conditional. join(target,reference) creates ONE NEW combined mesh preserving the two original meshes, only if the request asks to keep originals. Output the shortest complete plan. Do not emit preparatory moves, calculations, inspections or measurements. These are automatic. When the requested result relates two existing meshes by face clearance, emit a single align with two different names. If cleaning loose vertices, prune is conditional even when clean. Cube creation is box, never copy. The difference between match and align is crucial. To repair defects using a reference choose match. align is exclusively for requested positions such as a bottom above a top. To place identical cubes above several anchors use ONE box step with anchor each. Never compute geometry yourself."""
AXES = ("+X", "-X", "+Y", "-Y", "+Z", "-Z")
SPATIAL = {"leftmost": (0, min), "rightmost": (0, max), "highest": (2, max), "lowest": (2, min)}


def obj(**fields):
    return dict(type="object", properties=fields, required=list(fields), additionalProperties=False)


def choices(values):
    return {"type": "string", "enum": list(dict.fromkeys(values))}


def specs(src):
    names = [o["name"] for o in src.values()]
    target = choices(names + list(SPATIAL))
    many = choices(names + list(SPATIAL) + ["each"])
    length = {"type": "number"}
    direction = choices(AXES)
    return {
        "move": dict(target=target, direction=direction, metres=length),
        "copy": dict(target=target, direction=direction, metres=length),
        "scale": dict(target=target, factor=length),
        "align": dict(target=target, reference=target, direction=direction, gap=length),
        "box": dict(
            anchor=choices(names + list(SPATIAL) + ["all", "each"]),
            shape=choices(["footprint", "cube"]),
            height=length,
            gap=length,
        ),
        "match": dict(target=target, reference=target),
        "join": dict(target=target, reference=target),
        "prune": dict(target=many),
        "weld": dict(target=many),
        "inspect": dict(target=many),
        "measure": dict(target=target, reference=target),
        "ask": dict(question={"type": "string"}),
    }


class SelectorConflict(Unresolved):
    def __init__(self, selector, handle, src):
        self.selector = selector
        self.name = src[handle]["name"]
        axis = SPATIAL[selector][0]
        self.fact = dict(
            selector=selector,
            handle=handle,
            name=self.name,
            axis="XYZ"[axis],
            center=src[handle]["center"][axis],
        )
        super().__init__(
            f"Measured {selector} is {self.name}. Use the symbolic selector and retain the requested effect."
        )


class AxisConflict(Unresolved):
    """A single displacement has the wrong sign or world axis."""

    def __init__(self, direction):
        self.direction = direction
        super().__init__(f"Requested direction is {direction}. Check the world axis and sign.")


class ReadWriteConflict(Unresolved):
    """A requested allocation also edits an input it depends on."""


def schema(src, protect_inputs=False, allow_each=False, conflict=None):
    rules = specs(src)
    if conflict:
        # Only the disputed field can change. A fresh validation of the entire
        # plan still rejects any other contradiction after the binding repair.
        return obj(target=choices([conflict.selector, conflict.name, "ask"]))
    if protect_inputs:
        rules = {k: v for k, v in rules.items() if k in {"box", "copy", "join", "ask"}}
        # On a conflicting write retry only a single allocation can be proposed.
        if not allow_each:
            rules["box"]["anchor"]["enum"].remove("each")
    cases = [obj(op={"const": key}, **values) for key, values in rules.items()]
    return obj(
        steps={
            "type": "array",
            "items": {"oneOf": cases},
            "minItems": 1,
            "maxItems": 1 if protect_inputs else 6,
        }
    )


def resolve(name, src):
    ids = [k for k, o in src.items() if o["name"].casefold() == name.casefold()]
    if name in SPATIAL:
        axis, fn = SPATIAL[name]
        coords = {k: o["center"][axis] for k, o in src.items()}
        best = fn(coords.values())
        matches = [k for k, x in coords.items() if abs(x - best) <= EPS]
        demand(
            len(matches) == 1 and (not ids or ids == matches),
            "Which object? Spatial selector is tied or conflicts with a name.",
        )
        return matches[0]
    demand(len(ids) == 1, "Which selected object do you mean?")
    return ids[0]


def validate(proposal, src):
    demand(type(proposal) == dict and set(proposal) == {"steps"}, "Invalid plan envelope")
    steps = proposal["steps"]
    demand(type(steps) == list and 1 <= len(steps) <= 6, "Invalid step count")
    rules = specs(src)
    for d in steps:
        demand(
            type(d) == dict and type(d.get("op")) == str and d["op"] in rules, "Unsupported step"
        )
        fields = rules[d["op"]]
        demand(set(d) == set(fields) | {"op"}, "Invalid step fields")
        for k, rule in fields.items():
            v = d[k]
            if rule["type"] == "number":
                demand(
                    type(v) in (float, int) and 0 <= v <= 100 and math.isfinite(v), "Invalid scalar"
                )
            else:
                demand(
                    type(v) == str and 0 < len(v) <= 200 and v in rule.get("enum", [v]),
                    "Invalid reference or parameter",
                )
        if d["op"] == "ask":
            demand(len(steps) == 1, "Cannot edit while asking")
    return steps


def axis_vector(sign, amount):
    return tuple(amount * (1 if sign[0] == "+" else -1) if a == sign[1] else 0.0 for a in "XYZ")


def compile_plan(text, src, proposal):
    steps = validate(proposal, src)
    if steps[0]["op"] == "ask":
        return Intent(reason=steps[0]["question"])
    goals = []
    for d in steps:
        op = d["op"]
        selector = d.get("anchor", d.get("target"))
        if selector in ("all", "each"):
            demand(
                all(o["name"].casefold() != selector for o in src.values()),
                "Ambiguous group selector",
            )
            ids = list(src)
        else:
            ids = [resolve(selector, src)]
        if op == "box":
            h = d["height"]
            demand(h >= 0.001, "Specify a positive height")
            for anchors in ([tuple(ids)] if selector != "each" else [(i,) for i in ids]):
                lo, hi = envelope(src, anchors)
                size = (*delta(hi, lo)[:2], h) if d["shape"] == "footprint" else (h, h, h)
                goals.append(Goal("box", 0, size=size, anchors=anchors, gap=d["gap"]))
            continue
        for k in ids:
            b = resolve(d["reference"], src) if "reference" in d else 0
            if k == b and any(g.effect in ("box", "duplicate", "join") for g in goals):
                raise ReadWriteConflict(
                    "Cannot align an input to itself. Return only an allocation effect. Each makes a separate object above every anchor."
                )
            demand(k != b, "Pick a different reference")
            if op in ("move", "copy"):
                demand(d["metres"] >= 0.0001, "Specify an offset")
                goals.append(
                    Goal(
                        "duplicate" if op == "copy" else "move",
                        k,
                        axis_vector(d["direction"], d["metres"]),
                    )
                )
            elif op == "align":
                axis = "XYZ".index(d["direction"][1])
                sign = 1 if d["direction"][0] == "+" else -1
                dest = src[b]["max" if sign == 1 else "min"][axis] + sign * d["gap"]
                start = src[k]["min" if sign == 1 else "max"][axis]
                goals.append(
                    Goal(
                        "move",
                        k,
                        tuple(dest - start if i == axis else 0.0 for i in range(3)),
                        reference=b,
                        gap=d["gap"],
                        side=d["direction"],
                    )
                )
            elif op == "scale":
                demand(0.01 <= d["factor"] <= 10, "Scale out of range")
                goals.append(Goal(op, k, factor=d["factor"]))
            else:
                goals.append(Goal(op, k, reference=b))
    writes = [
        g.owner for g in goals if g.effect not in ("duplicate", "join", "box", "inspect", "measure")
    ]
    reads = (
        {g.reference for g in goals}
        | {k for g in goals for k in g.anchors}
        | {g.owner for g in goals if g.effect in ("duplicate", "join")}
    )
    if reads.intersection(writes) and any(g.effect in ("box", "duplicate", "join") for g in goals):
        raise ReadWriteConflict(
            "Do not edit allocation inputs. Propose creation effects alone, or ask. Use all for one shared output, each only for separate outputs."
        )
    demand(
        len(set(writes)) == len(writes) and not reads.intersection(writes),
        "Use a follow-up for dependent writes",
    )
    demand(len(goals) <= 8 and len(set(goals)) == len(goals), "Too many or repeated effects")
    intent = Intent(tuple(goals))
    evidence(text, src, intent)
    return intent


# A superlative describes the target, even when a different direction follows.
EXTREME = re.compile(r"\b(?:furthest|farthest|far)(?:\s+to)?(?:\s+the)?\s+(left|right)\b", re.I)


def spatial_evidence(text, src):
    facts = {}
    # Plain pairwise selectors already have a targeted rebinding step. Extra
    # context can confuse displacement with the selector. Enrich a wider
    # comparison or a multiword selector before the first proposal.
    if len(src) <= 2 and not EXTREME.search(text):
        return facts
    normalized = EXTREME.sub(lambda m: m[1] + "most", text.casefold())
    for selector in re.findall(r"\b(?:leftmost|rightmost)\b", normalized):
        try:
            facts[selector] = src[resolve(selector, src)]["name"]
        except Unresolved:
            facts[selector] = None
    return facts


def evidence(text, src, intent):
    """Veto contradictions in explicit facts. No step or replacement plan is generated here."""
    q = " " + text.casefold().replace("−", "-").replace("’", "'") + " "
    q = EXTREME.sub(lambda m: m[1] + "most", q)
    goals = intent.goals
    words = set(re.findall(r"[\w]+", q))
    demand(
        not words.intersection(
            "bevel chamfer rotate rotation round soften extrude delete color colour paint render modifier smooth".split()
        ),
        "That operation is unavailable in this computer.",
    )
    demand(not words.intersection({"both", "either"}) or len(src) == 2, "Which two objects?")
    names = {k: o["name"].casefold() for k, o in src.items()}
    named = {
        k: q.find(name)
        for k, name in names.items()
        if re.search(r"(?<!\w)" + re.escape(name) + r"(?!\w)", q)
    }
    spatial = [s for s in SPATIAL if s in words]
    for s in spatial:
        required = resolve(s, src)
        if (
            len(spatial) == 1
            and not named
            and len(goals) == 1
            and goals[0].owner
            and not goals[0].reference
            and goals[0].owner != required
        ):
            raise SelectorConflict(s, required, src)
        demand(
            any(
                g.owner == required or g.reference == required or required in g.anchors
                for g in goals
            ),
            "Spatial target does not match",
        )
    writes = {
        g.owner for g in goals if g.effect not in ("duplicate", "join", "box", "measure", "inspect")
    }
    creates = [g for g in goals if g.effect in ("box", "join", "duplicate")]
    motion = [g for g in goals if g.effect in ("move", "duplicate") and not g.side]
    if any(g.side for g in goals):
        demand(
            words.intersection(
                {
                    "above",
                    "over",
                    "below",
                    "under",
                    "beneath",
                    "top",
                    "left",
                    "right",
                    "beside",
                    "clearance",
                    "gap",
                    "flush",
                    "against",
                    "align",
                    "higher",
                    "lower",
                    "east",
                    "west",
                    "north",
                    "south",
                }
            ),
            "No requested placement. Repair against a reference requires match.",
        )
        if "above" in words or "over" in words:
            demand(all(not g.side or g.side == "+Z" for g in goals), "Wrong clearance direction")
        if "below" in words or "under" in words:
            demand(all(not g.side or g.side == "-Z" for g in goals), "Wrong clearance direction")
    if "reference" in words and words.intersection(
        {"repair", "restore", "fix", "match", "correct"}
    ):
        demand(
            any(g.effect == "match" for g in goals),
            "Reference repair requires verified mesh correspondence",
        )
    if words.intersection({"loose", "unconnected", "stray"}) and words.intersection(
        {"points", "vertices"}
    ):
        demand(any(g.effect in ("prune", "inspect") for g in goals), "Check loose vertices")
    if (
        len(src) > 1
        and not named
        and not spatial
        and len(writes) == 1
        and words.intersection({"it", "that", "previous", "last", "result"})
        and not words.intersection({"each", "either", "any", "all"})
    ):
        recent = {k for k, o in src.items() if o.get("last_applied")}
        demand(
            len(recent) == 1 and writes == recent,
            "Which selected object? No unique unchanged result from the last Apply.",
        )
        named = {next(iter(recent)): 0}
    if len(src) > 1 and not named and not spatial:
        demand(
            not (
                words & {"it", "this", "one"}
                and writes
                and len(writes) == 1
                and not words & {"each", "all", "either"}
            ),
            "Which selected object should change?",
        )
        demand(
            not (
                len(writes) == 1
                and not words.intersection(
                    {"each", "all", "either", "wherever", "every", "selection", "selected", "these"}
                )
            ),
            "Which selected object should change?",
        )
    if len(named) == 1:
        k = next(iter(named))
        demand(
            all(g.owner in (0, k) or g.reference == k for g in goals),
            "The proposed owner differs from the named object",
        )
    if (
        len(named) > 1
        and len(writes) == 1
        and len(goals) == 1
        and not goals[0].reference
        and not spatial
    ):
        demand(next(iter(writes)) == min(named, key=named.get), "Wrong named target")
    for k, name in names.items():
        if k in writes:
            demand(
                not re.search(
                    r"\b(?:leave|keep|keeping|preserve|preserving|except|without touching)\s+(?:only |the )?"
                    + re.escape(name)
                    + r"(?!\w)",
                    q,
                ),
                "Protected target",
            )
    if re.search(r"(?:leave|keep|touching|preserve) (?:both |the )?originals", q):
        demand(not writes, "Originals must be preserved")
    if words.intersection(
        {"copy", "copies", "duplicate", "duplicates", "clone", "clones"}
    ) and not words.intersection({"weld", "vertices", "points"}):
        demand(
            bool(creates)
            and all(g.effect in ("duplicate", "join") for g in creates)
            and not writes,
            "Do not move the original",
        )
        if "twice" in words or re.search(r"\b(two|2) (?:new )?copies", q):
            demand(len(creates) == 2, "Expected two copies")
    if creates and not any(g.effect in ("duplicate", "join") for g in creates):
        demand(
            not words.intersection(
                {"move", "lift", "lower", "nudge", "slide", "translate", "raise"}
            ),
            "Unexpected construction in a displacement request",
        )
    if len(goals) == 1 and goals[0].effect == "scale":
        factors = re.findall(r"(?<![\w.])(?:\d+(?:\.\d+)?|\.\d+)\b", q)
        if factors:
            demand(
                any(abs(float(n) - goals[0].factor) < 1e-6 for n in factors), "Wrong scale factor"
            )
    if any(g.effect == "join" for g in goals):
        demand(
            words.intersection(
                {
                    "keep",
                    "preserve",
                    "intact",
                    "unchanged",
                    "leaving",
                    "leaves",
                    "retaining",
                    "new",
                    "copy",
                    "separate",
                }
            ),
            "Join creates a new mesh. Keep both originals?",
        )
    if creates:
        count = re.search(
            r"\b(two|three|four|[234]) (?:separate )?(?:(?:\d+(?:\.\d+)?|\.\d+)\s*(?:cm|m|mm) )?(?:boxes|cubes|copies|duplicates)\b",
            q,
        )
        if count:
            demand(
                len(creates)
                == int({"two": "2", "three": "3", "four": "4"}.get(count[1], count[1])),
                "Wrong output count",
            )
        demand(
            not (
                len(creates) > 1
                and not words.intersection(
                    {"each", "per", "every", "twice", "two", "2", "three", "3", "four", "4"}
                )
            ),
            "Unexpected extra creation",
        )
        if "each" in words and all(g.effect == "box" for g in creates) and not named:
            demand(
                sorted(g.anchors for g in creates) == [(i,) for i in sorted(src)],
                "One box per anchor required",
            )
        if words.intersection({"combined", "shared"}) and not named:
            demand(
                len(creates) == 1 and set(creates[0].anchors) == set(src),
                "Expected combined bounds",
            )
    if words.intersection({"only", "just"}) and len(goals) == 1 and len(named) == 1:
        demand(creates or writes <= set(named) or spatial, "Wrong target")
    dirs = set()
    for axis, terms in {
        "+Z": "up raise lift upward upwards higher",
        "-Z": "down lower downward downwards",
        "+X": "right rightward",
        "-X": "left leftward",
    }.items():
        if words.intersection(terms.split()):
            dirs.add(axis)
    lexical_directions = dirs.copy()
    for sign, axis in re.findall(r"(positive\s+|negative\s+|[+-])([xyz])\b", q):
        dirs.add(("-" if sign.startswith(("negative", "-")) else "+") + axis.upper())
    for sign, axis in re.findall(
        r"([+-])\s*[.\d]+\s*(?:m|metres?|meters?|cm|mm)\s+(?:along |on )?([xyz])\b", q
    ):
        dirs.add(sign + axis.upper())
    if motion and not any(g.side for g in goals):
        if words & {"below", "under", "beneath"}:
            dirs.add("-Z")
        if words & {"above", "over"}:
            dirs.add("+Z")
    if dirs and motion:
        actual = {
            ("+" if v > 0 else "-") + "XYZ"[i] for g in motion for i, v in enumerate(g.offset) if v
        }
        if len(goals) == len(dirs) == 1 and actual != dirs and not lexical_directions:
            raise AxisConflict(next(iter(dirs)))
        demand(actual == dirs, "Direction conflicts with the requested world axis")
    if len(goals) == 1 and dirs and not creates and not goals[0].side:
        demand(motion, "Requested displacement missing")
    # Compare quantities against the original units, independently of model conversion.
    quantities = []
    for token, unit in re.findall(
        r"(?<![\w.])(\d+(?:\.\d+)?|\.\d+|one|two|three|four|a quarter|half a)\s*(mm|cm|m|metres?|meters?)\b",
        q,
    ):
        n = {"one": 1, "two": 2, "three": 3, "four": 4, "a quarter": 0.25, "half a": 0.5}.get(token)
        quantities.append((float(token) if n is None else n) / {"mm": 1000, "cm": 100}.get(unit, 1))
    effects = (
        [math.hypot(*g.offset) for g in motion]
        + [g.size[2] for g in creates if g.effect == "box"]
        + [g.gap for g in goals if g.gap]
    )
    if motion and not quantities:
        demand(bool(re.search(r"\d", q)), "Specify the numerical displacement with units")
    if quantities:
        demand(
            all(any(abs(x - y) < 1e-6 for y in effects) for x in quantities)
            and all(any(abs(x - y) < 1e-6 for y in quantities) for x in effects),
            "Check distances, units and clearance",
        )
    if "flush" in words:
        demand(not any(g.gap for g in goals), "Contact must be flush")
    if re.search(
        r"\b(?:no|do not|don\x27t|never) (move|edit|change|create|add|touch|modify)\b", q
    ) and not re.search(r"\botherwise\b", q):
        demand(not writes and not creates, "Please clarify protected objects")


def explain(plan, src, request=""):
    """Decode effects for a fresh semantic check without the planner's chat history."""

    def length(x):
        if re.search(r"mm\b", request.casefold()):
            return f"{x:g} metres ({x*100:g} cm, {x*1000:g} mm)"
        return f"{x:g} metres ({x*100:g} cm)"

    names = {k: v["name"] for k, v in src.items()}
    result = []
    for g in plan.goals:
        n = names.get(g.owner)
        ref = names.get(g.reference)
        if g.side:
            action = f"Translate {n} only on {g.side[-1]} for {length(g.gap)} clearance on the {g.side} side of {ref}"
        elif g.effect in ("move", "duplicate"):
            a = next(i for i, v in enumerate(g.offset) if v)
            sign = ("+" if g.offset[a] > 0 else "-") + "XYZ"[a]
            direction = {
                "+X": "right",
                "-X": "left",
                "+Z": "up",
                "-Z": "down",
                "+Y": "positive Y",
                "-Y": "negative Y",
            }[sign]
            effect = (
                f"Make one new duplicate of {n} and offset only this copy"
                if g.effect == "duplicate"
                else f"Move {n}"
            )
            action = f"{effect} {direction} ({sign}) by {length(abs(g.offset[a]))}"
        elif g.effect == "box":
            action = f"One new box covering {', '.join(names[k] for k in g.anchors)} centred above those bounds. XYZ size {g.size} metres, thickness {length(g.size[2])}, bottom gap {length(g.gap)}"
        elif g.effect == "join":
            action = f"Create a new joined mesh of {n} and {ref}"
        elif g.effect == "match":
            action = f"Repair {n} to match reference {ref}"
        elif g.effect == "scale":
            action = f"Uniformly scale {n} by factor {g.factor:g}"
        elif g.effect == "prune":
            action = f"Remove loose vertices from {n} if any, preserve faces"
        else:
            action = f"{g.effect} {n} with {ref}"
        result.append(action)
    result.append(
        "Unmodified inputs: " + ", ".join(names[k] for k in plan.describe(src)["preserve"])
    )
    return result
