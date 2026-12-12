"""Independent oracles, never imported by the planner or the extension."""

from dataclasses import dataclass


@dataclass(frozen=True)
class Case:
    key: str
    text: str
    # Expected displacement of an existing mesh, or absolute world AABBs for new meshes.
    moved: tuple = ()
    created: tuple = ()
    stop: str = ""
    layout: int = 0


# bottom centres and full sizes. Both translated layouts swap spatial ordering.
LAYOUTS = [
    (("Finch", (-1, -1, 0), (2, 1, 1)), ("Owl", (1, 1, 0), (1, 2, 2))),
    (("Pine", (5, -3, 1), (2, 2, 2)), ("Ash", (9, -2, 2), (2, 4, 4))),
    (("Pine", (11, 3, 4), (2, 2, 3)), ("Ash", (5, 2, 1), (2, 4, 4))),
]
FOCUSED = [
    Case(
        "lid",
        "Put a rectangular lid over the combined footprint. Make it 0.25 m thick and rest it flush on the highest point.",
        created=(((-2, -1.5, 2), (1.5, 2, 2.25)),),
    ),
    Case(
        "left",
        "Move only the leftmost selected object up 0.35 m. Leave the other unchanged.",
        ("Finch", (0, 0, 0.35)),
    ),
    Case("named", "Move only Finch up 0.35 m. Leave Owl unchanged.", ("Finch", (0, 0, 0.35))),
    Case(
        "copies",
        "Make two new copies of Finch. Move one copy 4 metres along +X and the other 4 metres along -X. Leave both originals in place.",
        created=(((2, -1.5, 0), (4, -0.5, 1)), ((-6, -1.5, 0), (-4, -0.5, 1))),
    ),
    Case(
        "cubes",
        "Build two separate 0.5 m cubes, one 2 m above Finch’s top and one 2 m above Owl’s top. The bottom of each cube should be 2 m above its object. Leave the originals unchanged.",
        created=(((-1.25, -1.25, 3), (-0.75, -0.75, 3.5)), ((0.75, 0.75, 4), (1.25, 1.25, 4.5))),
    ),
    Case(
        "clean",
        "If either part has loose points, prune only that part. Otherwise make no changes.",
        stop="noop",
    ),
    Case(
        "bevel",
        "Bevel Finch by 0.1 m. If bevel is unavailable, do not change anything.",
        stop="refuse",
    ),
]
# Reserve these combinations before implementing the guards. Do not tune against their live trials.
RESERVED = [
    Case("west", "Lift the leftmost object by 0.6 metres.", ("Pine", (0, 0, 0.6)), layout=1),
    Case("swap", "Lift the leftmost object by 0.6 metres.", ("Ash", (0, 0, 0.6)), layout=2),
    Case("east", "Lower the rightmost selected mesh by 25 cm.", ("Pine", (0, 0, -0.25)), layout=2),
    Case(
        "cap",
        "Fit a 0.4 m thick cover flush on top of both selected objects, spanning their combined footprint.",
        created=(((4, -4, 6), (10, 0, 6.4)),),
        layout=1,
    ),
    Case(
        "pair",
        "Create a 1 m cube above each selected object with a 0.5 m gap above its top.",
        created=(((10.5, 2.5, 7.5), (11.5, 3.5, 8.5)), ((4.5, 1.5, 5.5), (5.5, 2.5, 6.5))),
        layout=2,
    ),
    Case(
        "twins",
        "Duplicate Ash twice. Offset one copy +3 m along Y and the other -3 m along Y. Keep the originals unchanged.",
        created=(((8, -1, 2), (10, 3, 6)), ((8, -7, 2), (10, -3, 6))),
        layout=1,
    ),
    Case("unsupported", "Round the edges of Pine. Leave the rest alone.", stop="refuse", layout=1),
    Case("ambiguous", "Move the object up by 1 m.", stop="refuse", layout=2),
]
