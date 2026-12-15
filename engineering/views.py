"""Run in a disposable window, select, isolate, frame and capture the evaluated asset."""
import json
import os
from pathlib import Path
import sys
import traceback
import bpy

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
from engineering.inspect_tool import snapshot

name, destination = sys.argv[-2:]
folder = Path(destination)
folder.mkdir(parents=True, exist_ok=True)
C = bpy.context
C.preferences.view.show_splash = False


def capture():
    yield .6
    obj = C.scene.objects[name]
    bpy.ops.object.select_all(action="DESELECT")
    obj.select_set(True)
    C.view_layer.objects.active = obj
    record = snapshot()
    area = next(a for a in C.screen.areas if a.type == "VIEW_3D")
    region = next(r for r in area.regions if r.type == "WINDOW")
    space = area.spaces.active
    space.overlay.show_overlays = False
    space.shading.color_type = "MATERIAL"
    space.shading.type = "SOLID"
    C.preferences.view.smooth_view = 0
    with C.temp_override(area=area, region=region):
        if not space.local_view:
            bpy.ops.view3d.localview(frame_selected=True)
    record["images"] = {}
    for axis in ("FRONT","TOP","RIGHT"):
        with C.temp_override(area=area, region=region):
            bpy.ops.view3d.view_axis(type=axis)
            bpy.ops.view3d.view_selected(use_all_regions=False)
        yield .35
        C.scene.render.resolution_x = 640
        C.scene.render.resolution_y = 480
        C.scene.render.resolution_percentage = 100
        filename = record["revision"][:10] + "-" + axis + ".png"
        C.scene.render.filepath = str(folder / filename)
        C.scene.render.image_settings.file_format = "PNG"
        with C.temp_override(area=area, region=region):
            assert bpy.ops.render.opengl(write_still=True, view_context=True) == {"FINISHED"}
        record["images"][axis] = filename
    (folder/"observation.json").write_text(json.dumps(record, indent=2, allow_nan=False))
    print("INSPECT PASS",record["objects"][0]["output"],flush=True)


sequence = capture()


def tick():
    try:
        return next(sequence)
    except StopIteration:
        bpy.ops.wm.quit_blender()
    except Exception:
        traceback.print_exc()
        sys.stderr.flush()
        os._exit(1)


bpy.app.timers.register(tick)
