"""Independent recipient fixtures. No compiler, model or add-on imports."""

import bpy
from itertools import product
from mathutils import Vector
from time import perf_counter

C = bpy.context


def collection(name):
    c = bpy.data.collections.new(name)
    C.scene.collection.children.link(c)
    return c


def add(c, data):
    ob = bpy.data.objects.new(data.name, data)
    c.objects.link(ob)
    return ob


def mesh(c, name, coords, faces=()):
    m = bpy.data.meshes.new(name)
    m.from_pydata(coords, [], faces)
    m.update()
    return add(c, m)


def box(c, name, center, size):
    ob = mesh(
        c,
        name,
        list(product(*[(-v / 2, v / 2) for v in size])),
        [(0, 1, 3, 2), (4, 6, 7, 5), (0, 4, 5, 1), (2, 3, 7, 6), (0, 2, 6, 4), (1, 5, 7, 3)],
    )
    ob.location = center
    return ob


def path(c, name, segments):
    curve = bpy.data.curves.new(name, "CURVE")
    curve.dimensions = "3D"
    for segment in segments:
        s = curve.splines.new("POLY")
        s.points.add(len(segment) - 1)
        for p, v in zip(s.points, segment):
            p.co = (*v, 1)
    return add(c, curve)


def inputs(kind):
    a, b = collection("A • Required"), collection("B • Candidates")
    if kind == "clearance":
        volume = box(a, "Swing envelope", (2, 1, 1), (4, 2, 2))
        volume.display_type = "WIRE"
        obstacle = box(b, "Stop", (3.5, 1, 1), (0.2,) * 3)
        obstacle.color = (1, 0.55, 0.05, 1)
    else:
        mesh(a, "Sockets", [(0, 0, 0), (3, 0, 0)])
        path(b, "Top rail", [[(0, 0, 0), (0, 0, 1.2), (2.6, 0, 1.2), (2.6, 0, 0)]])
    return a, b


def setport(o, key, value):
    mod = o.modifiers[0]
    mod[mod.node_group.interface.items_tree[key].identifier] = value
    o.update_tag()


def bind(o, a, b):
    setport(o, "A", a)
    setport(o, "B", b)


def read(o):
    t = perf_counter()
    C.view_layer.update()
    m = o.evaluated_get(C.evaluated_depsgraph_get()).data

    def value(k):
        assert k in m.attributes and len(m.attributes[k].data), (k, list(m.attributes.keys()))
        return m.attributes[k].data[0].value

    return dict(
        status=value("tm_status"),
        mask=value("tm_mask"),
        steps=value("tm_steps"),
        vertices=len(m.vertices),
        faces=len(m.polygons),
        ms=round((perf_counter() - t) * 1000, 3),
    )


def carrier():
    return next(o for o in C.scene.objects if any(m.type == "NODES" for m in o.modifiers))


def snapshot(c):
    return [
        (
            o.name,
            tuple(map(tuple, o.matrix_world)),
            (
                tuple(map(tuple, [v.co for v in o.data.vertices]))
                if o.type == "MESH"
                else [[tuple(v.co) for v in s.points] for s in o.data.splines]
            ),
        )
        for o in c.objects
    ]


def overlap(a, b, eps):
    points = lambda obj: [obj.matrix_world @ v.co for v in obj.data.vertices]
    x, y = points(a), points(b)
    penetration = min(
        min(max(p[i] for p in x), max(p[i] for p in y))
        - max(min(p[i] for p in x), min(p[i] for p in y))
        for i in range(3)
    )
    return int(penetration > eps + 1e-5)


def gaps(a, b, eps):
    tips = [b.matrix_world @ Vector(s.points[i].co[:3]) for s in b.data.splines for i in (0, -1)]
    candidates = [
        [j for j, t in enumerate(tips) if (t - a.matrix_world @ v.co).length <= eps + 1e-5]
        for v in a.data.vertices
    ]
    claims = [ids[0] for ids in candidates if len(ids) == 1]
    if any(len(ids) > 1 for ids in candidates) or len(set(claims)) != len(claims):
        return 2
    return int(any(not ids for ids in candidates))
