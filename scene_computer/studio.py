import bpy

def example(collection, name, center, dims, loose=False, split=False):
    x, y, z = dims
    vs = [
        (x * u * 0.5, y * v * 0.5, z * w)
        for w in [0, 1]
        for u, v in [(-1, -1), (1, -1), (1, 1), (-1, 1)]
    ]
    fs = [(3, 2, 1, 0), (4, 5, 6, 7), (0, 1, 5, 4), (1, 2, 6, 5), (2, 3, 7, 6), (3, 0, 4, 7)]
    if loose:
        vs.extend([(-0.74, 0.38, 0.54), (0.28, -0.94, 0.15), (-0.78, -0.6, 0.76)])
    if split:
        vs.extend(vs[4:8])
        fs[1] = (8, 9, 10, 11)
    mesh = bpy.data.meshes.new(name + " mesh")
    mesh.from_pydata(vs, [], fs)
    mesh.update()
    obj = bpy.data.objects.new(name, mesh)
    collection.objects.link(obj)
    obj.location = center
    obj.hide_render = True
    obj.hide_set(True)
    return obj
