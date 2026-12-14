"""Run the frozen local inference trials on two real scenes."""

import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).parent))
from composition import *
from tool_maker.author import observe, propose, measure

failures = []
for layout in suite["layouts"]:
    a, b = scene(layout)
    evidence = observe(a, b)
    previous = None
    for kind, request, expected in suite["cases"]:
        try:
            p = propose(
                request, evidence, previous if kind == "revise" else None, 18097
            )
            print("MODEL", kind, json.dumps(p), flush=True)
            if kind == "ask":
                assert (
                    "direction" in p["question"].lower()
                    and "distance" in p["question"].lower()
                )
            elif kind == "gap":
                assert "uv" in p["gap"].lower()
            else:
                if kind == "check":
                    assert p["tolerance_m"] == 0.02 and p["code"] == [
                        "bounds",
                        "bounds",
                        "overlap",
                        "if_fail",
                        "highlight",
                        "report",
                    ]
                ob = compile_tool(p, a, b)
                if kind == "check":
                    mod = ob.modifiers[0]
                    mod[mod.node_group.interface.items_tree["Monitor"].identifier] = (
                        False
                    )
                    ob.update_tag()
                if kind == "generate":
                    previous = dict(request=request, program=p, result=measure(ob))
                verify(ob, layout, kind)
                assert observe(a, b) == evidence
            print("OK", kind, flush=True)
        except Exception as error:
            failures.append(kind)
            print("ERROR", kind, repr(error), flush=True)

assert not failures, failures
