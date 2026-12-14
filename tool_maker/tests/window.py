"""Real-window recipient session. No extension imports. Use a disposable Blender profile."""

import bpy, sys, traceback, os
from pathlib import Path
from mathutils import Euler

sys.path.insert(0, str(Path(__file__).parent))
from scene import *

destination, kind = sys.argv[-2:]
out = Path(destination)
out.mkdir(parents=True, exist_ok=True)
rail = kind == "rail"
bpy.context.preferences.view.show_splash = False


def snap(name):
    yield 0.45
    bpy.ops.wm.redraw_timer(type="DRAW_WIN_SWAP", iterations=2)
    assert bpy.ops.screen.screenshot(filepath=str(out / f"{kind}-{name}.png")) == {"FINISHED"}
    print("WINDOW", kind, name, read(carrier()), flush=True)


def run():
    yield 0.65
    assert not C.preferences.filepaths.use_scripts_auto_execute and not bpy.app.online_access
    assert not any("tool_maker" in s for s in C.preferences.addons.keys())
    obj = carrier()
    bpy.ops.object.select_all(action="DESELECT")
    obj.select_set(True)
    C.view_layer.objects.active = obj
    area = next(a for a in C.screen.areas if a.type == "VIEW_3D")
    v = area.spaces.active
    v.region_3d.view_location = (1.75, 0.55, 0.48)
    v.region_3d.view_distance = 6.8
    v.region_3d.view_rotation = Euler((0.83, 0, 0.24)).to_quaternion()
    v.region_3d.view_perspective = "ORTHO"
    v.shading.color_type = "MATERIAL"
    v.overlay.show_cursor = False
    v.overlay.show_relationship_lines = False
    v.overlay.show_outline_selected = False
    for a in C.screen.areas:
        if a.type == "PROPERTIES":
            a.spaces.active.context = "MODIFIER"
    assert read(obj)["status"] == 1
    if os.getenv("TM_SAVE_STARTER"):
        bpy.ops.wm.save_as_mainfile(filepath=str(out / f"{kind}.blend"), compress=True, copy=True)
    yield from snap("fail")
    if not rail:
        # A real viewport transform via the stock move tool, followed by Undo.
        target = C.scene.objects["Stop"]
        obj.select_set(False)
        target.select_set(True)
        C.view_layer.objects.active = target
        bpy.ops.ed.undo_push(message="Before moving the blocker")
        cursor = dict(x=area.x + area.width // 2, y=area.y + area.height // 2)
        C.window.event_simulate(type="MOUSEMOVE", value="NOTHING", **cursor)
        yield 0.3
        for k, ch in [("G", "g"), ("X", "x"), ("ONE", "1"), ("RET", "")]:
            C.window.event_simulate(
                type=k, value="PRESS", **cursor, **({"unicode": ch} if ch else {})
            )
            C.window.event_simulate(type=k, value="RELEASE", **cursor)
            yield 0.22
        assert abs(target.location.x - 4.5) < 1e-5 and read(obj)["status"] == 0
        yield from snap("move")
        with C.temp_override(area=area):
            assert bpy.ops.ed.undo() == {"FINISHED"}
        yield 0.4
        obj = carrier()
        assert read(obj)["status"] == 1
        bpy.ops.object.select_all(action="DESELECT")
        obj.select_set(True)
        C.view_layer.objects.active = obj
        print("KEYBOARD PASS", flush=True)
    a, b = inputs(kind)
    a.name = "Replacement sites"
    b.name = "Replacement candidates"
    if rail:
        b.objects[0].data.splines[0].points[-1].co.x = 3
    else:
        b.objects[0].location.x = 4.7
    for key in ["A", "B"]:
        old = obj.modifiers[0][obj.modifiers[0].node_group.interface.items_tree[key].identifier]
        for ob in old.objects:
            ob.hide_set(True)
    bind(obj, a, b)
    assert read(obj)["status"] == 0
    yield from snap("pass")
    bpy.ops.ed.undo_push(message="Replacement inputs")
    setport(obj, "B", None)
    assert read(obj)["status"] == 2
    yield from snap("review")
    bpy.ops.ed.undo_push(message="Remove candidate binding")
    with C.temp_override(area=area):
        assert bpy.ops.ed.undo() == {"FINISHED"}
    yield 0.6
    assert read(carrier())["status"] == 0
    setport(carrier(), "Monitor", False)
    assert read(carrier())["faces"] == 0
    bpy.ops.wm.save_as_mainfile(filepath=str(out / f"{kind}-rebound.blend"), compress=True)
    print("WINDOW PASS", kind, flush=True)


it = run()


def tick():
    try:
        return next(it)
    except StopIteration:
        bpy.ops.wm.quit_blender()
    except Exception:
        traceback.print_exc()
        sys.stderr.flush()
        os._exit(1)


bpy.app.timers.register(tick)
