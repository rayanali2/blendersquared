"""Fresh-file regression for competing candidates in either direction."""

import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).parent))
from scene import *

assert not bpy.app.online_access and not C.preferences.filepaths.use_scripts_auto_execute
o = carrier()
a, b = inputs("rail")
bind(o, a, b)
setport(o, "Monitor", False)
sites = a.objects[0].data.vertices
tips = b.objects[0].data.splines[0].points


def expect(label, expected):
    result = read(o)
    print(label, result, flush=True)
    assert result["status"] == expected
    assert bool(result["faces"]) == (expected == 1)


sites[1].co.x = 0.08
tips[0].co.x = 0.04
expect("shared tip", 2)
m = o.evaluated_get(C.evaluated_depsgraph_get()).data
fields = ("tm_status", "tm_candidate", "tm_claims")
claims = [
    tuple(m.attributes[f].data[i].value for f in fields)
    for i, tag in enumerate(m.attributes["tm_finding"].data)
    if tag.value
]
assert len(claims) == 2 and claims[0] == claims[1] and claims[0][::2] == (2, 2)
tips[0].co.x, tips[-1].co.x = 0, 3
sites[1].co.x = 3
expect("distinct tips on same object", 0)
tips[0].co.x, tips[-1].co.x = 3, 0
expect("reversed", 0)
tips[0].co.x = 2
expect("unmatched site cannot claim a tip", 1)
tips[0].co.x = 3
path(b, "Second candidate", [[(3.01, 0, 0), (5, 0, 0)]])
expect("two eligible candidates", 2)
a2 = collection("Split requirements")
mesh(a2, "First", [(0, 0, 0)])
mesh(a2, "Second", [(0.08, 0, 0)])
bind(o, a2, b)
expect("one tip across two objects", 2)
print("DISTINCT PASS")
