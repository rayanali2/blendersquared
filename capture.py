"""Render the live terminal with two external camera angles, without saving scene changes.

preview.png uses the original scene and Workbench camera. hero.png uses Cycles
with temporary metallic hardware, a studio backdrop and three softboxes. Neither
image changes the inner display, committed geometry or generated application.
"""

from math import cos, pi, sin
from pathlib import Path
import bpy
from mathutils import Matrix, Vector


def hero(scene):
    camera = scene.camera
    target = Vector((0, -0.78, -0.25))
    camera.location = (14, 5.8, 51)
    z = (camera.location - target).normalized()
    x = Vector((0, 1, 0)).cross(z).normalized()
    y = z.cross(x)
    camera.rotation_euler = Matrix((x, y, z)).transposed().to_euler()
    camera.data.type = "PERSP"
    camera.data.lens = 94
    scene.render.resolution_x = 2400
    scene.render.resolution_y = 1600
    scene.render.engine = "CYCLES"
    cycles = scene.cycles
    cycles.samples = 12
    cycles.use_denoising = True
    cycles.max_bounces = 2
    scene.world.color = (0.25, 0.33, 0.49)
    # Stage only the outside of the monitor with softboxes and a matte backdrop.
    # B2_Render, all application geometry, fonts and screen materials stay unchanged.
    hardware = bpy.data.collections["Display • chassis and stand"]
    chassis = {}
    for obj in hardware.objects:
        for index, original in enumerate(obj.data.materials):
            if original.name not in chassis:
                m = bpy.data.materials.new("Studio " + original.name)
                m.use_nodes = True
                b = m.node_tree.nodes.get("Principled BSDF")
                b.inputs["Base Color"].default_value = original.diffuse_color
                b.inputs["Metallic"].default_value = 0.58
                b.inputs["Roughness"].default_value = 0.4
                chassis[original.name] = m
            obj.data.materials[index] = chassis[original.name]
    for ob in scene.objects:
        if ob.type == "MESH" and hardware not in ob.users_collection:
            ob.visible_diffuse = False
            ob.visible_glossy = False
            ob.visible_shadow = False
    floor = bpy.data.materials.new("Matte stage")
    floor.use_nodes = True
    b = floor.node_tree.nodes.get("Principled BSDF")
    b.inputs["Base Color"].default_value = (0.037, 0.054, 0.095, 1)
    b.inputs["Roughness"].default_value = 0.82
    profile = [(-6.582, 50)]
    for i in range(33):
        t = pi * i / 64
        profile.append((3.418 - 10 * cos(t), -6 - 10 * sin(t)))
    profile.append((50, -16))
    backdrop = bpy.data.meshes.new("Seamless backdrop")
    backdrop.from_pydata(
        [(x, y, z) for y, z in profile for x in (-90, 90)],
        [],
        [(i, i + 1, i + 3, i + 2) for i in range(0, len(profile) * 2 - 2, 2)],
    )
    for poly in backdrop.polygons:
        poly.use_smooth = True
    backdrop.materials.append(floor)
    scene.collection.objects.link(bpy.data.objects.new("Studio sweep", backdrop))
    for name, power, size, color, position, aim in [
        ("Key", 2200, 10, (0.92, 0.98, 1), (-9, 12, 11), (0, 0, 0)),
        ("Edge", 1500, 7, (0.38, 0.70, 1), (11, 5, -5), (0, 0, 0)),
        ("Fill", 950, 6, (0.50, 0.65, 0.97), (-7, 4, -13), (-6, -5, -10)),
    ]:
        light = bpy.data.lights.new(name, "AREA")
        light.energy = power
        light.size = size
        light.color = color
        ob = bpy.data.objects.new(name, light)
        scene.collection.objects.link(ob)
        ob.location = position
        ob.rotation_euler = (Vector(aim) - ob.location).to_track_quat("-Z", "Y").to_euler()


if __name__ == "__main__":
    folder = Path(__file__).resolve().parent / "dist"
    bpy.ops.wm.open_mainfile(
        filepath=str(folder / "BlenderComputer-Slice2.blend"), use_scripts=False
    )
    scene = bpy.context.scene
    carrier = bpy.data.objects["B2_State"]
    source = carrier.data
    print(
        "Actual CPU trace",
        {a.name: a.data[0].value for a in source.attributes if a.name.startswith("bc_")},
    )
    assert source.attributes["bc_steps"].data[0].value > 0
    projected = carrier.evaluated_get(bpy.context.evaluated_depsgraph_get()).data
    assert "bc_metric" in projected.attributes
    for filename in ("preview.png", "hero.png"):
        if filename == "hero.png":
            hero(scene)
        scene.render.filepath = str(folder / filename)
        bpy.ops.render.render(write_still=True)
