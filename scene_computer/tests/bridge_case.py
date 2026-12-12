"""Frozen input and scoring rule. Model calls are never specified by the test."""

REQUEST = "Give these blocks a shared lid. Make a box as wide and deep as their combined footprint, a quarter metre thick, resting flush on top."
# Blender units = m. Each input is a cube of side two scaled by the fixture.
SCENES = [
    [((-1.5, 0, 0), (1, 1, 1)), ((1, 0.25, 0.5), (0.5, 0.75, 1))],
    [((-2, 0, 0), (1, 1, 1)), ((2, -0.5, 1), (1, 1, 1))],
]
# Independently measured corners of each expected lid.
EXPECTED = [((-2.5, -1, 1.5), (1.5, 1, 1.75)), ((-3, -1.5, 2), (3, 1, 2.25))]
