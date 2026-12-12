"""Request constraints. This module has no LLM dependency or access to Blender."""

from dataclasses import dataclass, asdict
import math
import re

ZERO = (0.0, 0.0, 0.0)
EPS = 2e-5


class Unresolved(ValueError):
    pass


def demand(ok, why):
    if not ok:
        raise Unresolved(why)


def plus(a, b):
    return tuple(x + y for x, y in zip(a, b))


def delta(a, b):
    return tuple(x - y for x, y in zip(a, b))


def near(a, b):
    return math.dist(a, b) <= EPS


@dataclass(frozen=True)
class Goal:
    effect: str
    owner: int
    offset: tuple = ZERO
    size: tuple = ZERO
    factor: float = 1.0
    anchors: tuple = ()
    gap: float = 0.0
    reference: int = 0

    def center(self, src):
        if self.anchors:
            low, high = envelope(src, self.anchors)
            return (
                (low[0] + high[0]) / 2,
                (low[1] + high[1]) / 2,
                high[2] + self.gap + self.size[2] / 2,
            )
        return plus(src[self.owner]["center"], self.offset)


@dataclass(frozen=True)
class Intent:
    goals: tuple = ()
    reason: str = ""

    def describe(self, src):
        changed = {g.owner for g in self.goals if g.effect not in ("duplicate", "box")}
        return dict(
            unsupported=self.reason,
            preserve=sorted(set(src) - changed),
            create_count=sum(g.effect in ("duplicate", "box") for g in self.goals),
            goals=[dict(alias=f"g{i}", **asdict(g)) for i, g in enumerate(self.goals, 1)],
        )

    def bindings(self, src):
        next_id = len(src)
        for i, g in enumerate(self.goals, 1):
            if g.effect in ("duplicate", "box"):
                next_id += 1
                yield f"g{i}", g, next_id
            else:
                yield f"g{i}", g, g.owner

    def pending(self, src, obs):
        """Offer only effects with unsatisfied geometric postconditions."""
        tasks = []
        allocated = False
        for alias, g, k in self.bindings(src):
            if k not in obs:
                if not allocated:
                    tasks.append((alias, g.effect, g.owner, g.size, 0.0))
                    allocated = True
            elif g.effect == "match":
                state = obs[k]
                if state["branch"]:
                    tasks.append((alias, "split", k, ZERO, 0.0))
                elif state["off_reference"]:
                    tasks.append((alias, "snap", k, ZERO, 0.25))
                elif state["shared_reference"] and state["vertices"] > obs[g.reference]["vertices"]:
                    tasks.append((alias, "weld", k, ZERO, 0.00005))
                elif not state["verified"]:
                    tasks.append((alias, "verify", k, ZERO, 0.0))
            elif g.effect == "weld":
                if obs[k]["coincident"]:
                    tasks.append((alias, "weld", k, ZERO, 0.00005))
            elif g.effect == "prune":
                if obs[k]["loose"]:
                    tasks.append((alias, "prune", k, ZERO, 0.0))
            elif g.effect == "scale":
                if not near(
                    obs[k]["dimensions"], tuple(v * g.factor for v in src[k]["dimensions"])
                ):
                    tasks.append((alias, "scale", k, ZERO, g.factor))
            else:
                diff = delta(g.center(src), obs[k]["center"])
                if not near(diff, ZERO):
                    tasks.append((alias, "move", k, diff, 0.0))
        return tasks

    def other(self, alias, op):
        return self.goals[int(alias[1:]) - 1].reference if op in ("snap", "verify") else 0

    def authorize(self, c, src, obs):
        if c["op"] in ("refuse", "inspect", "measure", "list"):
            return
        demand(not self.reason, self.reason)
        tasks = self.pending(src, obs)
        if c["op"] == "accept":
            demand(not tasks, "Incomplete requested effects")
            return
        demand(
            any(
                c["op"] == op
                and c["target"] == t
                and c["other"] == self.other(alias, op)
                and near(c["vector"], vector)
                and abs(c["value"] - value) < 1e-7
                for alias, op, t, vector, value in tasks
            ),
            "Operation, owner or parameters outside request",
        )

    def check(self, src, prior, after):
        """Read actual vertices and topology independently of planner and tool statuses."""
        demand(not self.reason, self.reason)
        expected = dict(prior)
        for alias, g, k in self.bindings(src):
            demand(k in after, alias + " missing")
            actual = after[k]
            expected.pop(k, None)
            if g.effect == "match":
                actual.matches(prior[g.reference])
                continue
            if g.effect == "weld":
                prior[k].surface(actual, EPS)
                demand(
                    len(set(map(tuple, actual.xyz))) == len(actual.xyz), "Duplicate vertices remain"
                )
                continue
            if g.effect == "prune":
                prior[k].surface(actual, EPS)
                demand(
                    len(actual.xyz) == len({i for face in actual.faces for i in face}),
                    "Loose points remain",
                )
                continue
            if g.effect == "box":
                # Read the actual input vertices, independently of the placement calculation.
                points = [v for h in g.anchors for v in prior[h].xyz]
                low, high = actual.bounds()
                demand(
                    len(actual.xyz) == 8
                    and len(actual.faces) == 6
                    and near(delta(high, low), g.size),
                    "Wrong box dimensions",
                )
                for i in (0, 1):
                    midpoint = (min(v[i] for v in points) + max(v[i] for v in points)) / 2
                    demand(
                        abs((low[i] + high[i]) / 2 - midpoint) <= EPS, "Box misses anchor centre"
                    )
                demand(
                    abs(low[2] - max(v[2] for v in points) - g.gap) <= EPS,
                    "Incorrect top clearance",
                )
                continue
            original = prior[g.owner]
            demand(
                original.faces == actual.faces
                and original.edges == actual.edges
                and len(original.xyz) == len(actual.xyz),
                alias + " connectivity changed",
            )
            origin = src[g.owner]["center"]
            for a, b in zip(original.xyz, actual.xyz):
                want = plus(
                    plus(origin, g.offset), tuple((x - y) * g.factor for x, y in zip(a, origin))
                )
                demand(near(want, b), alias + " world position differs")
        demand(
            len(after) == len(src) + self.describe(src)["create_count"], "Unexpected output count"
        )
        for k, shape in expected.items():
            shape.same(after[k])


def derive(request, src):
    """Resolve constraints before any proposal. Ambiguity carries zero edit authority."""
    try:
        return parse(request.casefold().strip(), src)
    except Unresolved as error:
        return Intent(reason=str(error))


NUMBER = r"(?:\d+(?:\.\d+)?|\.\d+)"
LENGTH = rf"{NUMBER}\s*(?:metres?|meters?|cm|mm|m)\b"


def metres(m):
    value = float(re.match(NUMBER, m)[0])
    value /= 1000 if m.endswith("mm") else 100 if m.endswith("cm") else 1
    demand(0.0001 <= value <= 100, "Distance out of range")
    return value


def normalize(text):
    words = {"one": "1", "two": "2", "three": "3", "four": "4", "a quarter": ".25", "half a": ".5"}
    text = re.sub(
        r"\b(a quarter|half a|one|two|three|four)(?=\s+(?:metres?|meters?|m)\b)",
        lambda m: words[m[0]],
        text,
    )
    return " ".join(text.replace("−", "-").replace("’", "'").split()).rstrip(".")


def subject(text, src):
    literal = text
    text = re.sub(r"^(?:only |just )?(?:the )?", "", text)
    names = {k for k, o in src.items() if o["name"].casefold() in (literal, text)}
    m = re.fullmatch(r"(leftmost|rightmost)(?: selected)?(?: object| mesh| part)?", text)
    if m:
        coord = {k: o["center"][0] for k, o in src.items()}
        edge = (min if m[1] == "leftmost" else max)(coord.values())
        ids = [k for k, v in coord.items() if abs(v - edge) < EPS]
        demand(len(ids) == 1, "World X tie. Specify an object name")
        demand(names <= set(ids), "Object name conflicts with spatial selector")
        return ids[0]
    if text in ("it", "this", "object", "selection", "selected object", "selected mesh"):
        demand(len(src) == 1, "Specify one object")
        return next(iter(src))
    demand(len(names) == 1, "Specify one selected object by name")
    return next(iter(names))


def displacement(s):
    distances = list(re.finditer(LENGTH, s))
    demand(len(distances) == 1, "Specify exactly one distance")
    m = distances[0]
    remaining = s[: m.start()] + s[m.end() :]
    direction = " ".join(re.sub(r"\b(by|along|the|axis|on|in|to)\b", " ", remaining).split())
    signs = {"up": "+z", "down": "-z", "left": "-x", "right": "+x"}
    direction = signs.get(direction, direction.replace("positive ", "+").replace("negative ", "-"))
    direction = re.sub(r"^([+-]) ([xyz])$", r"\1\2", direction)
    demand(re.fullmatch(r"[+-]?[xyz]", direction), "Specify one world axis")
    value = metres(m[0]) * (-1 if direction.startswith("-") else 1)
    return tuple(value if axis == direction[-1] else 0.0 for axis in "xyz")


def envelope(src, ids):
    return (
        tuple(min(src[k]["min"][i] for k in ids) for i in range(3)),
        tuple(max(src[k]["max"][i] for k in ids) for i in range(3)),
    )


def construction(body, src):
    # Resolve anchors, count and distances separately. Never infer permission to
    # transform an anchor merely because its name occurs in the request.
    names = [o["name"].casefold() for o in src.values()]
    demand(len(names) == len(set(names)), "Object names collide")
    if re.search(r"\b(lid|cover|panel)\b", body):
        demand(
            "footprint" in body
            and re.search(r"\b(combined|selection|both|shared|selected)\b", body),
            "Specify combined footprint",
        )
        demand(
            re.search(r"\b(flush|resting|rest)\b", body)
            and re.search(r"\b(over|highest|top|above)\b", body),
            "Specify top contact",
        )
        lengths = re.findall(LENGTH, body)
        demand(len(lengths) == 1 and "thick" in body, "Specify one lid thickness")
        words = re.sub(LENGTH, "", body)
        allowed = set(
            "a an the put add make build fit create give these blocks shared rectangular lid cover panel box over across their of combined footprint it thick thickness and rest resting flush on highest point top both selected objects meshes spanning as wide deep selection above that fits entire full match".split()
        )
        demand(
            set(re.findall(r"[\w+-]+", words)) <= allowed and not re.search(r"\d", words),
            "Unresolved lid constraints",
        )
        lo, hi = envelope(src, tuple(src))
        return Intent(
            (Goal("box", 0, size=(*delta(hi, lo)[:2], metres(lengths[0])), anchors=tuple(src)),)
        )
    number = rf"({LENGTH})"
    m = re.fullmatch(
        rf"(?:make|create|build|add) (a|one|two|2) (?:separate )?{number} cubes?[, ]+(.+)", body
    )
    demand(m, "Specify cube count and edge length")
    count, size, tail = m.groups()
    edge = metres(size)
    references = []
    gap = re.fullmatch(
        rf"above each (?:selected )?(?:object|mesh) with a {number} gap above its top", tail
    )
    if gap:
        demand(count in ("one", "a"), "Specify one cube per anchor")
        references = [(k, metres(gap[1])) for k in src]
    else:
        clauses = tail.split(". ")
        demand(len(clauses) <= 2, "Unresolved cube instructions")
        for part in clauses[0].split(" and "):
            a = re.fullmatch(rf"(?:one )?{number} above (.+?)(?:'s top)?", part)
            demand(a, "Specify reference and clearance")
            references.append((subject(a[2], src), metres(a[1])))
        demand(len(references) == (2 if count in ("two", "2") else 1), "Cube count mismatch")
        if len(clauses) == 2:
            check = re.fullmatch(
                rf"the bottom of each cube should be {number} above its object", clauses[1]
            )
            demand(
                check and all(metres(check[1]) == x for _, x in references), "Conflicting clearance"
            )
    demand(len({k for k, x in references}) == len(references), "Repeated reference")
    return Intent(
        tuple(Goal("box", 0, size=(edge,) * 3, anchors=(k,), gap=x) for k, x in references)
    )


def copies(body, src):
    m = re.fullmatch(r"(?:make|create|add) (?:two|2) (?:new )?copies of (.+?)\. (.+)", body)
    if not m:
        m = re.fullmatch(r"duplicate (.+?) twice[.,] (.+)", body)
    demand(m, "Specify a source and offsets for both copies")
    owner = subject(m[1], src)
    specs = re.split(r" and (?:the )?other (?:copy )?", m[2])
    demand(len(specs) == 2, "Need two offsets")
    specs[0] = re.sub(r"^(?:move|place|offset) one copy ", "", specs[0])
    offsets = tuple(displacement(x) for x in specs)
    demand(not near(*offsets), "Coincident copies need clarification")
    return Intent(tuple(Goal("duplicate", owner, x) for x in offsets))


def parse(text, src):
    text = normalize(text)
    if re.search(r"\b(both|either|the other unchanged)\b", text):
        demand(len(src) == 2, "Select exactly two objects or clarify the scope")
    # Compose independent effects only. Reject conflicting writes and references.
    parts = re.split(r"\s*;\s*| and (?:then )?(?=(?:move|lift|lower|scale|translate) )", text)
    if len(parts) > 1:
        demand(
            len(parts) <= 4 and not re.search(r"\b(leave|keep)\b", text),
            "Clarify independent targets",
        )
        goals = tuple(g for part in parts for g in parse(part, src).goals)
        ids = [g.owner for g in goals]
        demand(
            0 not in ids
            and len(ids) == len(set(ids))
            and not any(g.reference in ids for g in goals),
            "Conflicting targets",
        )
        return Intent(goals)
    demand(
        not re.search(
            r"\b(bevel|round|delete|join|rotate|extrude|color|without|don't|not|except|unless|instead|or|ignore)\b",
            text,
        ),
        "Unsupported or ambiguous request",
    )
    body, *suffix = re.split(r"[.,;]? (?:leave|keep) ", text)
    demand(len(suffix) <= 1, "Multiple preservation clauses")
    held = set()
    if suffix:
        m = re.fullmatch(r"(.+?) (?:unchanged|in place|alone)", suffix[0])
        demand(m, "Unclear preservation clause")
        if m[1] in ("both originals", "the originals", "originals"):
            held = set(src)
        elif m[1] not in ("the other", "the rest", "everything else"):
            held = {subject(m[1], src)}
    repair = re.fullmatch(r"(?:repair|match) (.+?) (?:against|to|using) (.+)", body)
    if repair:
        owner, reference = (subject(n, src) for n in repair.groups())
        demand(owner != reference and owner not in held, "Conflicting reference")
        return Intent((Goal("match", owner, reference=reference),))
    cleanup = re.fullmatch(
        r"(prune loose|weld (?:coincident|duplicate)) (?:points|vertices) (?:on|in|from) (.+)", body
    )
    if cleanup:
        owner = subject(cleanup[2], src)
        demand(owner not in held, "Protected cleanup target")
        return Intent((Goal(cleanup[1].split()[0], owner),))
    if re.search(r"\b(duplicate|copies)\b", body):
        return copies(body, src)
    if re.search(r"\b(lid|cover|panel|cubes?)\b", body) and not body.startswith(
        ("move ", "scale ", "lift ", "lower ", "translate ", "raise ")
    ):
        return construction(body, src)
    if re.fullmatch(
        r"(?:if (?:either|any) (?:part|mesh|object) has loose (?:points|vertices), )?prune (?:only that part|loose points|loose vertices)(?:[.] otherwise make no changes)?",
        body,
    ):
        demand(not held, "Conflicting preservation clause")
        return Intent(tuple(Goal("prune", k) for k, o in src.items() if o["loose"]))
    m = re.fullmatch(
        r"(move|translate|lift|raise|lower) (.+?) ((?:up |down |by |left |right |along |[+.-]?\d).*)",
        body,
    )
    if m:
        verb, target, amount = m.groups()
        owner = subject(target, src)
        demand(owner not in held, "Conflicting preservation clause")
        if verb in ("lift", "raise", "lower"):
            amount = ("down " if verb == "lower" else "up ") + amount
        return Intent((Goal("move", owner, displacement(amount)),))
    m = re.fullmatch(rf"scale (.+?) by (?:a factor of )?({NUMBER})", body)
    if m:
        owner = subject(m[1], src)
        demand(owner not in held and 0.01 <= float(m[2]) <= 10, "Invalid scale target or factor")
        return Intent((Goal("scale", owner, factor=float(m[2])),))
    raise Unresolved("Clarify the intended change")
