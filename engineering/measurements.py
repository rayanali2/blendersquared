"""World-space measurements in metres. Only recognized closed cuboids get exact overlap."""

import hashlib
import itertools
import json
import math
from collections import defaultdict
import bpy
from engineering.inspect_tool import inspect_object


def islands(points, edges):
    parent = list(range(len(points)))

    def root(i):
        while i != parent[i]:
            parent[i] = parent[parent[i]]
            i = parent[i]
        return i

    for a, b in edges:
        parent[root(a)] = root(b)
    groups = defaultdict(list)
    for i in range(len(points)):
        groups[root(i)].append(i)
    return list(groups.values())


def bounds(pts):
    return tuple((min(axis), max(axis)) for axis in zip(*pts))


def cuboid(ids, box, points, faces):
    if len(ids) != 8 or len(faces) != 6 or any(a == b for a, b in box):
        return False
    corners = set(itertools.product(*box))
    if {points[i] for i in ids} != corners:
        return False
    planes = {
        frozenset(p for p in corners if p[axis] == x)
        for axis in range(3)
        for x in box[axis]
    }
    if {frozenset(points[i] for i in face) for face in faces} != planes:
        return False
    return all(
        len(face) == 4
        and all(
            sum(x != y for x, y in zip(points[i], points[j])) == 1
            for i, j in zip(face, face[1:] + face[:1])
        )
        for face in faces
    )


def validate_evaluation(evaluated):
    # Warnings alone miss malformed groups and Blender may return a fallback mesh.
    for mod in evaluated.modifiers:
        if mod.type != "NODES":
            continue
        if not mod.show_viewport or not mod.node_group:
            raise ValueError("Disabled or unbound Geometry Nodes modifier")
        if any(w.type == "ERROR" for w in getattr(mod, "node_warnings", [])):
            raise ValueError("Geometry Nodes reported an evaluation error")
        output = next(
            (
                n
                for n in mod.node_group.nodes
                if n.type == "GROUP_OUTPUT" and n.is_active_output
            ),
            None,
        )
        if not output or not any(
            s.type == "GEOMETRY" and s.enabled and s.is_linked for s in output.inputs
        ):
            raise ValueError("Missing or disconnected active geometry output")


def measure(ob, reference=None, dependencies=True):
    evaluated = ob.evaluated_get(bpy.context.evaluated_depsgraph_get())
    if evaluated.type != "MESH":
        raise ValueError("A mesh output is required")
    validate_evaluation(evaluated)
    mesh = evaluated.data
    if len(mesh.vertices) > 250000 or len(mesh.polygons) > 250000:
        raise ValueError("Geometry inspection budget exceeded")
    scale = bpy.context.scene.unit_settings.scale_length
    points = [tuple((evaluated.matrix_world @ v.co) * scale) for v in mesh.vertices]
    invalid = sum(not math.isfinite(x) for p in points for x in p)
    result = dict(
        nonfinite_count=invalid,
        empty=int(not points),
        vertices=len(points),
        faces=len(mesh.polygons),
    )
    if dependencies:
        record = inspect_object(ob, "runtime")
        result["missing_dependencies"] = sum(
            bool(d.get("missing")) for d in record["dependencies"]
        ) + sum("error" in m for m in record["modifiers"])
    if invalid:
        return {k: result[k] for k in ("nonfinite_count",)}
    edges = [tuple(e.vertices) for e in mesh.edges]
    faces = [tuple(p.vertices) for p in mesh.polygons]
    signature = hashlib.sha256(json.dumps([points, edges, faces]).encode()).hexdigest()
    result["geometry_hash"] = signature
    if reference:
        result["changed"] = int(reference != signature)
    groups = islands(points, edges)
    result["components"] = len(groups)
    if not groups:
        return result
    for axis, (lo, hi) in zip("xyz", bounds(points)):
        result["extent_" + axis] = hi - lo
        result["min_" + axis] = lo
        result["max_" + axis] = hi
    boxes = [bounds([points[i] for i in group]) for group in groups]
    centers = [
        tuple(math.fsum(points[i][j] for i in ids) / len(ids) for j in range(3))
        for ids in groups
    ]
    result["duplicate_centers"] = len(centers) - len(set(centers))
    if 1 < len(groups) <= 512:
        result["min_center_distance"] = min(
            math.dist(a, b) for a, b in itertools.combinations(centers, 2)
        )
    if len(groups) <= 512 and all(len(g) == 8 for g in groups):
        owner = {v: i for i, g in enumerate(groups) for v in g}
        polygons = defaultdict(list)
        for f in faces:
            polygons[owner[f[0]]].append(f)
        if all(
            cuboid(group, boxes[i], points, polygons[i])
            for i, group in enumerate(groups)
        ):
            result["intersections"] = sum(
                all(max(a, c) < min(b, d) for (a, b), (c, d) in zip(left, right))
                for left, right in itertools.combinations(boxes, 2)
            )
    return result
