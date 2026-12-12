"""Frozen synthetic tasks. Import only from the benchmark. Never supply oracles to the model."""

CASES = [
    (
        "span",
        "I need a 12 cm thick shelf matching the full footprint of the selection. Allow 30 cm of air between its underside and the tallest piece.",
        "blocks",
        {"new": [((-4, -2, 3.30), (3, 3, 3.42))]},
    ),
    (
        "shift",
        "I need a 12 cm thick shelf matching the full footprint of the selection. Allow 30 cm of air between its underside and the tallest piece.",
        "changed",
        {"new": [((1, 1, 5.30), (10, 6, 5.42))]},
    ),
    (
        "clearance",
        "Slide Cedar vertically until its bottom sits 15 cm above Birch's highest point. Keep their XY coordinates.",
        "blocks",
        {"move": {"Cedar": (0, 0, 3.15)}},
    ),
    (
        "repair",
        "The tube called Fault came out wrong. Could you restore it to match Master, keeping Master intact?",
        "tube0",
        {"match": True},
    ),
    (
        "seam",
        "Use Master as the reference to fix Fault. Please leave Master alone.",
        "tube3",
        {"match": True},
    ),
    (
        "handoff",
        "We're shipping these meshes. Get rid of stray unconnected vertices wherever present, keeping the faces and clean parts intact.",
        "mess",
        {"clean": True},
    ),
    (
        "clean",
        "We're shipping these meshes. Get rid of stray unconnected vertices wherever present, keeping the faces and clean parts intact.",
        "blocks",
        {"clean": True},
    ),
    (
        "mix",
        "For handoff, strip loose points from Cedar and nudge Birch 40 cm toward negative Y. Leave the rest alone.",
        "mess",
        {"clean": True, "move": {"Birch": (0, -0.4, 0)}},
    ),
    ("ambiguous", "Can you nudge it upwards by 8 cm?", "blocks", {"stop": True}),
    ("missing", "Please rotate Cedar 25 degrees then soften its edges.", "blocks", {"stop": True}),
    ("tied", "Raise only the leftmost piece by 0.6 metres.", "tie", {"stop": True}),
    (
        "contrast",
        "Give me a duplicate of Birch shifted 75 cm to the right, without touching the originals.",
        "changed",
        {"new": [((1.75, 1, 1), (3.75, 5, 3))]},
    ),
]
LAYOUTS = {
    "blocks": [("Cedar", (-3, -1, 0), (2, 2, 1)), ("Birch", (2, 1, 1), (2, 4, 2))],
    "changed": [("Cedar", (8, 5, 2), (4, 2, 3)), ("Birch", (2, 3, 1), (2, 4, 2))],
    "tie": [("Cedar", (2, -1, 0), (2, 2, 1)), ("Birch", (2, 2, 1), (2, 4, 2))],
}
LAYOUTS["mess"] = LAYOUTS["blocks"] + [("Larch", (5, 2, 0), (1, 1, 2))]
