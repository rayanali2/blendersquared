"""Capture the actual stock Blender window in an isolated profile."""

import bpy, sys, traceback, os
from pathlib import Path

C = bpy.context
out = Path(sys.argv[-1])
C.preferences.view.show_splash = False


def run():
    yield 1.0
    obj = C.scene.objects["Height investigation"]
    m = obj.modifiers[0]
    for step in (6, 1, 2, 3, 4, 5):
        m[m.node_group.interface.items_tree["Step"].identifier] = step
        obj.update_tag()
        yield 0.5
        bpy.ops.wm.redraw_timer(type="DRAW_WIN_SWAP", iterations=3)
        bpy.ops.screen.screenshot(filepath=str(out / f"step-{step}.png"))
    for value in (500, 2000):
        m[m.node_group.interface.items_tree["Step"].identifier] = 6
        m[m.node_group.interface.items_tree["Target"].identifier] = value
        obj.update_tag()
        yield 0.6
        bpy.ops.wm.redraw_timer(type="DRAW_WIN_SWAP", iterations=3)
        bpy.ops.screen.screenshot(filepath=str(out / f"target-{value}.png"))
    print("CAPTURE PASS", flush=True)


gen = run()


def tick():
    try:
        return next(gen)
    except StopIteration:
        bpy.ops.wm.quit_blender()
    except Exception:
        traceback.print_exc()
        sys.stderr.flush()
        os._exit(1)


bpy.app.timers.register(tick)
