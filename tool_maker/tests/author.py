"""Run with --live for loopback llama.cpp. The other tests never use a server."""
from pathlib import Path
import sys
from unittest.mock import patch

sys.path.insert(0, str(Path(__file__).resolve().parents[2]))
from tool_maker import author
from tool_maker.contract import EXAMPLES

good = dict(version=1, tolerance_m=0.1,
            extract_a="vertices", extract_b="tips", predicate="nearest",
            evidence="if_fail_highlight", finish="report")

with patch.object(author.Planner, "infer") as infer:
    infer.side_effect = [{"code": ["bad"]}, good]
    assert author.generate("try again") == EXAMPLES[1]
    assert infer.call_count == 2
    for result in ({"question": "What distance?"}, {**good, "extract_a": "bounds"},
                   {**good, "tolerance_m": 11}, {**good, "private": "unexpected"}):
        infer.side_effect = [result, result]
        try:
            author.generate("invalid")
        except ValueError:
            continue
        raise AssertionError(result)

if "--live" in sys.argv:
    from time import monotonic
    import json
    for request, expected in zip([
        "Flag obstacles B penetrating the supplied door clearance boxes A by more than 1 cm. Highlight clashes.",
        "Highlight required mesh vertices in A with no railing curve endpoint in B within 100 mm.",
        "For each open curve tip in A check for a matching mesh vertex in B within 0.25 m. Report only.",
    ], [*EXAMPLES, dict(version=1, a="curve", b="mesh", tolerance_m=0.25,
                       code=["tips", "vertices", "nearest", "report"])]):
        start = monotonic()
        actual = author.generate(request)
        print(json.dumps(dict(request=request, actual=actual, seconds=round(monotonic()-start, 3))))
        assert actual == expected, actual
print("Author tests passed")
