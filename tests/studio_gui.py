"""Exercise a stock Blender window. Inputs use native key events, evaluation stays in nodes."""

from hashlib import sha256
import json
from pathlib import Path
import sys
import traceback

import bpy
from mathutils import Euler

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "tests"))
import filming

ARGS = sys.argv[sys.argv.index("--") + 1 :]
WORK = Path(ARGS[0])
FILM = "--video" in ARGS
FOLDER = ROOT / "reports/studio-gui"
FOLDER.mkdir(exist_ok=True, parents=True)
REPORT = ROOT / "reports/studio-gui.json"
SAVE = WORK / "applied.blend"
TARGET = "Agent Studio"
TRAY = "Fit a tray around these objects"
TRIALS = [
    ("shelf", "Build a shelf under the selection", 2),
    ("channel", "Make a channel", 5),
    ("cleanup", "Clean up these meshes", 4),
    ("refuse", "Delete everything", 0),
    ("restored", TRAY, 3),
]
EXPECTED = {
    0: (1, 0, [0, 0, 0, 0, 0]),
    2: (8, 6, [1, 7, 5, 0, 0]),
    3: (40, 30, [1, 7, 8, 9, 5]),
    4: (16, 12, [1, 10, 4, 5, 0]),
    5: (24, 18, [1, 7, 8, 5, 0]),
}


def context():
    area = max(
        (a for a in bpy.context.screen.areas if a.type == "VIEW_3D"),
        key=lambda a: a.width * a.height,
    )
    return area, region(area), area.spaces.active


def region(area):
    return next(r for r in area.regions if r.type == "WINDOW")


def properties():
    return next(a for a in bpy.context.screen.areas if a.type == "PROPERTIES")


def host():
    return bpy.data.objects[TARGET]


def modifier():
    return host().modifiers["Request • preview"]


def socket(name):
    return modifier().node_group.interface.items_tree[name].identifier


def read(key):
    return modifier()[socket(key)]


def view(n):
    # The harness switches outputs for measurement without changing the request.
    if n != read("View"):
        modifier()[socket("View")] = n
        host().update_tag()
    return host().evaluated_get(bpy.context.evaluated_depsgraph_get()).data


def shape(mesh):
    xyz = [tuple(v.co) for v in mesh.vertices]
    edges = [tuple(e.vertices) for e in mesh.edges]
    faces = [tuple(p.vertices) for p in mesh.polygons]
    extent = tuple(max(c) - min(c) for c in zip(*xyz))
    return dict(
        vertices=len(xyz),
        faces=len(faces),
        width=extent[0],
        extent=extent,
        sha256=sha256(json.dumps([xyz, edges, faces]).encode()).hexdigest(),
    )


def sources():
    return {name: shape(bpy.data.objects[name].data)["sha256"] for name in ("Object A", "Object B")}


def capture(name):
    dst = FOLDER / (name + ".png")
    assert "FINISHED" in bpy.ops.screen.screenshot(filepath=str(dst))
    print("Capture", name, flush=True)


def settle(name):
    for a in bpy.context.screen.areas:
        a.tag_redraw()
    yield 0.32
    # Trigger a presentation before recording, including when a text field has focus.
    bpy.ops.screen.screenshot(filepath=str(WORK / "redraw.png"))
    yield 0.18
    capture(name)


def prepare_panel():
    p = properties()
    p.spaces.active.context = "MODIFIER"
    yield 0.4
    scale = bpy.context.preferences.system.ui_scale
    # Make the complete request legible in the modifier tab.
    delta = min(int(p.width - 504 * scale), 0)
    if delta and context()[0].width + delta > 740 * scale:
        with bpy.context.temp_override(area=p):
            bpy.ops.screen.area_move(x=p.x - 3, y=p.y + 100, delta=delta)
    yield 0.4


def type_request(command, show):
    """Click the first modifier string input, select text, type, and commit."""
    p = properties()
    r = region(p)
    scale = bpy.context.preferences.system.ui_scale
    cursor = dict(x=r.x + round(0.58 * r.width), y=r.y + r.height - round(142 * scale))
    evt = bpy.context.window.event_simulate
    evt(type="MOUSEMOVE", value="NOTHING", **cursor)
    yield 0.15

    def key(k, c="", **opts):
        evt(type=k, value="PRESS", **({"unicode": c} if c else {}), **cursor, **opts)
        evt(type=k, value="RELEASE", **cursor, **opts)

    key("LEFTMOUSE")
    yield 0.16
    key("A", ctrl=True)
    yield 0.14
    chunks = ["Build ", "a shelf ", "under ", "the selection"] if show else [command]
    assert "".join(chunks) == command
    for i, chunk in enumerate(chunks):
        for ch in chunk:
            key("SPACE" if ch == " " else ch.upper(), ch)
        yield 0.15
        if show:
            # A focused text field can lag screenshots by a swap on macOS.
            p.tag_redraw()
            bpy.ops.wm.redraw_timer(type="DRAW_WIN_SWAP", iterations=3)
            yield from settle(f"typing-{i}")
    key("RET")
    yield 0.56
    assert read("Request") == command, (
        "Expected modifier Request field in stock layout",
        cursor,
        command,
        read("Request"),
    )
    return cursor


def attr(mesh, name):
    a = mesh.attributes[name]
    assert a.domain == "POINT" and a.data_type == "INT"
    return [i.value for i in a.data]


def validate(name, intent):
    nv, nf, calls = EXPECTED[intent]
    monitor = view(0)
    assert len(monitor.vertices) > 1000
    expected = dict(ag_intent=intent, ag_status=1 if intent else 2, ag_reason=0 if intent else 3)
    expected.update({f"ag_call{i}": v for i, v in enumerate(calls, 1)})
    for key, value in expected.items():
        assert set(attr(monitor, key)) == {value}, (key, value)
    steps = attr(monitor, "ag_steps")[0]
    assert steps == 48 * sum(bool(v) for v in calls), steps
    metrics = {}
    for k, v in zip(attr(monitor, "bc_metric"), attr(monitor, "bc_readout")):
        if k:
            assert metrics.setdefault(k, v) == v
    assert all(k in metrics for k in range(1, 13))
    assert [metrics[k] for k in range(1, 9)] == [intent, expected["ag_status"], steps, *calls]
    if intent:
        assert metrics[10] == nv
    log = view(2)
    if intent:
        assert attr(log, "action") == calls
        results = attr(log, "result")
    else:
        assert not steps
        results = []
    original = shape(view(3))
    if intent:
        assert original["vertices"] == metrics[9] == (23 if intent == 4 else 20)
        assert original["faces"] == 12
    candidate = shape(view(1))
    assert (candidate["vertices"], candidate["faces"]) == (nv, nf), candidate
    if intent in (2, 3, 5):
        assert abs(candidate["width"] - original["width"] - 2 * (0.1 + read("Clearance"))) < 0.0001
    view(0)
    row = dict(
        shot=name,
        request=read("Request"),
        intent=intent,
        steps=steps,
        calls=calls,
        results=results,
        metrics=metrics,
        source=original,
        raw=candidate,
        object_b_x=read("Object B").location.x,
    )
    print("Checked", name, candidate["vertices"], "vertices", steps, "steps", calls, flush=True)
    return row


def raw_view():
    # Hide only the monitor and staging in the temporary copy.
    for o in bpy.context.scene.objects:
        if o != host() and not o.hide_get():
            o.hide_set(True)
    a, _, space = context()
    rv = space.region_3d
    rv.view_perspective = "ORTHO"
    rv.view_rotation = Euler((0.95, 0, 0.46)).to_quaternion()
    rv.view_location = (0.35, 0, 0.1)
    rv.view_distance = 4.5
    space.shading.type = "SOLID"
    space.shading.light = "STUDIO"
    space.shading.color_type = "SINGLE"
    space.shading.single_color = (0.32, 0.81, 0.65)
    space.shading.show_cavity = True
    space.overlay.show_overlays = True
    space.overlay.show_floor = False
    space.overlay.show_cursor = False
    space.overlay.show_axis_x = False
    space.overlay.show_axis_y = False
    space.overlay.show_stats = True
    space.overlay.show_text = True
    a.tag_redraw()


def exercise():
    obj = host()
    assert read("Request") == TRAY and read("View") == 0 and abs(read("Clearance") - 0.12) < 1e-5
    assert read("Object A").name == "Object A" and read("Object B").name == "Object B"
    before = sources()
    rows = [validate("tray", 3)]
    yield from prepare_panel()
    yield from settle("open")
    if FILM:
        yield from filming.focus(context)
    yield from settle("tray")
    b = read("Object B")
    x = b.location.x
    for i in range(1, 13 if FILM else 2):
        # Scripted transform of the input only. No changes to generated geometry.
        b.location.x = x + 0.8 * (i / 12 if FILM else 1)
        if FILM:
            context()[0].tag_redraw()
            yield 0.22
            bpy.ops.screen.screenshot(filepath=str(WORK / f"move-{i:02}.png"))
    rows.append(validate("moved", 3))
    assert abs(rows[1]["raw"]["width"] - rows[0]["raw"]["width"] - 0.8) < 0.0001
    yield from settle("moved")
    for name, command, intent in TRIALS:
        if FILM:
            yield from filming.restore(context)
        cursor = yield from type_request(command, name == "shelf")
        row = validate(name, intent)
        row["keyboard_entry"] = cursor
        rows.append(row)
        if name == "shelf":
            yield from settle("shelf-entry")
        if FILM:
            yield from filming.focus(context)
        yield from settle(name)
    assert rows[-1]["raw"] == rows[1]["raw"]
    if FILM:
        yield from filming.pullback(context, capture, WORK)
    raw = shape(view(1))
    assert raw == rows[-1]["raw"]
    raw_view()
    yield from settle("raw")
    assert bpy.context.active_object == obj and read("View") == 1
    assert "FINISHED" in bpy.ops.object.modifier_apply(modifier=modifier().name)
    assert not obj.modifiers and shape(obj.data) == raw
    assert sources() == before
    yield from settle("applied")
    assert not SAVE.exists() and Path(bpy.data.filepath).resolve() != SAVE
    bpy.ops.wm.save_as_mainfile(filepath=str(SAVE), compress=True)
    REPORT.write_text(json.dumps(dict(inputs=before, events=rows), indent=2) + "\n")
    print("STUDIO GUI PASS", flush=True)


def reopen():
    report = json.loads(REPORT.read_text())
    assert not host().modifiers
    assert sources() == report["inputs"]
    assert shape(host().data)["sha256"] == report["events"][-1]["raw"]["sha256"]
    assert abs(bpy.data.objects["Object B"].location.x - report["events"][-1]["object_b_x"]) < 1e-5
    area, r, _ = context()
    with bpy.context.temp_override(area=area, region=r):
        assert "FINISHED" in bpy.ops.object.mode_set(mode="EDIT")
        bpy.ops.mesh.select_all(action="SELECT")
    assert host().mode == "EDIT"
    yield from settle("editable")
    print("STUDIO REOPEN PASS", flush=True)


def actions():
    yield 1.0
    assert bpy.context.scene.name == "02   Studio" and bpy.context.active_object == host()
    assert (
        not bpy.app.online_access and not bpy.context.preferences.filepaths.use_scripts_auto_execute
    )
    print(bpy.app.version_string, bpy.data.filepath, flush=True)
    yield from (reopen() if "--reopen" in ARGS else exercise())


def launch():
    steps = actions()

    def tick():
        try:
            return next(steps)
        except StopIteration:
            pass
        except Exception:
            traceback.print_exc()
        bpy.ops.wm.quit_blender()

    bpy.app.timers.register(tick, first_interval=1.5)


launch()
