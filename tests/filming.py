"""Frame the native viewport during the optional GUI recording."""

from pathlib import Path

import bpy
from bpy_extras.view3d_utils import location_3d_to_region_2d
from mathutils import Vector, Euler


def toggle(context):
    area, region, _ = context()
    with bpy.context.temp_override(area=area, region=region):
        bpy.ops.screen.screen_full_area(use_hide_panels=True)


def focus(context):
    toggle(context)
    yield 0.5
    area, region, space = context()
    rv = space.region_3d

    def project(x, y):
        return location_3d_to_region_2d(region, rv, Vector((x, y, 0)))

    extent = project(8, 4.5) - project(-8, -4.5)
    rv.view_distance *= max(extent.x / region.width, extent.y / region.height) * 1.005
    rv.view_location = (0, 0, 0)
    area.tag_redraw()
    yield 0.5


def restore(context):
    toggle(context)
    yield 0.45
    area, region, space = context()
    space.region_3d.view_distance = 14.2
    space.region_3d.view_location = (0, -0.8, 0)
    area.tag_redraw()
    yield 0.5


def pullback(context, capture, folder):
    area, region, space = context()
    rv = space.region_3d
    distance = rv.view_distance
    rv.view_perspective = "PERSP"
    for i in range(48):
        u = i / 47
        u = u * u * (3 - 2 * u)
        rv.view_rotation = Euler((-0.18 * u, 0.52 * u, 0)).to_quaternion()
        rv.view_distance = distance * (1 + 0.55 * u)
        rv.view_location = (1.15 * u, -0.8 * u, 0)
        area.tag_redraw()
        yield 0.06
        bpy.ops.screen.screenshot(filepath=str(Path(folder) / f"orbit-{i:02}.png"))
    capture("oblique")
    toggle(context)
    yield 0.75
    capture("reveal")


def step_cpu(context, capture, prompt, tokens):
    """Drive the actual inspector's exposed modifier inputs. Read its evaluated fields."""
    window = bpy.context.window
    source = window.scene
    window.scene = bpy.data.scenes["02   CPU inspection"]
    yield 0.7
    obj = bpy.data.objects["Step CPU"]
    modifier = obj.modifiers[0]
    ids = {
        s.name: s.identifier
        for s in modifier.node_group.interface.items_tree
        if s.in_out == "INPUT" and s.name != "Geometry"
    }
    previous = {s: modifier[key] for s, key in ids.items()}
    try:
        for gas in [8, 16, 64, 112, 160, 208, 224, 227]:
            for name, v in dict(Gas=gas, Prompt=prompt).items():
                modifier[ids[name]] = v
            obj.update_tag()
            yield 0.7
            mesh = obj.evaluated_get(bpy.context.evaluated_depsgraph_get()).data
            state = {
                a.name: a.data[0].value for a in mesh.attributes if a.name.startswith("inspect_")
            }
            print("Inspector", gas, state, flush=True)
            assert state["inspect_steps"] == gas
            assert state["inspect_status"] == (1 if gas == 227 else 8)
            count = min(gas // 16, 14)
            assert state["inspect_count"] == count
            assert [state["inspect_t" + str(i)] for i in range(count)] == tokens[:count]
            context()[0].tag_redraw()
            yield 0.23
            capture(f"cpu-{gas}")
    finally:
        for name, value in previous.items():
            modifier[ids[name]] = value
        obj.update_tag()
        window.scene = source
    yield 0.65
