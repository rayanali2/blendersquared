"""Author in a disposable UI profile, through the installed add-on only."""

import sys, json, os, traceback
from pathlib import Path
from mathutils import Euler

sys.path.insert(0, str(Path(__file__).parent))
from scene import *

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
    for obj in list(C.scene.objects):
        bpy.data.objects.remove(obj, do_unlink=True)
    a, b = collection("a"), collection("b")
    ob = mesh(
        a,
        "a",
        [(0, 0, 0), (2, 0, 0), (0, 2, 0), (0, 0, 2)],
        [(0, 2, 1), (0, 1, 3), (1, 2, 3), (2, 0, 3)],
    )
    ob.location.z = 1
    box(b, "b", (0.5, 0, 1), (1, 1, 1))
    area = next(a for a in C.screen.areas if a.type == "VIEW_3D")
    v = area.spaces.active
    v.region_3d.view_location = (-0.5, 0.85, 1.65)
    v.region_3d.view_distance = 10.0
    v.region_3d.view_rotation = Euler((0.82, 0, 0.16)).to_quaternion()
    v.region_3d.view_perspective = "ORTHO"
    v.shading.color_type = "MATERIAL"
    v.overlay.show_cursor = False
    v.overlay.show_outline_selected = True
    v.show_region_ui = True
    yield 0.6
    next(r for r in area.regions if r.type == "UI").active_panel_category = "Blender²"
    settings = C.scene.tm_author
    settings.port = 18097
    cases = json.loads(Path(__file__).with_name("frozen.json").read_text())["cases"]
    settings.a, settings.b = a, b
    settings.request = cases[1][1]
    assert bpy.ops.tm.generate() == {"FINISHED"}
    print("FIRST", settings.program, settings.message, flush=True)
    assert bpy.ops.tm.preview() == {"FINISHED"}
    yield from snap("single")
    assert api.measure(settings.preview)["faces"] == 6
    settings.feedback = cases[2][1]
    assert bpy.ops.tm.generate() == {"FINISHED"}
    print("SECOND", settings.program, settings.message, flush=True)
    bpy.ops.ed.undo_push(message="Before revision")
    assert bpy.ops.tm.preview() == {"FINISHED"}
    yield from snap("pair")
    assert api.measure(settings.preview)["faces"] == 12
    assert bpy.ops.tm.share(filepath=str(out / "portable.blend")) == {"FINISHED"}
    bpy.ops.wm.save_as_mainfile(filepath=str(out / "Author.blend"), compress=True)
    bpy.ops.ed.undo_push(message="After revision")
    with C.temp_override(area=area):
        assert bpy.ops.ed.undo() == {"FINISHED"}
    yield 0.5
    assert api.measure(C.scene.tm_author.preview)["faces"] == 6
    print("UI UNDO PASS", flush=True)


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
