"""Real F3/keyboard/mouse interaction test. Python observes the base mesh only."""

import hashlib
import json
from pathlib import Path
import sys
import time
import traceback

import bpy
from bpy_extras.view3d_utils import location_3d_to_region_2d
from mathutils import Vector

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))
from agent_screen import BUTTONS, FIELDS

REPORT = ROOT / "reports"
SHOTS = REPORT / "gui"
SHOTS.mkdir(exist_ok=True, parents=True)
SAVE = Path(sys.argv[sys.argv.index("--") + 1]) if "--" in sys.argv else REPORT / "session.blend"
EVENTS = []
FILM = "--video" in sys.argv
if FILM:
    sys.path.insert(0, str(Path(__file__).resolve().parent))
    import filming


def context():
    area = max(
        (a for a in bpy.context.window.screen.areas if a.type == "VIEW_3D"),
        key=lambda a: a.width * a.height,
    )
    region = next(r for r in area.regions if r.type == "WINDOW")
    return area, region, area.spaces.active


def move(x, y):
    global cursor
    _, region, space = context()
    p = location_3d_to_region_2d(region, space.region_3d, Vector((x, y, 0)))
    assert p is not None and 0 <= p.x < region.width and 0 <= p.y < region.height, (x, y, p)
    cursor = dict(x=int(region.x + p.x), y=int(region.y + p.y))
    bpy.context.window.event_simulate(type="MOUSEMOVE", value="NOTHING", **cursor)


def key(name, char="", **mods):
    event = bpy.context.window.event_simulate
    event(type=name, value="PRESS", **({"unicode": char} if char else {}), **cursor, **mods)
    event(type=name, value="RELEASE", **cursor, **mods)


def capture(name):
    path = SHOTS / (name + ".png")
    result = bpy.ops.screen.screenshot(filepath=str(path))
    assert "FINISHED" in result and path.is_file(), path
    print("Captured", name, flush=True)


def world_geometry(obj):
    """Location + connectivity of original mesh data, never the projected panel."""
    vertices = [tuple(obj.matrix_world @ v.co) for v in obj.data.vertices]
    faces = [tuple(p.vertices) for p in obj.data.polygons]
    return vertices, faces


def fixture_digest():
    data = {
        o.name: world_geometry(o)
        for o in bpy.data.objects
        if o.type == "MESH" and o.name.endswith(("  Input", "  Reference"))
    }
    assert len(data) == 10, list(data)
    return hashlib.sha256(json.dumps(data, sort_keys=True).encode()).hexdigest()


def checked_surface(obj):
    # Ignore harmless index changes during native edits while checking each face.
    vertices, faces = world_geometry(obj)
    rounded = [tuple(round(c, 5) for c in p) for p in vertices]
    return sorted(rounded), sorted(sorted(rounded[i] for i in f) for f in faces)


def inspect():
    obj = bpy.data.objects["B2_State"]
    assert bpy.context.view_layer.objects.active == obj
    mesh = obj.data
    fields = {}
    # The state carrier has no separate sentinel. Every point must agree.
    for name in ("case", "stage", "status", "call1", "call2", "call3", "call4", "call5"):
        attr = mesh.attributes.get(name)
        if attr is None:
            fields[name] = 0
            continue
        assert attr.domain == "POINT" and attr.data_type == "INT", name
        data = {v.value for v in attr.data}
        assert len(data) == 1, (name, data)
        fields[name] = data.pop()
    assert fields["stage"] == 0 or all(k in mesh.attributes for k in fields)
    geometry = [
        [tuple(v.co) for v in mesh.vertices],
        [tuple(e.vertices) for e in mesh.edges],
        [tuple(p.vertices) for p in mesh.polygons],
    ]
    signature = hashlib.sha256(json.dumps(geometry).encode()).hexdigest()
    ev = obj.evaluated_get(bpy.context.evaluated_depsgraph_get()).data
    assert len(ev.vertices) > 0
    metrics = {}
    if "bc_metric" in ev.attributes and "bc_readout" in ev.attributes:
        for k, v in zip(ev.attributes["bc_metric"].data, ev.attributes["bc_readout"].data):
            if k.value:
                assert metrics.setdefault(str(k.value), v.value) == v.value
    for i, key in enumerate(FIELDS, 1):
        assert str(i) in metrics, (key, metrics)
        if key.lower() in fields:
            assert metrics[str(i)] == fields[key.lower()], (key, metrics, fields)
    return dict(
        **fields,
        vertices=len(mesh.vertices),
        edges=len(mesh.edges),
        faces=len(mesh.polygons),
        sha256=signature,
        fixtures=fixture_digest(),
        readout=metrics,
    )


def expect(state, case, stage, status):
    assert (state["case"], state["stage"], state["status"]) == (case, stage, status), state
    if stage == 0:
        assert (state["vertices"], state["faces"]) == (1, 0), state
    if stage in (3, 4):
        # Independent regression expectations. No tool reads these values.
        traces = ((1, 2, 3, 4, 5), (1, 3, 5), (1, 5), (1, 3, 4, 5), (1, 6))
        actual = tuple(state[f"call{i}"] for i in range(1, 6) if state[f"call{i}"] > 0)
        assert actual == traces[case], (actual, traces[case])
    if status == 1:
        target = next(
            o
            for o in bpy.data.objects
            if o.name.endswith("  Reference")
            and any(c.name.startswith(f"{case+1:02d} ") for c in o.users_collection)
        )
        assert checked_surface(bpy.data.objects["B2_State"]) == checked_surface(target), state


def apply_check(preview, result):
    expect(result, preview["case"], 4, 1)
    assert result["sha256"] == preview["sha256"], (preview, result)
    assert all(result[f"call{i}"] == preview[f"call{i}"] for i in range(1, 6))


def click(cmd, name, show_search=False):
    """Route actual window events. A screenshot is taken after the host redraws."""
    target = next((b for b in BUTTONS if b["cmd"] == cmd), dict(x=0, y=-4.68))
    move(-1, 0)
    yield 0.09
    key("F3")
    yield 0.23
    for char in "ag click":
        key("SPACE" if char == " " else char.upper(), char)
    yield 0.32
    if show_search:
        context()[0].tag_redraw()
        yield 0.33
        capture("search")
    key("RET")
    yield 0.26
    x = target["x"] - (0.36 * target["w"] if cmd else 0)
    move(x, target["y"])
    yield 0.13

    def stamp():
        attrs = bpy.data.objects["B2_State"].data.attributes
        return tuple(
            attrs[k].data[0].value if k in attrs else 0 for k in ("case", "stage", "status")
        )

    prior = stamp()
    start = time.perf_counter()
    key("LEFTMOUSE")
    observed = None
    if cmd == 0 or (cmd == 7 and prior[2] != 1):
        yield 0.36
    else:
        while stamp() == prior:
            assert time.perf_counter() - start < 12, (cmd, "No state change", prior)
            yield 0.005
        # Includes the window event queue and timer polling. Excludes GPU presentation.
        observed = round(1000 * (time.perf_counter() - start), 3)
        yield 0.22
    context()[0].tag_redraw()
    yield 0.22
    state = inspect()
    record = dict(
        shot=name,
        command=cmd,
        observed_change_ms=observed,
        x=x,
        y=target["y"],
        pixel=cursor.copy(),
        **state,
    )
    EVENTS.append(record)
    print(
        "Click",
        cmd,
        "observed after",
        round(time.perf_counter() - start, 3),
        "s",
        json.dumps(record),
        flush=True,
    )
    if name:
        capture(name)
    return state


def graphs():
    area, _, _ = context()
    area.type = "NODE_EDITOR"
    area.ui_type = "GeometryNodeTree"
    yield 0.5
    editor = area.spaces.active
    editor.pin = True
    editor.show_region_ui = False
    editor.show_region_toolbar = False
    for name in ("AG Agent", "AG Observe ROM", "BC Tensor CPU", "AG Verify", "AG Policy"):
        if name not in bpy.data.node_groups:
            print("Missing graph", name, flush=True)
            continue
        editor.node_tree = bpy.data.node_groups[name]
        area.tag_redraw()
        yield 0.46
        window = next(r for r in area.regions if r.type == "WINDOW")
        with bpy.context.temp_override(area=area, region=window):
            bpy.ops.node.view_all()
        yield 0.65
        area.tag_redraw()
        yield 0.22
        assert editor.node_tree.name == name
        capture(name.replace(" ", "-"))
    area.type = "VIEW_3D"


def validate_host():
    assert bpy.data.node_groups["AG Click"].use_wait_for_click
    assert (
        not bpy.context.preferences.filepaths.use_scripts_auto_execute and not bpy.app.online_access
    )


def actions():
    if "01   Reference repair" in bpy.data.scenes:
        bpy.context.window.scene = bpy.data.scenes["01   Reference repair"]
    yield 1.0
    validate_host()
    initial = inspect()
    expect(initial, 0, 0, 0)
    capture("open")
    print("Open", bpy.data.filepath, bpy.app.version_string, json.dumps(initial), flush=True)
    assert (yield from click(0, "")) == initial
    if FILM:
        yield from filming.focus(context)
    capture("close")
    preview = yield from click(6, "tube-preview", show_search=True)
    expect(preview, 0, 3, 1)
    applied = yield from click(7, "tube-applied")
    apply_check(preview, applied)
    # Exercise Blender's actual undo stack before saving the re-applied mesh.
    key("Z", oskey=True)
    yield 0.7
    if inspect() == applied:
        key("Z", ctrl=True)
        yield 0.75
    assert inspect() == preview, inspect()
    assert preview["fixtures"] == applied["fixtures"] == initial["fixtures"]
    capture("tube-undo")
    print("UNDO PASS", flush=True)
    assert (yield from click(7, "tube-reapplied")) == applied
    if FILM:
        yield from filming.restore(context)
    assert not SAVE.exists() and SAVE.resolve() != Path(bpy.data.filepath).resolve()
    bpy.ops.wm.save_as_mainfile(filepath=str(SAVE), compress=True)
    (REPORT / "gui.json").write_text(json.dumps(EVENTS, indent=2) + "\n")
    yield from graphs()
    print("GUI PASS", flush=True)


def launch(callback):
    steps = callback()

    def tick():
        try:
            return next(steps)
        except StopIteration:
            pass
        except Exception:
            traceback.print_exc()
        bpy.ops.wm.quit_blender()

    bpy.app.timers.register(tick, first_interval=1.5)


if __name__ == "__main__":
    launch(actions)
