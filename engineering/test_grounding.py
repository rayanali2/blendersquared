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

from engineering.rules import bind_proposal, verdict
import math

for metric, request in (
    ("intersections", "1 intersection is a failure"),
    ("duplicate_centers", "1 duplicate center is an error"),
    ("nonfinite_count", "1 nan is invalid"),
    ("missing_dependencies", "reject 1 missing file"),
):
    for comparison in (">=", "=="):
        assert "question" in bind_proposal(
            request, dict(metric=metric, comparison=comparison, value=1, tolerance=0)
        )
test = bind_proposal(
    "width 52 mm ± 0.25 mm",
    dict(metric="extent_x", comparison="==", value=52, tolerance=0),
)
assert test["value"] == 0.052 and test["tolerance"] == 0.00025
for limit, direction in ((0.052 - 0.00025, -math.inf), (0.052 + 0.00025, math.inf)):
    for value, status in ((limit, "pass"), (math.nextafter(limit, direction), "fail")):
        assert verdict(dict(assertion=test), dict(extent_x=value))["status"] == status
print("BOUNDARIES PASS")
