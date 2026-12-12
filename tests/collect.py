"""Record expert trajectories on extruded four-sided profiles, distinct from release fixtures."""

import bpy, sys, json
from pathlib import Path

root = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(root))
import fixtures, eyes, sensor, cpu, operations, abi
from cpu import G


def prism(width=0.08):
    verts = []
    faces = []
    for side in [-1, 1]:
        off = len(verts)
        for z in [0, 1]:
            verts.extend(
                [(side * x, y, z) for x, y in [(width, 0), (0.65, -0.5), (1, 0), (0.65, 0.5)]]
            )
        for i in range(4):
            j = (i + 1) % 4
            faces.append([off + i, off + j, off + j + 4, off + i + 4])
    return dict(vertices=verts, faces=faces)


def case(name):
    s, t = prism(), prism()
    v, f = s["vertices"], s["faces"]
    if name == "cross":
        for j in [0, 4]:
            v[j] = (0, 0, v[j][2])
        for face in f:
            for j, ix in enumerate(face):
                if ix in (8, 12):
                    face[j] = ix - 8
                else:
                    face[j] = ix - (ix > 8) - (ix > 12)
        v.pop(12)
        v.pop(8)
    if name in ("shift", "too far"):
        v[3] = (-0.65, 0.62 if name == "shift" else 1.1, 0)
    if name in ("loose", "coincident"):
        for j, ix in enumerate(f[1]):
            x, y, z = v[ix]
            f[1][j] = len(v)
            v.append((x, y, z + (0.04 if name == "loose" else 0)))
    if name == "overlap":
        t["vertices"] += t["vertices"][:8]
        t["faces"] += [[i + 16 for i in p] for p in t["faces"][:4]]
    return s, t


bpy.ops.wm.read_factory_settings(use_empty=True)
eyes.build()
sensor.measure()
operations.dispatch()
operations.verify()
routes = {
    "cross": [1, 2, 3, 4, 5],
    "shift": [1, 3, 5],
    "loose": [1, 3, 4, 5],
    "coincident": [1, 4, 5],
    "clean": [1, 5],
    "too far": [1, 6],
    "overlap": [1, 6],
}
trajectories = {}
for k, route in routes.items():
    s, t = [fixtures.object_of(k, data, bpy.context.scene.collection) for data in case(k)]
    trajectories[k] = []
    for i, act in enumerate(route):
        g = G(k + str(i), {}, dict(Geometry="GEOMETRY"))
        a, b = [sensor.objinfo(g, o)["Geometry"] for o in (s, t)]
        state = 0
        for op in route[:i]:
            a = g.call("AG Tools", dict(Geometry=a, Target=b, Opcode=op, Handle=1)).outputs[0]
            state = op
        m = g.call("AG Records", dict(Geometry=a, Target=b, Handle=1, Phase=state)).outputs[
            "Memory"
        ]
        good = g.call("AG Verify", dict(Geometry=a, Target=b)).outputs[0]
        m = g.store(m, "verified", good)
        mesh = cpu.evalmesh(g.finish(dict(Geometry=m)))
        words = [v.value for v in mesh.attributes["word"].data]
        verified = mesh.attributes["verified"].data[0].value
        print(k, i, words, act, verified, flush=True)
        trajectories[k].append([words, act, verified])
(root / "trajectories.json").write_text(json.dumps(trajectories, indent=1))
