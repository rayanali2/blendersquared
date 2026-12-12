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

    def center(self, src):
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
                and near(c["vector"], vector)
                and abs(c["value"] - value) < 1e-7
                for _, op, t, vector, value in tasks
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
            if g.effect == "prune":
                prior[k].surface(actual, EPS)
                demand(
                    len(actual.xyz) == len({i for face in actual.faces for i in face}),
                    "Loose points remain",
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


def named(text, src):
    matches = [
        k
        for k, o in src.items()
        if re.search(r"(?<!\w)" + re.escape(o["name"].casefold()) + r"(?!\w)", text)
    ]
    demand(len(matches) == 1, "Specify one selected object by name")
    return matches[0]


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
    text = re.sub(r"^(?:only |just )?(?:the )?", "", text)
    if text in ("it", "this", "object", "selection", "selected object", "selected mesh"):
        demand(len(src) == 1, "Specify one object")
        return next(iter(src))
    ids = [k for k, o in src.items() if o["name"].casefold() == text]
    demand(len(ids) == 1, "Specify one selected object by name")
    return ids[0]


def displacement(s):
    distances = list(re.finditer(LENGTH, s))
    demand(len(distances) == 1, "Specify exactly one distance")
    m = distances[0]
    remaining = s[: m.start()] + s[m.end() :]
    direction = " ".join(re.sub(r"\b(by|along|the|axis|on|in|to)\b", " ", remaining).split())
    signs = {"up": "+z", "down": "-z", "left": "-x", "right": "+x"}
    direction = signs.get(direction, direction.replace("positive ", "+").replace("negative ", "-"))
    demand(re.fullmatch(r"[+-]?[xyz]", direction), "Specify one world axis")
    value = metres(m[0]) * (-1 if direction.startswith("-") else 1)
    return tuple(value if axis == direction[-1] else 0.0 for axis in "xyz")


def parse(text, src):
    text = normalize(text)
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
