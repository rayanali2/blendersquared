"""Build the self-contained extension asset, including the original BC CPU."""

from pathlib import Path
import sys, bpy

ROOT = Path(__file__).resolve().parent
sys.path.insert(0, str(ROOT))
import cpu, eyes, tensor, machine, operations, jobs, studio_screen as display
from sensor import GEO, summary, objinfo
from cpu import G
from extension.contract import BRIDGE, MAX_PROGRAM

# P = opcode, A = last allocated handle. Patch LI operands from the current ROM row.
FIRMWARE = """
LI 0 0
LI 1 0
GT 2 0 15
JNZ 2 fault
GT 2 1 15
JNZ 2 fault
EMIT 14
EMIT 0
EMIT 1
HALT
fault:
LI 3 0
EMIT 3
HALT
"""


def decode():
    code = machine.assemble(FIRMWARE)
    cpu.rom("B2 • Dispatch firmware", code)
    g = G(
        "B2 • Fetch and bind",
        dict(Program=GEO, PC="INT", Count="INT"),
        dict.fromkeys(["Opcode", "Target", "Other", "Steps", "Status"], "INT")
        | dict(Vector="VECTOR", Value="FLOAT"),
    )
    program, pc, count = g.i[:3]
    read = lambda k: g.read(program, k, pc)
    rom = g.call("B2 • Dispatch firmware").outputs[0]
    for i, name in enumerate(["target", "other"]):
        rom = g.store(rom, "x", read(name), selection=g.eq(g.index, i))
    state = g.call(
        "BC CPU", dict(ROM=rom, Gas=len(code), Debug=False, P=read("opcode"), A=count)
    ).outputs
    out = {
        k: g.read(state["Output"], "token", i) for i, k in enumerate(("Opcode", "Target", "Other"))
    }
    return g.finish(
        dict(
            **out,
            Steps=state["Steps"],
            Status=state["Status"],
            Vector=g.sample(program, g.attr("vector", "FLOAT_VECTOR"), pc, "FLOAT_VECTOR"),
            Value=g.sample(program, g.attr("value", "FLOAT"), pc, "FLOAT"),
        )
    )


def select(g, world, handle):
    return g.node(
        "GeometryNodeSeparateGeometry",
        {0: world, "Selection": g.eq(g.attr("ag_asset"), handle)},
        domain="POINT",
    ).outputs


def execute():
    g = G(
        "B2 • Parametric tools",
        dict(
            World=GEO,
            Opcode="INT",
            Target="INT",
            Other="INT",
            Count="INT",
            Vector="VECTOR",
            Value="FLOAT",
        ),
        dict(World=GEO, Count="INT", Result="INT", Before="INT", After="INT", Output="INT"),
    )
    world, op, t, b, n, v, x = g.i[:7]
    isop = lambda *names: g.any(*(g.eq(op, BRIDGE[k]) for k in names))
    a, rest = select(g, world, t)[:2]
    ref = select(g, world, b)[0]
    copies = isop("duplicate", "box", "join")
    target = g.sel(copies, g.add(n, 1), t)
    old = summary(g, a)
    center = g.vec("SCALE", g.vec("ADD", old["Min"], old["Max"]), 0.5)
    pos = g.vec("ADD", g.vec("SCALE", g.vec("SUBTRACT", g.pos, center), x), center)
    repair = g.call("AG Tools", dict(Geometry=a, Target=ref, Handle=1, Opcode=op)).outputs
    tools = {
        "split": repair[0],
        "snap": repair[0],
        "move": g.node("GeometryNodeSetPosition", dict(Geometry=a, Offset=v)).outputs[0],
        "scale": g.node("GeometryNodeSetPosition", dict(Geometry=a, Position=pos)).outputs[0],
        "prune": jobs.faces_only(g, a),
        "weld": g.node("GeometryNodeMergeByDistance", dict(Geometry=a, Distance=x)).outputs[0],
        "duplicate": a,
        "join": g.join(a, ref),
        "box": g.node("GeometryNodeMeshCube", dict(Size=v)).outputs["Mesh"],
    }
    edited = tensor.choose(
        g,
        GEO,
        op,
        [
            next((tools[k] for k in tools if BRIDGE[k] == i), a)
            for i in range(max(BRIDGE.values()) + 1)
        ],
        "Select a geometry instruction",
    )
    after = eyes.size(g, edited)["Point Count"]
    edit = isop(*tools)
    checked = g.call("AG Verify", {0: a, 1: ref}).outputs[0]
    ok = g.both(
        isop(*BRIDGE),
        g.any(g.bool("NOT", isop("split", "snap")), repair["Valid"]),
        g.any(
            g.bool("NOT", edit),
            g.both(g.cmp("GREATER_THAN", after, 0), g.cmp("LESS_EQUAL", after, 4096)),
        ),
        g.any(g.bool("NOT", copies), g.cmp("LESS_THAN", n, 16)),
    )
    stuck = g.both(isop("prune", "weld", "split"), g.eq(old["V"], after))
    result = g.sel(
        ok, g.sel(stuck, 2, g.sel(g.both(isop("verify"), g.bool("NOT", checked)), 3, 1)), 0
    )
    commit = g.both(edit, g.eq(result, 1))
    asset = g.store(edited, "ag_asset", target)
    asset = g.store(asset, "ag_part", 1)
    update = g.join(g.switch(GEO, copies, rest, world), asset)
    g.finish(
        dict(
            World=g.switch(GEO, commit, world, update),
            Count=g.sel(g.both(commit, copies), target, n),
            Result=result,
            Before=old["V"],
            After=after,
            Output=target,
        )
    )


def run():
    g = G(
        "B2 • Scene computer",
        dict(Program=GEO, Scope=GEO, Objects="INT"),
        dict(World=GEO, Trace=GEO, Steps="INT", Count="INT", Result="INT"),
    )
    rom, src, count = g.i[:3]
    length = g.int("MINIMUM", MAX_PROGRAM, eyes.size(g, rom)["Point Count"])
    s, end = g.loop(length, dict(World=src, Trace=rom, Steps=0, Count=count, Result=1))
    pc = s["Iteration"]
    dec = g.call("B2 • Fetch and bind", dict(Program=rom, PC=pc, Count=s["Count"])).outputs
    tool = g.call(
        "B2 • Parametric tools",
        dict(
            World=s["World"],
            Count=s["Count"],
            **{k: dec[k] for k in ("Opcode", "Target", "Other", "Vector", "Value")},
        ),
    ).outputs
    active = g.eq(s["Result"], 1)
    status = g.sel(g.both(active, g.eq(dec["Status"], 1)), tool["Result"])
    commit = g.eq(status, 1)
    tape = s["Trace"]
    for k, v in dict(
        pc=pc,
        executed=dec["Opcode"],
        bound=dec["Target"],
        reference=dec["Other"],
        cycles=dec["Steps"],
        cpu=dec["Status"],
        result=status,
        before=tool["Before"],
        after=tool["After"],
        output=tool["Output"],
    ).items():
        tape = g.store(tape, k, v, selection=g.eq(g.index, pc))
    g.set(
        end,
        dict(
            World=g.switch(GEO, commit, s["World"], tool["World"]),
            Trace=tape,
            Count=g.sel(commit, tool["Count"], s["Count"]),
            Steps=g.add(s["Steps"], dec["Steps"]),
            Result=status,
        ),
    )
    g.finish({k: end.outputs[k] for k in ("World", "Trace", "Steps", "Count", "Result")})


def observe():
    g = G("B2 • Measured mesh", dict(Object=GEO), dict(Geometry=GEO))
    a = g.i[0]
    obs = summary(g, a)
    geo = a
    for k in ("V", "E", "F", "Islands", "Boundary", "Branch", "Min", "Max"):
        geo = g.store(geo, "b2_" + k, obs[k], "FLOAT_VECTOR" if k in ("Min", "Max") else "INT")
    merged = g.node("GeometryNodeMergeByDistance", dict(Geometry=a, Distance=1e-7)).outputs[0]
    for k, obj in (("loose", jobs.faces_only(g, a)), ("coincident", merged)):
        geo = g.store(geo, "b2_" + k, g.int("SUBTRACT", obs["V"], eyes.size(g, obj)["Point Count"]))
    g.finish(dict(Geometry=geo))


def build():
    assert bpy.app.version == (4, 5, 17)
    bpy.ops.wm.read_factory_settings(use_empty=True)
    bpy.context.preferences.filepaths.save_version = 0
    display.stage(bridge=True, native=True)
    display.ACTIONS = {0: "-", **{v: k.title() for k, v in BRIDGE.items()}}
    display.TASK[4] = "Preview"
    display.build()
    eyes.build()
    operations.dispatch()
    operations.verify()
    cpu.gates()
    cpu.machine()
    decode()
    execute()
    run()
    observe()
    g = G(
        "B2 • Bridge 1",
        dict(
            Geometry=GEO,
            Request="STRING",
            View="INT",
            Handle="INT",
            Units="FLOAT",
            Count="INT",
            **{f"Input {i}": "OBJECT" for i in range(1, 5)},
        ),
        dict(Geometry=GEO),
    )
    src = []
    for i in range(1, 5):
        data = objinfo(g, g.i[f"Input {i}"])["Geometry"]
        data = g.node(
            "GeometryNodeTransform", {0: data, "Scale": g.xyz(*[g.i["Units"]] * 3)}
        ).outputs[0]
        src.append(g.store(g.store(data, "ag_asset", i), "ag_part", 0))
    scope = g.join(*src)
    out = g.call(
        "B2 • Scene computer", dict(Program=g.i[0], Scope=scope, Objects=g.i["Count"])
    ).outputs
    mesh = select(g, out["World"], g.i["Handle"])[0]
    result = g.call("B2 • Measured mesh", {0: mesh}).outputs[0]
    log = out["Trace"]
    length = eyes.size(g, log)["Point Count"]
    start = g.int("MAXIMUM", 0, g.int("SUBTRACT", length, 5))
    calls = {f"Call{i+1}": g.read(log, "executed", g.add(start, i)) for i in range(5)}
    panel = g.call(
        "AG Studio Display",
        dict(
            Scope=scope,
            Preview=out["World"],
            Request=g.i["Request"],
            Intent=4,
            Steps=out["Steps"],
            Status=g.sel(g.eq(out["Result"], 1), 1, 3),
            **calls,
        ),
    ).outputs[0]
    static = [
        objinfo(g, o)["Geometry"]
        for o in bpy.data.collections["Studio • comparison panels"].objects
    ]
    panel = g.join(panel, *static)
    geo = tensor.choose(
        g, GEO, g.i["View"], [result, log, panel], "0 measured output • 1 execution log • 2 monitor"
    )
    for k in ("Count", "Steps", "Result"):
        geo = g.store(geo, "b2_" + k, out[k])
    tree = g.finish(dict(Geometry=geo))
    tree.is_modifier = True
    for key in ("View", "Handle", "Units", "Count"):
        tree.interface.items_tree[key].force_non_field = True
    assert all(l.is_valid for t in bpy.data.node_groups for l in t.links)
    path = ROOT / "extension" / "bridge.blend"
    bpy.data.libraries.write(str(path), {tree}, fake_user=True, compress=True)
    print("Bundle", path.name, path.stat().st_size, "bytes")


if __name__ == "__main__":
    build()
