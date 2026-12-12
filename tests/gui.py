"""Blender GUI acceptance through F3, keyboard and mouse events. No Python mesh edits."""
from pathlib import Path
import json
import math
import sys
import time
import traceback

import bpy
from bpy_extras.view3d_utils import location_3d_to_region_2d
from mathutils import Vector

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))
from screen import BUTTONS

REPORT = ROOT / "reports"
SHOTS = REPORT / "gui"
SHOTS.mkdir(exist_ok=True, parents=True)
SAVE = Path(sys.argv[sys.argv.index("--")+1]) if "--" in sys.argv else REPORT / "session.blend"
EVENTS = []
FILM = "--video" in sys.argv
if FILM:
    sys.path.insert(0, str(Path(__file__).resolve().parent))
    import filming


def context():
    area = max((a for a in bpy.context.window.screen.areas if a.type == "VIEW_3D"),
               key=lambda a: a.width*a.height)
    region = next(r for r in area.regions if r.type == "WINDOW")
    return area, region, area.spaces.active


def move(x, y):
    global cursor
    area, region, space = context()
    p = location_3d_to_region_2d(region, space.region_3d, Vector((x, y, 0)))
    assert p is not None and 0 <= p.x < region.width and 0 <= p.y < region.height, (x, y, p)
    cursor = dict(x=int(region.x+p.x), y=int(region.y+p.y))
    bpy.context.window.event_simulate(type="MOUSEMOVE", value="NOTHING", **cursor)


def key(name, char=""):
    event = bpy.context.window.event_simulate
    event(type=name, value="PRESS", **({"unicode": char} if char else {}), **cursor)
    event(type=name, value="RELEASE", **cursor)


def capture(name):
    path = SHOTS / (name + ".png")
    result = bpy.ops.screen.screenshot(filepath=str(path))
    assert "FINISHED" in result and path.is_file(), path
    print("Screen", name, flush=True)


def inspect():
    obj = bpy.data.objects["B2_State"]
    assert bpy.context.view_layer.objects.active == obj
    mesh = obj.data
    attributes = mesh.attributes
    values = {}
    for attr in attributes:
        if attr.name.startswith("bc_") and attr.domain == "POINT" and attr.data_type == "INT":
            fields = {v.value for v in attr.data}
            assert len(fields) == 1, (attr.name, fields)
            values[attr.name] = fields.pop()
    model = [v.co.copy() for v in mesh.vertices if not attributes["b2_kind"].data[v.index].value]
    assert len(model) == len(mesh.vertices)-1
    spans = [max(v[i] for v in model) - min(v[i] for v in model) for i in range(3)]
    ev = obj.evaluated_get(bpy.context.evaluated_depsgraph_get()).data
    return dict(meta=values, spans=spans, verts=len(model), edges=len(mesh.edges),
                faces=len(mesh.polygons), display_verts=len(ev.vertices))


def installed(result, preset):
    m = result["meta"]
    primitive, behavior = divmod(preset-1, 2)
    assert (m["bc_shape"], m["bc_action"]) == (primitive+2, behavior+4), m
    assert m["bc_error"] == 0 and m["bc_steps"] > 0, m
    assert [m[f"bc_t{i}"] for i in range(4)] == [1, primitive+2, behavior+4, 6], m
    assert all(m[f"bc_pc{i}"] >= 0 and f"bc_r{i}" in m for i in range(4)), m
    assert result["display_verts"] > result["verts"]


def edited(before, after):
    assert before["meta"] == after["meta"]
    if before["meta"]["bc_action"] == 4:
        for key in ("verts", "edges", "faces"):
            assert before[key] == after[key]
        for x, y in zip(before["spans"], after["spans"]):
            assert math.isclose(y, x*1.2, rel_tol=2e-5), (x, y)
    else:
        # Blender's Subdivide Mesh produces one quad per original face corner.
        assert after["verts"] == before["verts"] + before["edges"] + before["faces"]
        assert after["faces"] == 2*before["edges"]


def click(cmd, show_search=False):
    target = next((b for b in BUTTONS if b["cmd"] == cmd), dict(x=0, y=-4.68))
    move(-1, 0)
    yield .09
    key("F3")
    yield .23
    for char in "bc click":
        key("SPACE" if char == " " else char.upper(), char)
    yield .32
    if show_search:
        context()[0].tag_redraw()
        yield .33
        capture("search")
    key("RET")
    yield .26
    # Keep the actual pointer clear of the button lettering.
    x = target["x"] - (.4 * target["w"] if cmd else 0)
    move(x, target["y"])
    yield .13
    start = time.perf_counter()
    key("LEFTMOUSE")
    yield .32
    state = inspect()
    record = dict(command=cmd, x=x, y=target["y"], pixel=cursor.copy(), **state)
    EVENTS.append(record)
    print("Click", cmd, "observed after", round(time.perf_counter()-start, 3),
          "s", json.dumps(state), flush=True)
    return state


def graphs():
    area, _, _ = context()
    area.type = "NODE_EDITOR"
    area.ui_type = "GeometryNodeTree"
    yield .5
    editor = area.spaces.active
    editor.pin = True
    editor.show_region_ui = False
    editor.show_region_toolbar = False
    for name in ("BC CPU", "BC Firmware", "BC Command"):
        editor.node_tree = bpy.data.node_groups[name]
        area.tag_redraw()
        yield .46
        window = next(r for r in area.regions if r.type == "WINDOW")
        with bpy.context.temp_override(area=area, region=window):
            bpy.ops.node.view_all()
        yield .65
        area.tag_redraw()
        yield .22
        assert editor.node_tree.name == name
        capture(name.replace(" ", "-"))
        if name in ("BC CPU", "BC Firmware"):
            nodes = editor.node_tree.nodes
            choice = next(n for n in nodes if n.label.startswith("ALU")
                          or getattr(getattr(n, "node_tree", None), "name", "") == "BC CPU")
            nearby = min((n for n in nodes if n != choice),
                         key=lambda n: (n.location-choice.location).length)
            for n in nodes:
                n.select = n in (choice, nearby)
            nodes.active = choice
            with bpy.context.temp_override(area=area, region=window):
                bpy.ops.node.view_selected()
            yield .75
            area.tag_redraw()
            yield .33
            capture(name.replace(" ", "-") + "-detail")
    area.type = "VIEW_3D"


def actions():
    yield 1.
    assert bpy.data.node_groups["BC Click"].use_wait_for_click
    assert not bpy.context.preferences.filepaths.use_scripts_auto_execute
    state = inspect()
    installed(state, 1)
    capture("open")
    print("Open", bpy.data.filepath, bpy.app.version_string, json.dumps(state), flush=True)
    assert (yield from click(0)) == state
    if FILM:
        yield from filming.focus(context)
        capture("close")
    for cmd, stem in ((1, "cube-grow"), (4, "sphere-subdivide"),
                      (2, "cube-subdivide"), (3, "sphere-grow")):
        selected = yield from click(cmd, show_search=(cmd == 1))
        assert (selected["meta"]["bc_p"], selected["meta"]["bc_a"]) == divmod(cmd-1, 2)
        for key in ("verts", "edges", "faces", "spans"):
            assert selected[key] == state[key]
        for key, val in state["meta"].items():
            if key not in ("bc_p", "bc_a"):
                assert selected["meta"][key] == val, key
        capture(stem+"-prompt")
        if cmd == 3 and FILM:
            yield from filming.step_cpu(context, capture)
            assert inspect() == selected
        boot = yield from click(5)
        installed(boot, cmd)
        if cmd <= 2:
            assert (boot["verts"], boot["faces"]) == (8, 6)
        else:
            assert boot["verts"] > 8 and boot["faces"] == 2*boot["verts"]-4
        capture(stem+"-boot")
        state = yield from click(6)
        edited(boot, state)
        capture(stem+"-edit")
        if cmd == 1:
            first = state
            state = yield from click(6)
            edited(first, state)
            capture(stem+"-again")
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
