"""Author in a disposable UI profile, through the installed add-on only."""

import sys, json, os, traceback
from pathlib import Path
from mathutils import Euler

sys.path.insert(0, str(Path(__file__).parent))
import bpy

C = bpy.context

package, dest, kind = sys.argv[-3:]
out = Path(dest)
out.mkdir(parents=True, exist_ok=True)
bpy.context.preferences.view.show_splash = False


def snap(name):
    yield 0.45
    bpy.ops.wm.redraw_timer(type="DRAW_WIN_SWAP", iterations=2)
    bpy.ops.screen.screenshot(filepath=str(out / (kind + "-" + name + ".png")))


def run():
    yield 0.55
    repo = next(r for r in C.preferences.extensions.repos if r.module == "user_default")
    assert Path(repo.directory).is_relative_to(
        Path(os.environ["BLENDER_USER_RESOURCES"])
    )
    assert bpy.ops.extensions.package_install_files(
        filepath=package, repo=repo.module, enable_on_install=True
    ) == {"FINISHED"}
    api = sys.modules["bl_ext.user_default.blender_squared_tool_maker"]
    ob = C.scene.objects["HeightFault"]
    for obj in C.scene.objects:
        obj.hide_set(obj != ob)
    C.view_layer.objects.active = ob
    ob.select_set(True)
    area = next(a for a in C.screen.areas if a.type == "VIEW_3D")
    v = area.spaces.active
    v.show_region_ui = True
    v.overlay.show_overlays = False
    yield 0.7
    next(r for r in area.regions if r.type == "UI").active_panel_category = "Blender²"
    settings = C.scene.tm_author
    settings.port = 18097
    settings.expectation = "The height must be exactly 2 metres"
    settings.destination = str(out / "rules.json")
    for action in [
        "inspect",
        "create",
        "run",
        "investigate",
        "view",
        "save",
        "preview",
    ]:
        assert bpy.ops.tm.engineering(action=action) == {"FINISHED"}, settings.finding
        print(action, settings.finding, flush=True)
    assert json.loads(settings.patch)["verified"]
    assert ob.dimensions.z == 0.5
    v.region_3d.view_distance = 5
    v.region_3d.view_rotation = Euler((1.2, 0, 0.42)).to_quaternion()
    v.region_3d.view_perspective = "ORTHO"
    yield from snap("before")
    bpy.ops.ed.undo_push(message="Before change")
    assert bpy.ops.tm.engineering(action="apply") == {"FINISHED"}
    yield from snap("after")
    assert ob.dimensions.z == 2
    bpy.ops.ed.undo_push(message="After change")
    with C.temp_override(area=area):
        assert bpy.ops.ed.undo() == {"FINISHED"}
    yield 0.5
    assert C.scene.objects["HeightFault"].dimensions.z == 0.5
    print("PANEL UNDO PASS", flush=True)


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
