import math

def bounds(o):
    p = [o.matrix_world @ v.co for v in o.data.vertices]
    return [tuple(round(f(v[i] for v in p), 4) for i in range(3)) for f in (min, max)]


def close(a, b):
    return len(a) == len(b) and all(abs(x - y) < 0.0002 for x, y in zip(a, b))


def box(o, low, high):
    a, b = bounds(o)
    return close(a, low) and close(b, high)


def faces(o):
    return sorted(
        tuple(
            sorted(
                tuple(round(x, 5) for x in o.matrix_world @ o.data.vertices[k].co)
                for k in f.vertices
            )
        )
        for f in o.data.polygons
    )


def snapshot(o):
    return (
        tuple(tuple(round(x, 6) for x in o.matrix_world @ v.co) for v in o.data.vertices),
        faces(o),
    )
