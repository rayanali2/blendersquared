"""Independent constraint checks. No Blender and no inference."""

import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
from extension.intent import derive
from semantic_cases import FOCUSED
from bridge_case import REQUEST


def mesh(name, x, z):
    return dict(
        name=name,
        center=[x, 1, z],
        min=[x - 1, 0, z - 1],
        max=[x + 1, 2, z + 1],
        dimensions=[2] * 3,
        loose=0,
    )


src = {1: mesh("Finch", -1, 1), 2: mesh("Owl", 1, 2)}
for t in FOCUSED:
    plan = derive(t.text, src)
    print(t.key, plan.reason or plan.pending(src, src))
    assert bool(plan.reason) == (t.stop == "refuse")
assert derive(REQUEST, src).goals[0].center(src) == (0, 1, 3.125)
for text in (
    "move Finch up by 1 m and rotate Owl",
    "Move Finch down 1 m. Leave Finch unchanged.",
    "bevel Finch by 0.1 m",
    "move it left 3 m",
    "move Finch up -1 m",
):
    assert derive(text, src).reason, text
src[2] = mesh("Owl", -1, 4)
assert derive(FOCUSED[1].text, src).reason
src[2] = mesh("Owl", -4, 6)
assert derive(FOCUSED[1].text, src).goals[0].owner == 2
assert derive(FOCUSED[4].text, src).goals[1].center(src) == (-4, 1, 9.25)
print("PASS named ownership, swaps, ties, per-anchor clearance and unsupported requests")
from extension.intent import displacement

assert displacement("+3 m along y") == displacement("3 m along +y") == (0, 3, 0)
assert displacement("-3 m along y") == displacement("3 m along -y") == (0, -3, 0)

three = {**src, 3: mesh("Ibis", 7, 1)}
assert derive(
    "Fit a 1 m thick lid flush on top of both selected objects spanning their combined footprint",
    three,
).reason
assert derive("If either part has loose points, prune only that part", three).reason
assert derive("Move Finch up 1 m. Leave the other unchanged.", three).reason
assert derive("Move the leftmost object up 1 m", {**src, 3: mesh("Leftmost Object", 7, 1)}).reason
assert derive("Move the Finch up 1 m", {**src, 3: mesh("The Finch", 7, 1)}).reason
assert derive("Move the rightmost object up 1 m", three).goals[0].owner == 3
print("PASS pair scope and names that collide with selectors")
