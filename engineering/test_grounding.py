"""These safeguards can reject a proposed measure but cannot choose one."""

from engineering.rules import EVIDENCE, REGISTRY, grounded

assert EVIDENCE.keys() == REGISTRY.keys()
for key, request, want in [
    ("nonfinite_count", "check for overlapping boxes", False),
    ("intersections", "check for overlapping boxes", True),
    ("min_x", "outermost point on world x", False),
    ("max_x", "rightmost point on world x", True),
    ("duplicate_centers", "the bounding box centers", False),
    ("min_y", "span on world y", False),
    ("extent_y", "span on world y", True),
    ("extent_y", "span on world x", False),
    ("vertices", "finite vertex positions", False),
    ("components", "check the component centroids", False),
    ("duplicate_centers", "two islands centered together", True),
]:
    assert grounded(key, request) is want, (key, request)
print("METRIC EVIDENCE PASS")
