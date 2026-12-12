"""Generate test-only fixtures and world-space answers independently of the extension."""

from random import Random
from semantic_cases import Case, LAYOUTS


def generate(seed):
    rng = Random(seed)
    names = ("Quartz", "Pearl", "Jade")

    def new_layout(tie=False):
        xs = rng.sample(range(-8, 9), 3)
        if tie:
            xs = [min(xs), min(xs), max(xs)]
        layout = [
            (
                n,
                (x, rng.randint(-5, 5), rng.randint(-3, 3)),
                tuple(rng.randint(1, 9) / 2 for _ in range(3)),
            )
            for n, x in zip(names, xs)
        ]
        key = len(LAYOUTS)
        LAYOUTS.append(layout)
        return key, layout

    for axis, verb, sign, choose in [
        ("leftmost", "Raise", 1, min),
        ("rightmost", "Lower", -1, max),
    ]:
        key, parts = new_layout()
        name = choose(parts, key=lambda p: p[1][0])[0]
        distance = rng.randint(50, 500)
        yield Case(
            axis,
            f"{verb} just the {axis} mesh by {distance} mm.",
            (name, (0, 0, sign * distance / 1000)),
            layout=key,
        )

    key, parts = new_layout()
    thickness = rng.randint(5, 40)
    lo = [min(p[i] - d[i] / 2 for _, p, d in parts) for i in (0, 1)]
    hi = [max(p[i] + d[i] / 2 for _, p, d in parts) for i in (0, 1)]
    top = max(p[2] + d[2] for _, p, d in parts)
    yield Case(
        "panel",
        f"Add a {thickness} cm thick panel over the combined footprint resting on top.",
        created=(((*lo, top), (*hi, top + thickness / 100)),),
        layout=key,
    )

    key, parts = new_layout()
    gap = rng.randint(10, 90)
    boxes = []
    for _, (x, y, z), (_, _, height) in parts:
        bottom = z + height + gap / 100
        boxes.append(((x - 0.25, y - 0.25, bottom), (x + 0.25, y + 0.25, bottom + 0.5)))
    yield Case(
        "trio",
        f"Build one 50 cm cube above each selected mesh with a {gap} cm gap above its top.",
        created=tuple(boxes),
        layout=key,
    )
    yield Case(
        "scope",
        "Fit a 5 cm thick lid flush on top of both selected objects over the combined footprint.",
        stop="refuse",
        layout=key,
    )
    key, _ = new_layout(tie=True)
    yield Case("tie", "Translate the leftmost mesh by 8 cm along +Y.", stop="refuse", layout=key)
