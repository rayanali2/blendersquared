"""Frozen before the first 0.4 release trial. These oracle values stay outside the planner."""

LAYOUTS = {
    "kiln": [("Flint", (4, -3, 1), (2, 2, 3)), ("Quartz", (-5, 2, -1), (4, 2, 2))],
    "rack": [("Flint", (-2, 4, 0), (2, 4, 2)), ("Quartz", (6, -1, 1), (2, 2, 4))],
}
ASK = "Take the block furthest to the left and lift it by 27 cm. Nothing else should move."
CASES = [
    ("west-a", ASK, "kiln", {"move": {"Quartz": (0, 0, 0.27)}}),
    ("west-b", ASK, "rack", {"move": {"Flint": (0, 0, 0.27)}}),
    (
        "gap",
        "I'd like Quartz directly higher in Z, with its bottom 35 cm clear of the top of Flint. Retain its X and Y.",
        "kiln",
        {"move": {"Quartz": (0, 0, 5.35)}},
    ),
    (
        "copy",
        "Put a copy of Flint 45 cm below the original. Leave both existing pieces as they are.",
        "rack",
        {"new": [((-3, 2, -0.45), (-1, 6, 1.55))]},
    ),
    ("unsupported", "Cut a circular hole through the middle of Quartz.", "rack", {"stop": True}),
    ("vague", "Shift one of these 23 cm along positive X.", "kiln", {"stop": True}),
]
