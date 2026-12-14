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
    assert Path(repo.directory).is_relative_to(Path(os.environ["BLENDER_USER_RESOURCES"]))
    assert bpy.ops.extensions.package_install_files(
        filepath=package, repo=repo.module, enable_on_install=True
    ) == {"FINISHED"}
    api = sys.modules["bl_ext.user_default.blender_squared_tool_maker"]
    for obj in list(C.scene.objects):
        bpy.data.objects.remove(obj, do_unlink=True)
    a, b = inputs(kind)
    area = next(a for a in C.screen.areas if a.type == "VIEW_3D")
    v = area.spaces.active
    v.region_3d.view_location = (1, -0.4, 0.4)
    v.region_3d.view_distance = 8.6
    v.region_3d.view_rotation = Euler((0.82, 0, 0.16)).to_quaternion()
    v.region_3d.view_perspective = "ORTHO"
    v.shading.color_type = "MATERIAL"
    v.overlay.show_cursor = False
    v.overlay.show_outline_selected = False
    v.show_region_ui = True
    yield 0.6
    next(r for r in area.regions if r.type == "UI").active_panel_category = "Blender²"
    settings = C.scene.tm_author
    settings.port = int(os.environ.get("TM_PORT", "8097"))
    settings.request = json.loads(Path(__file__).with_name("prompts.json").read_text())[kind][0]
    settings.a, settings.b = a, b
    yield from snap("request")
    start = perf_counter()
    assert bpy.ops.tm.generate() == {"FINISHED"}
    assert settings.program, settings.message
    p = json.loads(settings.program)
    print("GENERATED", kind, p, round(perf_counter() - start, 2), flush=True)
    assert p == api.validate(p)
    assert p["code"] == (
        ["bounds", "bounds", "overlap"] if kind == "clearance" else ["vertices", "tips", "nearest"]
    ) + ["if_fail", "highlight", "report"]
    assert p["tolerance_m"] == (0.01 if kind == "clearance" else 0.1)
    yield from snap("program")
    assert bpy.ops.tm.preview() == {"FINISHED"}
    assert read(settings.preview)["status"] == 1
    yield from snap("preview")
    assert bpy.ops.tm.share(filepath=str(out / (kind + "-empty.blend"))) == {"FINISHED"}
    api.share(settings.preview, str(out / (kind + ".blend")), include_inputs=True)
    print("AUTHOR PASS", kind, flush=True)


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
