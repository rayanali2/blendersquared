"""Run inside Blender via full_gui_run.py. Only the disposable profile receives the add-on."""

import bpy
from pathlib import Path
import sys
import json
import traceback
import time
from mathutils import Euler

base, output, phase, profile, port, model = sys.argv[sys.argv.index("--") + 1 :]
base, output = Path(base), Path(output)
MODULE = "bl_ext.user_default.blender_squared_bridge"
MOVE = "Move Cube two metres along positive X"
SCALE = "Scale it by a factor of 1.5"
UP = "Move it one metre along positive Z"
BACK = "Move it one metre along positive Y"
bpy.context.preferences.view.show_splash = False


def state():
    return bpy.context.scene.b2_bridge


def cube():
    return bpy.data.objects["Cube"]


def region():
    a = next(a for a in bpy.context.screen.areas if a.type == "VIEW_3D")
    return next(r for r in a.regions if r.type == "UI")


def agent():
    return sys.modules[MODULE]


def snap(stem):
    for a in bpy.context.screen.areas:
        a.tag_redraw()
    yield 0.22
    bpy.ops.wm.redraw_timer(type="DRAW_WIN_SWAP", iterations=3)
    yield 0.15
    assert "FINISHED" in bpy.ops.screen.screenshot(filepath=str(output / (stem + ".png")))
    print("Captured", stem, flush=True)


def mouse(dx, dy):
    global cursor
    r = region()
    cursor = dict(
        x=r.x + round(r.width * dx),
        y=r.y + r.height - round(dy * bpy.context.preferences.system.ui_scale),
    )
    bpy.context.window.event_simulate(type="MOUSEMOVE", value="NOTHING", **cursor)


def press(key, char="", **args):
    evt = bpy.context.window.event_simulate
    evt(type=key, value="PRESS", **({"unicode": char} if char else {}), **cursor, **args)
    evt(type=key, value="RELEASE", **cursor, **args)


def click(dx, dy):
    mouse(dx, dy)
    yield 0.1
    press("LEFTMOUSE")
    yield 0.22


def wait():
    start = time.monotonic()
    while agent()._job and agent()._job.running:
        assert time.monotonic() - start < 220
        yield 0.10


def trace(name):
    data = json.loads(state().trace)
    (output / (name + ".json")).write_text(json.dumps(data, indent=2) + "\n")
    print(name, state().status, data.get("calls"), flush=True)
    return data


def request(text, name, preview=True):
    state().request = text
    assert "FINISHED" in bpy.ops.b2bridge.run()
    yield from wait()
    row = trace(name)
    assert bool(agent()._job) == preview, (name, state().status)
    return row


def check(loc=(0.0, 0.0, 0.0), dims=(2.0, 2.0, 2.0)):
    bpy.context.view_layer.update()
    o = cube()
    for a, b in ((o.location, loc), (o.dimensions, dims)):
        assert max(abs(x - y) for x, y in zip(a, b)) < 1e-4, (tuple(a), b)
    protected = bpy.data.objects["Protected"]
    assert tuple(protected.location) == (-2.5, 0, 0) and tuple(protected.dimensions) == (
        1.0,
        1.0,
        1.0,
    )
    assert len(bpy.data.objects) == 2


def setup():
    repo = next(r for r in bpy.context.preferences.extensions.repos if r.module == "user_default")
    assert Path(repo.directory).is_relative_to(base), repo.directory
    if phase == "install":
        result = bpy.ops.extensions.package_install_files(
            filepath=str(base / "agent.zip"), repo=repo.module, enable_on_install=True
        )
    else:
        result = bpy.ops.preferences.addon_enable(module=MODULE)
    assert "FINISHED" in result and MODULE in sys.modules
    assert Path(agent().__file__).is_relative_to(base)
    print("Isolated extension", agent().__file__, bpy.app.version_string, profile, flush=True)
    config = bpy.context.window_manager.b2_bridge
    config.port = int(port)
    config.model = model
    if phase == "install":
        for o in list(bpy.context.scene.objects):
            if o != cube():
                bpy.data.objects.remove(o, do_unlink=True)
        bpy.ops.mesh.primitive_cube_add(size=1.0, location=(-2.5, 0, 0))
        bpy.context.object.name = "Protected"
        bpy.ops.object.select_all(action="DESELECT")
        cube().select_set(True)
        bpy.context.view_layer.objects.active = cube()
        cube().color = (0.2, 0.47, 0.84, 1)
        bpy.data.objects["Protected"].color = (0.8, 0.49, 0.21, 1)
    a = next(a for a in bpy.context.screen.areas if a.type == "VIEW_3D")
    space = a.spaces.active
    space.show_region_ui = True
    space.shading.color_type = "OBJECT"
    space.region_3d.view_rotation = Euler((1.1, 0, 0.28)).to_quaternion()
    space.region_3d.view_location = (1.3, 0, 0.1)
    space.region_3d.view_distance = 9.0
    space.region_3d.view_perspective = "ORTHO"
    space.overlay.show_cursor = False
    yield 0.65
    region().active_panel_category = "Blender²"
    region().tag_redraw()
    yield 0.6
    assert region().active_panel_category == "Blender²"


def faults():
    r = yield from request("Move Cube up 7 m", "invalid", False)
    assert not r["calls"] and "Invalid" in state().status
    check()
    r = yield from request("Move Cube up 9 m", "recover")
    assert [v["code"] for v in r["results"]] == ["OK", "OK"]
    assert r["planner"][0]["result"]["code"] == "REJECTED"
    assert "FINISHED" in bpy.ops.b2bridge.discard()
    check()
    r = yield from request("Bevel Cube.", "refusal", False)
    assert r["results"][0]["code"] == "REFUSED"
    r = yield from request("Move Cube up 8 m", "repeat", False)
    assert "NO_PROGRESS" in state().status
    state().request = "Move Cube up 6 m"
    bpy.ops.b2bridge.run()
    yield 0.2
    yield from click(0.4, 222)
    assert not agent()._job and "Cancelled" in state().status, state().status
    yield 2.0
    assert not agent()._job and not state().checkpoint and "Cancelled" in state().status
    check()
    yield from snap("cancelled")
    yield from request("Move Cube up 4 m", "before-stale")
    cube().location.z = 1.0
    assert "CANCELLED" in bpy.ops.b2bridge.apply()
    assert "STALE" in state().status
    check((0.0, 0.0, 1.0))
    assert "CANCELLED" in bpy.ops.b2bridge.restore()
    bpy.ops.b2bridge.discard()
    cube().location.z = 0.0
    check()
    yield from request("Move Cube up 5 m", "before-deselect")
    cube().select_set(False)
    assert "CANCELLED" in bpy.ops.b2bridge.apply()
    assert "STALE" in state().status
    bpy.ops.b2bridge.discard()
    cube().select_set(True)
    check()
    print(
        "PASS malformed calls, recovery, refusal, no-progress, cancel, stale and protected object",
        flush=True,
    )
    bpy.ops.b2bridge.reset_history()


def initial():
    check()
    yield from snap("ready")
    yield from click(0.4, 198)
    for ch in MOVE:
        press("SPACE" if ch == " " else ch.upper(), ch)
    press("RET")
    yield 0.44
    assert state().request == MOVE, state().request
    yield from snap("typed")
    yield from click(0.4, 218)
    yield from wait()
    t = trace("move")
    assert agent()._job and state().checkpoint
    assert t["after"]["1"]["center"] == [2.0, 0.0, 0.0]
    check()
    yield from snap("move")
    t = yield from request(SCALE, "scale")
    assert t["after"]["1"]["dimensions"] == [3.0, 3.0, 3.0]
    assert t["planner"][0]["context"]["previous_turns"][-1]["request"] == MOVE
    check()
    yield from snap("scale")
    yield from click(0.22, 244)
    check((2.0, 0.0, 0.0), (3.0, 3.0, 3.0))
    assert not agent()._job and not state().checkpoint
    yield from snap("applied")
    mouse(-1.0, 200)
    yield 0.2
    press("Z", **({"oskey": True} if sys.platform == "darwin" else {"ctrl": True}))
    yield 0.95
    check()
    yield from snap("undo")
    print("PASS native Run, Apply and undo", flush=True)
    with bpy.context.temp_override(
        area=next(a for a in bpy.context.screen.areas if a.type == "VIEW_3D")
    ):
        assert "FINISHED" in bpy.ops.ed.redo()
    yield 0.65
    check((2.0, 0.0, 0.0), (3.0, 3.0, 3.0))
    if profile == "fixture":
        with bpy.context.temp_override(
            area=next(a for a in bpy.context.screen.areas if a.type == "VIEW_3D")
        ):
            bpy.ops.ed.undo()
        yield 0.5
        check()
        yield from faults()
        yield from request(MOVE, "move-again")
        yield from request(SCALE, "scale-again")
        assert "FINISHED" in bpy.ops.b2bridge.apply()
    yield from request(UP, "pending")
    check((2.0, 0.0, 0.0), (3.0, 3.0, 3.0))
    bpy.ops.wm.save_as_mainfile(filepath=str(base / "edited.blend"), compress=True)
    assert state().checkpoint


def reopen():
    check((2.0, 0.0, 0.0), (3.0, 3.0, 3.0))
    assert state().checkpoint and not agent()._job
    assert json.loads(state().history)[-1]["request"] == UP
    assert "FINISHED" in bpy.ops.b2bridge.restore()
    yield from snap("restored")
    check((2.0, 0.0, 0.0), (3.0, 3.0, 3.0))
    assert "FINISHED" in bpy.ops.b2bridge.discard()
    check((2.0, 0.0, 0.0), (3.0, 3.0, 3.0))
    row = yield from request(BACK, "follow-up")
    assert row["planner"][0]["context"]["previous_turns"][-1]["request"] == UP
    assert "FINISHED" in bpy.ops.b2bridge.apply()
    check((2.0, 1.0, 0.0), (3.0, 3.0, 3.0))
    yield from snap("reopened")
    print("PASS save/reopen, explicit replay, discard and follow-up", flush=True)


def integrated():
    sys.path.insert(0, str(Path(__file__).resolve().parent))
    from bridge_case import REQUEST, SCENES, EXPECTED

    C = bpy.context
    if phase == "install":
        cube().name = "Port"
        bpy.ops.mesh.primitive_cube_add(size=2)
        C.object.name = "Starboard"
        bpy.data.objects["Protected"].location.x = -6
    pair = [bpy.data.objects[name] for name in ("Port", "Starboard")]
    space = next(a for a in C.screen.areas if a.type == "VIEW_3D").spaces.active
    space.region_3d.view_distance = 11
    space.region_3d.view_location = (1.25, 0, 0.5)

    def validate(k, applied=False):
        import math

        for ob, (location, scale) in zip(pair, SCENES[k]):
            assert tuple(ob.location) == location and tuple(ob.scale) == scale
            assert len(ob.data.vertices) == 8 and all(
                abs(c) == 1 for v in ob.data.vertices for c in v.co
            )
        assert bpy.data.objects["Protected"].location.x == -6
        assert len(bpy.data.objects) == 3 + int(applied)
        if applied:
            out = bpy.data.objects["Box"]
            assert len(out.data.vertices) == 8 and len(out.data.polygons) == 6 and not out.modifiers
            assert not any(a.name.startswith(("ag_", "b2_")) for a in out.data.attributes)
            points = [out.matrix_world @ v.co for v in out.data.vertices]
            bounds = [[f(p[i] for p in points) for i in range(3)] for f in (min, max)]
            assert all(math.dist(a, b) < 1e-5 for a, b in zip(bounds, EXPECTED[k])), bounds
            print("APPLIED BOUNDS", bounds, flush=True)

    if phase == "reopen":
        assert state().checkpoint and not agent()._job
        validate(1)
        assert "FINISHED" in bpy.ops.b2bridge.restore()
        yield from snap("restored")
        assert "FINISHED" in bpy.ops.b2bridge.apply()
        validate(1, True)
        yield from snap("reopened")
        print("PASS replay and committed measured output", flush=True)
        bpy.ops.wm.save_as_mainfile(filepath=str(base / "committed.blend"), compress=True)
        return
    if phase == "follow":
        assert state().last_result and not state().checkpoint and not agent()._job
        validate(1, True)
        from full_cases import snapshot, bounds

        saved = {o.name: snapshot(o) for o in C.scene.objects if o.name != "Box"}
        assert len(C.selected_objects) == 3
        r = yield from request("Lift it by 18 cm.", "context")
        assert [x["name"] for x in r["before"].values() if x.get("last_applied")] == ["Box"]
        assert "FINISHED" in bpy.ops.b2bridge.apply()
        C.view_layer.update()
        assert bounds(bpy.data.objects["Box"]) == [(-3.0, -1.5, 2.18), (3.0, 1.0, 2.43)]
        assert saved == {o.name: snapshot(o) for o in C.scene.objects if o.name != "Box"}
        yield from snap("context-applied")
        print("PASS live follow-up after reopen and Apply on three selected objects", flush=True)
        return
    programs = []
    for k, inputs in enumerate(SCENES):
        bpy.ops.object.select_all(action="DESELECT")
        for ob, (location, scale) in zip(pair, inputs):
            ob.location = location
            ob.scale = scale
            ob.select_set(True)
        C.view_layer.objects.active = pair[0]
        C.view_layer.update()
        state().request = ""
        if k == 0:
            bpy.ops.wm.save_as_mainfile(
                filepath=str(base / "start.blend"), compress=True, copy=True
            )
        yield from snap("selection" + str(k))
        yield from click(0.4, 198)
        for ch in REQUEST:
            press({" ": "SPACE", ".": "PERIOD", ",": "COMMA"}.get(ch, ch.upper()), ch)
        press("RET")
        yield 0.45
        assert state().request == REQUEST, state().request
        yield from snap("entered" + str(k))
        yield from click(0.4, 218)
        yield from wait()
        data = trace("lid" + str(k))
        state().expanded = True
        yield from snap("monitor" + str(k))
        state().expanded = False
        validate(k)
        assert agent()._job and state().checkpoint
        assert data["sensor"]["native"]["executed"] == 15
        assert all(x["native"]["cpu"] == 1 for x in data["results"])
        measured = data["after"]["3"]
        print("NATIVE BOUNDS", measured["min"], measured["max"], flush=True)
        assert all(
            max(abs(x - y) for x, y in zip(measured[key], expected)) < 1e-5
            for key, expected in zip(("min", "max"), EXPECTED[k])
        )
        programs.append(data["calls"])
        if k == 0:
            yield from click(0.4, 269)
            assert not state().monitor
            yield from snap("wire")
            yield from click(0.22, 244)
            assert not agent()._job and not state().checkpoint
            validate(k, True)
            yield from snap("applied")
            mouse(-1.0, 200)
            yield 0.15
            press("Z", **({"oskey": True} if sys.platform == "darwin" else {"ctrl": True}))
            yield 1.0
            pair = [bpy.data.objects[name] for name in ("Port", "Starboard")]
            validate(k)
            if state().checkpoint:
                assert "FINISHED" in bpy.ops.b2bridge.discard()
            assert not state().checkpoint
            yield from snap("undo")
            if json.loads(state().history):
                bpy.ops.b2bridge.reset_history()
    assert programs[0] != programs[1]
    bpy.ops.wm.save_as_mainfile(filepath=str(base / "edited.blend"), compress=True)
    print(
        "PASS real request entry, different native programs, Apply, Undo, pending save", flush=True
    )


def actions():
    yield from setup()
    if profile == "bridge":
        yield from integrated()
    else:
        yield from (initial() if phase == "install" else reopen())
    print("GUI PASS", flush=True)


def launch():
    it = actions()

    def tick():
        try:
            return next(it)
        except StopIteration:
            pass
        except Exception:
            traceback.print_exc()
        bpy.ops.wm.quit_blender()

    bpy.app.timers.register(tick, first_interval=1)


launch()
