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
    side: str = ""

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
        changed = {
            g.owner
            for g in self.goals
            if g.effect not in ("duplicate", "join", "box", "inspect", "measure")
            and (
                g.effect not in ("prune", "weld")
                or src[g.owner]["loose" if g.effect == "prune" else "coincident"]
            )
        }
        return dict(
            unsupported=self.reason,
            preserve=sorted(set(src) - changed),
            create_count=sum(g.effect in ("duplicate", "join", "box") for g in self.goals),
            goals=[dict(alias=f"g{i}", **asdict(g)) for i, g in enumerate(self.goals, 1)],
        )

    def bindings(self, src):
        next_id = len(src)
        for i, g in enumerate(self.goals, 1):
            if g.effect in ("duplicate", "join", "box"):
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
            elif g.effect == "join":
                continue
            elif g.effect in ("inspect", "measure"):
                if not obs[k].get("queried"):
                    tasks.append((alias, g.effect, k, ZERO, 0.0))
            elif g.effect == "match":
                state = obs[k]
                if "off_reference" not in state:
                    tasks.append((alias, "verify", k, ZERO, 0.0))
                elif state["branch"]:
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
        return (
            self.goals[int(alias[1:]) - 1].reference
            if op in ("snap", "verify", "measure", "join")
            else 0
        )

    def authorize(self, c, src, obs):
        if c["op"] in ("refuse", "inspect", "measure", "list"):
            return
        demand(not self.reason, self.reason)
        if c["op"] == "verify" and any(
            g.effect == "match" and (g.owner, g.reference) == (c["target"], c["other"])
            for g in self.goals
        ):
            return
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
            if g.effect in ("inspect", "measure"):
                continue
            expected.pop(k, None)
            if g.side:
                axis = "XYZ".index(g.side[1])
                bottom, top = actual.bounds()
                lo, hi = prior[g.reference].bounds()
                gap = bottom[axis] - hi[axis] if g.side[0] == "+" else lo[axis] - top[axis]
                demand(abs(gap - g.gap) < EPS, "Measured clearance differs")
            if g.effect == "join":
                actual.combined(prior[g.owner], prior[g.reference])
                continue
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


def envelope(src, ids):
    return (
        tuple(min(src[k]["min"][i] for k in ids) for i in range(3)),
        tuple(max(src[k]["max"][i] for k in ids) for i in range(3)),
    )
