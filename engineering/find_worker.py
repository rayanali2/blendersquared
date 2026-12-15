"""Evaluate a batch of Array configurations on the broken and fixed upstream groups."""

import json
from pathlib import Path
import sys
import time
import bpy

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
from engineering.scenarios import discover, configure
from regression.scripts.third import centres


def sample(obj, mod, group):
    mod.node_group = bpy.data.node_groups[group]
    obj.update_tag()
    ev = obj.evaluated_get(bpy.context.evaluated_depsgraph_get())
    mesh = ev.to_mesh()
    try:
        centers = centres(mesh)
        return [list(v) for v in centers]
    finally:
        ev.to_mesh_clear()


def collides(points):
    from math import dist
    from itertools import combinations

    return any(dist(a, b) < 1e-5 for a, b in combinations(points, 2))


def evaluate(case, manifest):
    obj, mod, port = discover("array")
    configure("array", obj, mod, port, case)
    guide = mod.properties.inputs.Socket_27.value
    spline = guide.data.splines[0]
    coordinates = [tuple(p.co) for p in spline.points][: case.get("points", 8)]
    guide.data.splines.clear()
    spline = guide.data.splines.new("POLY")
    spline.points.add(len(coordinates) - 1)
    for p, co in zip(spline.points, coordinates):
        p.co = co
    spline.use_cyclic_u = case["closed"]
    guide.update_tag()
    fixed = sample(obj, mod, manifest["new"])
    before = sample(obj, mod, manifest["old"])
    if len(before) != case["value"] or len(fixed) != len(before):
        raise ValueError("Unexpected number of instances")
    signature = (
        "duplicate_centers" if collides(before) and not collides(fixed) else None
    )
    return dict(case=case, before=before, after=fixed, signature=signature)


if __name__ == "__main__":
    _, source, target, save = sys.argv[-4:]
    manifest = json.loads(Path("regression/cases/third.json").read_text())
    started = time.monotonic()
    rows = []
    for case in json.loads(Path(source).read_text()):
        row = evaluate(case, manifest)
        row["elapsed_ms"] = 1000 * (time.monotonic() - started)
        rows.append(row)
    if save != "-":
        assert len(rows) == 1
        bpy.context.preferences.filepaths.save_version = 0
        bpy.ops.wm.save_as_mainfile(filepath=save, compress=True)
    Path(target).write_text(json.dumps(rows, indent=2))
