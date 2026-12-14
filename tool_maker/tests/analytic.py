"""Exercise the reference calculations before evaluating the VM."""

import sys, json
from pathlib import Path

sys.path.insert(0, str(Path(__file__).parent))
from scene import *

cases = json.loads(Path(__file__).with_name("reserved.json").read_text())
for kind in cases:
    a, b = inputs(kind)
    x, y = a.objects[0], b.objects[0]
    for name, n, expected in cases[kind]["cases"]:
        if n is None:
            continue
        if kind == "rail":
            p = y.data.splines[0].points
            p[-1].co.x = n
            if name == "multiple candidates":
                s = y.data.splines.new("POLY")
                s.points.add(1)
                s.points[0].co = (3.02, 0, 0, 1)
                s.points[1].co = (5, 0, 0, 1)
        else:
            y.location.x = n
        C.view_layer.update()
        got = (gaps if kind == "rail" else overlap)(x, y, cases[kind]["tolerance_m"])
        assert got == expected, (name, got, expected)
        print("PASS", name)
