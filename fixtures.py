"""Scene data only. No precomputed observations or corrections."""

from pathlib import Path
import json, copy

F = json.loads(Path(__file__).with_name("fixtures.json").read_text())


def pair(i):
    src, dst = copy.deepcopy(F["old" if i == 0 else "fixed"]), copy.deepcopy(F["fixed"])
    if i in (1, 3):
        if i == 3:
            # Peel a quad away from its neighbors. Snapping leaves a disconnected seam.
            for j, index in enumerate(src["faces"][0]):
                pt = src["vertices"][index].copy()
                pt[1] -= 0.12
                src["faces"][0][j] = len(src["vertices"])
                src["vertices"].append(pt)
        else:
            for j in [1, 4]:
                src["vertices"][j][0] = -0.25
    if i == 4:
        dst["vertices"] += copy.deepcopy(dst["vertices"][:6])
        dst["faces"] += [[i + 12 for i in f] for f in dst["faces"][:3]]
    return src, dst


def object_of(label, data, c):
    import bpy

    mesh = bpy.data.meshes.new(label + " • mesh")
    mesh.from_pydata(data["vertices"], [], data["faces"])
    mesh.update()
    obj = bpy.data.objects.new(label, mesh)
    c.objects.link(obj)
    obj.hide_render = True
    obj.hide_set(True)
    return obj


def install():
    import bpy

    fixtures = []
    for i, label in enumerate(
        ["Historic tube", "Inset tips", "Control", "Detached face", "Overlapping target"]
    ):
        c = bpy.data.collections.new(f"{i+1:02d}   /   " + label)
        bpy.context.scene.collection.children.link(c)
        fixtures.append(
            tuple(
                object_of(label + "  •  " + role, data, c)
                for data, role in zip(pair(i), ("Input", "Reference"))
            )
        )
    return fixtures
