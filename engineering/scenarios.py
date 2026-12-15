"""Generate a bounded covering grid and reproducible valid interior samples."""

import itertools
import json
import math
from pathlib import Path
import random
import sys
import time
import bpy

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
from regression.extension.runner import components, digest

ASSETS = {
    "led": ("LED-Text-Display", "Density", 64),
    "tube": ("Path • missing", "Scale", 2),
    "array": ("Cyclic", "Count", 10),
}


def discover(asset):
    name, control, cap = ASSETS[asset]
    obj = bpy.context.scene.objects[name]
    mod = obj.modifiers[0]
    sockets = [
        p
        for p in mod.node_group.interface.items_tree
        if getattr(p, "in_out", "") == "INPUT" and p.name == control
    ]
    if len(sockets) != 1:
        raise ValueError(f"Expected one exposed {control} socket")
    port = sockets[0]
    default = (
        mod[port.identifier]
        if asset == "led"
        else getattr(mod.properties.inputs, port.identifier).value
    )
    return (
        obj,
        mod,
        dict(
            id=port.identifier,
            name=control,
            default=default,
            minimum=port.min_value,
            maximum=port.max_value,
            safe_max=min(cap, port.max_value),
        ),
    )


def generate(asset, port, seed):
    rng = random.Random(seed)
    low = max(port["minimum"], 0.5 if asset == "tube" else 2)
    hi = port["safe_max"]
    values = [port["default"], low, hi]
    for _ in range(3):
        values.append(
            round(rng.uniform(low, hi), 4) if asset == "tube" else rng.randint(low, hi)
        )
    values = list(dict.fromkeys(values))
    for value, scale, reverse, closed in itertools.product(
        values, [1, 0.5, 2], [False, True], [False, True]
    ):
        if asset == "led" and (reverse or closed):
            continue
        yield dict(value=value, scale=scale, reverse=reverse, closed=closed, length=2)
    if asset == "led":
        for value in rng.sample([x for x in range(low, hi + 1) if x not in values], 30):
            yield dict(value=value, scale=1, reverse=False, closed=False, length=2)
    else:
        for length, reverse, closed in itertools.product(
            [0.1, 20], [False, True], [False, True]
        ):
            yield dict(
                value=port["default"],
                scale=1,
                reverse=reverse,
                closed=closed,
                length=length,
            )


def configure(asset, obj, mod, port, case):
    value = case["value"]
    if not port["minimum"] <= value <= port["safe_max"]:
        raise ValueError("Outside bounded domain")
    obj.scale = (case["scale"],) * 3
    if asset == "led":
        mod[port["id"]] = value
    else:
        getattr(mod.properties.inputs, port["id"]).value = value
        guide = obj if asset == "tube" else mod.properties.inputs.Socket_27.value
        guide.scale = obj.scale
        length = case["length"]
        coords = [(0, 0, 0), (0, 0, length), (length, 0, length)]
        if asset == "array":
            coords = [
                (
                    length * math.cos(i * math.pi / 4),
                    length * math.sin(i * math.pi / 4),
                    0,
                )
                for i in range(8)
            ]
        if case["reverse"]:
            coords.reverse()
        guide.data.splines.clear()
        spline = guide.data.splines.new("POLY")
        spline.points.add(len(coords) - 1)
        spline.use_cyclic_u = case["closed"]
        for point, xyz in zip(spline.points, coords):
            point.co = (*xyz, 1)
    obj.update_tag()


def geometry(obj):
    evaluated = obj.evaluated_get(bpy.context.evaluated_depsgraph_get())
    for modifier in evaluated.modifiers:
        for warning in getattr(modifier, "node_warnings", []):
            if warning.type == "ERROR":
                raise ValueError(warning.message)
    mesh = evaluated.to_mesh()
    try:
        if (
            not mesh
            or not 0 < len(mesh.vertices) <= 100000
            or not 0 < len(mesh.polygons) <= 150000
        ):
            raise ValueError("Empty output or budget exceeded")
        pts = [tuple(evaluated.matrix_world @ v.co) for v in mesh.vertices]
        if any(not math.isfinite(x) for p in pts for x in p):
            raise ValueError("Nonfinite output")
        return (
            dict(
                vertices=len(pts),
                faces=len(mesh.polygons),
                components=components(
                    len(pts), [tuple(e.vertices) for e in mesh.edges]
                ),
                positions=digest(pts),
            ),
            pts,
        )
    finally:
        evaluated.to_mesh_clear()


def run(asset, seed):
    obj, mod, port = discover(asset)
    before, _ = geometry(obj)
    rows = []
    for case in generate(asset, port, seed):
        configure(asset, obj, mod, port, case)
        started = time.monotonic()
        try:
            readings, points = geometry(obj)
            row = dict(case=case, measurements=readings, status="evaluated")
            if asset == "led" and case["value"] == port["default"]:
                origin = obj.location.copy()
                try:
                    obj.location.x += 1
                    _, translated = geometry(obj)
                    row["translation"] = len(points) == len(translated) and all(
                        math.dist((p[0] + 1, p[1], p[2]), q) < 1e-5
                        for p, q in zip(points, translated)
                    )
                finally:
                    obj.location = origin
        except ValueError as e:
            row = dict(case=case, status="inconclusive", reason=str(e))
        row["ms"] = round(1000 * (time.monotonic() - started), 3)
        rows.append(row)
    return dict(
        schema=1,
        asset=asset,
        build=bpy.app.build_hash.decode(),
        seed=seed,
        control=port,
        original=before,
        scenarios=rows,
    )


if __name__ == "__main__":
    kind, seed, target = sys.argv[-3:]
    Path(target).write_text(json.dumps(run(kind, int(seed)), indent=2, allow_nan=False))
