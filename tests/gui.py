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
    area, region, space = context()
    p = location_3d_to_region_2d(region, space.region_3d, Vector((x, y, 0)))
    assert p is not None and 0 <= p.x < region.width and 0 <= p.y < region.height, (x, y, p)
    cursor = dict(x=int(region.x + p.x), y=int(region.y + p.y))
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


# Verification oracle only. Runtime tools have no knowledge of these programs.
EXPECTED = [(5, 6, 8, 9), (6, 5, 9, 8), (5, 5, 9, 9), (6, 6, 8, 8)]


def expected_bytes(prompt):
    a, b, left, right = EXPECTED[prompt]
    return [1, 2, 3, a, 2, 4, b, 7, 3, left, 7, 4, right, 10]


def geometry(mesh, owners, owner):
    """Hash exact positions and connectivity independently of Blender vertex order."""
    import hashlib

    vertices = {v.index: tuple(v.co) for v in mesh.vertices if owners[v.index] == owner}
    assert vertices

    def cells(seq):
        result = []
        for cell in seq:
            indices = tuple(cell.vertices)
            if indices[0] in vertices:
                # Include every edge or polygon and its actual spatial vertices.
                result.append(sorted(vertices[i] for i in indices))
        return sorted(result)

    edges, faces = cells(mesh.edges), cells(mesh.polygons)
    points = sorted(vertices.values())
    spans = [max(axis) - min(axis) for axis in zip(*points)]
    digest = hashlib.sha256(json.dumps([points, edges, faces]).encode()).hexdigest()
    return dict(verts=len(points), edges=len(edges), faces=len(faces), spans=spans, sha256=digest)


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
    owners = [v.value for v in attributes["b2_object"].data]
    assert set(owners) == {0, 3, 4} and owners.count(0) == 1
    assert all(
        kind.value == int(not owner) for kind, owner in zip(attributes["b2_kind"].data, owners)
    )
    models = [geometry(mesh, owners, owner) for owner in (3, 4)]
    assert sum(o["faces"] for o in models) == len(mesh.polygons)
    assert sum(o["edges"] for o in models) == len(mesh.edges)
    ev = obj.evaluated_get(bpy.context.evaluated_depsgraph_get()).data
    assert len(ev.vertices) > len(mesh.vertices)
    # Verify the text geometry after each click, independently of the carrier.
    readout = {
        (i.value, v.value)
        for i, v in zip(ev.attributes["bc_metric"].data, ev.attributes["bc_readout"].data)
        if i.value
    }
    for slot, model in enumerate(models):
        base = 1 + 6 * slot
        expected = [
            values[f"bc_shape{slot}"],
            values[f"bc_action{slot}"],
            model["verts"],
            model["faces"],
            round(1000 * model["spans"][0]),
        ]
        assert all((base + i, v) in readout for i, v in enumerate(expected)), (model, readout)
    assert all((20 + i, values[f"bc_t{i}"]) in readout for i in range(14))
    assert (15, values["bc_steps"]) in readout and (17, values["bc_count"]) in readout
    return dict(meta=values, models=models, display_verts=len(ev.vertices))


def installed(result, prompt):
    m = result["meta"]
    assert m["bc_prompt"] == prompt and m["bc_error"] == 0
    assert m["bc_count"] == 14 and m["bc_steps"] == 227 and m["bc_status"] == 1
    assert [m[f"bc_t{i}"] for i in range(14)] == expected_bytes(prompt)
    assert tuple(m[f"bc_{k}{i}"] for k in ("shape", "action") for i in range(2)) == EXPECTED[prompt]


def booted(result, prompt):
    installed(result, prompt)
    for obj, shape in zip(result["models"], EXPECTED[prompt][:2]):
        assert (obj["verts"], obj["edges"], obj["faces"]) == (
            (8, 12, 6) if shape == 5 else (42, 120, 80)
        ), obj


def edited(before, after, slot):
    assert before["meta"] == after["meta"]
    assert before["models"][1 - slot] == after["models"][1 - slot], "Other object changed"
    prior = before["models"][slot]
    current = after["models"][slot]
    assert prior["sha256"] != current["sha256"]
    if before["meta"][f"bc_action{slot}"] == 8:
        for key in ("verts", "edges", "faces"):
            assert prior[key] == current[key]
        for x, y in zip(prior["spans"], current["spans"]):
            assert math.isclose(y, x * 1.2, rel_tol=2e-5), (x, y)
    else:
        # Both primitives are closed. Each face corner produces a quad.
        assert current["verts"] == prior["verts"] + prior["edges"] + prior["faces"]
        assert current["faces"] == 2 * prior["edges"]
        for x, y in zip(prior["spans"], current["spans"]):
            assert math.isclose(y, x, rel_tol=2e-5), (x, y)


def click(cmd, show_search=False):
    target = next((b for b in BUTTONS if b["cmd"] == cmd), dict(x=0, y=-4.68))
    move(-1, 0)
    yield 0.09
    key("F3")
    yield 0.23
    for char in "bc click":
        key("SPACE" if char == " " else char.upper(), char)
    yield 0.32
    if show_search:
        context()[0].tag_redraw()
        yield 0.33
        capture("search")
    key("RET")
    yield 0.26
    # Keep the actual pointer clear of the button lettering.
    x = target["x"] - ((0.36 if cmd < 5 else 0.32) * target["w"] if cmd else 0)
    move(x, target["y"])
    yield 0.13
    start = time.perf_counter()
    key("LEFTMOUSE")
    yield 0.32
    context()[0].tag_redraw()
    yield 0.18
    state = inspect()
    record = dict(command=cmd, x=x, y=target["y"], pixel=cursor.copy(), **state)
    EVENTS.append(record)
    print(
        "Click",
        cmd,
        "observed after",
        round(time.perf_counter() - start, 3),
        "s",
        json.dumps(state),
        flush=True,
    )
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
    for name in ("BC Tensor CPU", "BC Attention", "BC Command"):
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


def actions():
    yield 1.0
    assert bpy.data.node_groups["BC Click"].use_wait_for_click
    assert (
        not bpy.context.preferences.filepaths.use_scripts_auto_execute and not bpy.app.online_access
    )
    state = inspect()
    booted(state, 0)
    capture("open")
    print("Open", bpy.data.filepath, bpy.app.version_string, json.dumps(state), flush=True)
    assert (yield from click(0)) == state
    if FILM:
        yield from filming.focus(context)
        capture("close")
    # The recording features both held-out programs. The full suite exercises all four.
    for prompt in ((0, 1) if FILM else (2, 3, 0, 1)):
        stem = f"program-{prompt+1}"
        selected = yield from click(prompt + 1, show_search=(prompt == 0))
        assert selected["meta"]["bc_prompt"] == prompt
        assert selected["models"] == state["models"]
        for key, val in state["meta"].items():
            if key != "bc_prompt":
                assert selected["meta"][key] == val, key
        capture(stem + "-prompt")
        if prompt == 1 and FILM:
            yield from filming.step_cpu(context, capture, prompt, expected_bytes(prompt))
            assert inspect() == selected
        state = yield from click(5)
        booted(state, prompt)
        capture(stem + "-boot")
        for slot, name in enumerate(("A", "B")):
            before = state
            state = yield from click(6 + slot)
            edited(before, state, slot)
            capture(stem + "-edit-" + name)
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
