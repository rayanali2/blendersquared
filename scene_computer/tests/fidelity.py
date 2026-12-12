"""Check data owned by a selected mesh through actual native edit and Apply."""

import bpy, sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
from extension.bridge import Session
from extension.contract import call
from studio import example


def layers(o):
    m = o.data
    return dict(
        materials=[x.name if x else None for x in m.materials],
        assignment=[p.material_index for p in m.polygons],
        seams=[tuple(sorted(e.vertices)) for e in m.edges if e.use_seam],
        uv={u.name: [tuple(v.uv) for v in u.data] for u in m.uv_layers},
        groups=[
            (
                g.name,
                [(v.index, w.weight) for v in m.vertices for w in v.groups if w.group == g.index],
            )
            for g in o.vertex_groups
        ],
        custom=[v.value for v in m.attributes["temperature"].data][:8],
    )


C = bpy.context
for loose in (False, True):
    bpy.ops.wm.read_factory_settings(use_empty=True)
    o = example(C.scene.collection, "Finch", (0, 0, 0), (2, 2, 2), loose=loose)
    o.hide_set(False)
    o.select_set(True)
    m = o.data
    for idx in range(2):
        m.materials.append(bpy.data.materials.new(f"Material {idx}"))
        u = m.uv_layers.new(name=f"UV{idx}")
        for i, v in enumerate(u.data):
            v.uv = (i / 100, (i + idx) / 100)
    for i, f in enumerate(m.polygons):
        f.material_index = i % 2
    m.edges[4].use_seam = True
    group = o.vertex_groups.new(name="Support")
    group.add([0, 1, 3], 0.65, "REPLACE")
    a = m.attributes.new("temperature", "FLOAT", "POINT")
    for i, v in enumerate(a.data):
        v.value = i + 0.125
    before = layers(o)
    s = Session(C)
    s.request = "Prune loose vertices" if loose else "Move Finch up 1 m"
    s.bind(
        {
            "steps": [
                (
                    dict(op="prune", target="Finch")
                    if loose
                    else dict(op="move", target="Finch", direction="+Z", metres=1)
                )
            ]
        }
    )
    c = call("prune", 1) if loose else call("move", 1, vector=[0, 0, 1])
    for cmd in (c, call("accept")):
        r = s.execute(cmd)
        assert r["code"] == "OK", r
    r = s.apply()
    assert r["code"] == "OK", r
    after = layers(o)
    for key in before:
        if before[key] != after[key]:
            print("DIFFERENCE", key, str(before[key])[:110], str(after[key])[:110])
    assert before == after
    assert len(o.data.vertices) == 8
    print("PASS", c["op"], list(before))
    s.discard()
s = Session(C)
s.request = "Move Finch up 1 m"
s.bind({"steps": [dict(op="move", target="Finch", direction="+Z", metres=1)]})
for cmd in (call("move", 1, vector=[0, 0, 1]), call("accept")):
    assert s.execute(cmd)["code"] == "OK"
o.vertex_groups[0].add([0], 0.125, "REPLACE")
assert s.apply()["code"] == "STALE"
s.discard()
print("PASS stale vertex group edit rejected")
