"""Saved graph parity, observation interventions and trap checks."""

from pathlib import Path
import sys, math, json, bpy, time, itertools, statistics

root = Path(__file__).resolve().parent
sys.path.insert(0, str(root))
import abi, cpu, machine, sensor, reference
from cpu import G

assert not bpy.app.online_access and not bpy.context.preferences.filepaths.use_scripts_auto_execute
print("Blender", bpy.app.version_string, bpy.app.build_hash.decode())
errors = {}
totals = {}


def compare(key, a, b):
    assert len(a) == len(b)
    assert all(math.isfinite(v) for v in a)
    diff = max(abs(x - y) for x, y in zip(a, b))
    errors[key] = max(errors.get(key, 0.0), diff)
    totals[key] = totals.get(key, 0) + len(a)
    assert diff < 0.0001, (key, diff, a, b)


def checkstage(tape, ref, ctx):
    n = len(ctx)
    assert tape["id"][:n] == ctx
    for key, rows in ref.items():
        if key in ["score", "att"]:
            compare(key, tape[key][:n], rows)
            if key == "att":
                assert all(a == 0 for a in tape["att"][n:])
                assert abs(sum(tape["att"]) - 1) < 1e-5
        elif type(rows[0]) == list:
            for j, row in enumerate(rows):
                compare(key, [tape[key + str(k)][j] for k in range(len(row))], row)
        else:
            compare(key, [tape[key + str(k)][n - 1] for k in range(len(rows))], rows)


def evaluate(g, geo):
    mesh = cpu.evalmesh(g.finish(dict(Geometry=geo)))
    read = {
        a.name: [v.value for v in a.data]
        for a in mesh.attributes
        if a.data_type in ("INT", "FLOAT")
    }
    bpy.data.meshes.remove(mesh)
    bpy.data.node_groups.remove(g.tree)
    return read


def new():
    return G("Agent verification", {}, dict(Geometry="GEOMETRY"))


def scope(g, i):
    return g.call("AG Scope", dict(Case=i)).outputs


def log(i):
    g = new()
    s, t = scope(g, i)
    return evaluate(g, g.call("AG Agent", dict(Geometry=s, Target=t, Handle=1)).outputs["Log"])


traces = [log(i) for i in range(5)]
expected = [[1, 2, 3, 4, 5], [1, 3, 5], [1, 5], [1, 3, 4, 5], [1, 6]]
for i, tr in enumerate(traces):
    assert [x for x in tr["action"] if x] == expected[i]
    print("Trace", i, tr, flush=True)
    for j, action in enumerate(expected[i]):
        words = [tr[k][j] for k in abi.FIELDS]
        context = abi.encode(words)
        g = new()
        mem = g.store(g.line(16), "word", g.choose(g.index, words))
        node = g.call("AG Policy", dict(Memory=mem)).outputs
        tape = evaluate(g, g.store(node["Tape"], "prediction", node["Action"]))
        vals = reference.step(context)
        checkstage(tape, vals, context)
        assert action == vals["logit"].index(max(vals["logit"])) == tape["prediction"][0]
print("PASS", sum(totals.values()), "comparisons", errors, flush=True)


def intervention(i, j):
    g = new()
    a, b = scope(g, i)
    c, d = scope(g, j)

    def read(x, y):
        return g.call("AG Records", dict(Geometry=x, Target=y, Phase=1, Handle=1)).outputs["Memory"]

    def predict(mem):
        return g.call("AG Policy", dict(Memory=mem)).outputs["Action"]

    own = read(a, b)
    swapped = read(c, d)
    out = g.store(a, "original", predict(own))
    out = g.store(out, "intervention", predict(swapped))
    r = evaluate(g, out)
    assert r["original"][0] == expected[i][1] and r["intervention"][0] == expected[j][1]
    print(
        "PASS same source",
        i,
        "vertices",
        len(r["original"]),
        "read RAM from",
        j,
        "changed",
        r["original"][0],
        "to",
        r["intervention"][0],
    )


for i, j in [(0, 1), (1, 2), (2, 0), (0, 4)]:
    intervention(i, j)


def execute(code, gas=64):
    g = new()
    rom = cpu.rom("Disposable ROM", code)
    node = g.call(
        "BC Tensor CPU", dict(ROM=g.call(rom).outputs[0], Memory=g.line(16), Gas=gas, Debug=True)
    ).outputs
    r = evaluate(g, g.store(node["Trace"], "last", node["Status"]))
    bpy.data.node_groups.remove(rom)
    return r


for program in (machine.PRINT, machine.LOOP):
    r = execute(program)
    for col, items in zip(cpu.TRACE, zip(*machine.run(program)["trace"]), strict=True):
        assert r[col][: len(items)] == list(items), (col, items, r[col])
    print(
        "PASS scalar ROM entire trace",
        [v for v in r["emit"][: machine.run(program)["steps"]] if v >= 0],
    )
for text, err in [
    ("LI 0 20\nCTX 0 0", 11),
    ("CTX 0 6", 11),
    ("PROJECT 7", 10),
    ("READ 0 17", 4),
    ("JMP 0", 8),
    ("EMIT 0\nJMP 0", 6),
]:
    assert execute(machine.assemble(text))["last"][0] == err
    print("PASS trap", text, err)
for op, handle in [(1, 0), (3, -1), (2, 2), (7, 1), (0, 1), (-1, 1), (500, 1)]:
    g = new()
    s, t = scope(g, 0)
    r = g.call("AG Tools", dict(Geometry=s, Target=t, Opcode=op, Handle=handle)).outputs
    rejected = evaluate(g, g.store(r[0], "flag", r[1]))
    assert rejected["flag"] == [0] * 10
print("PASS seven malformed operation or handle pairs")
g = new()
s, t = scope(g, 1)
invalid = g.call("AG Agent", dict(Geometry=s, Target=t, Handle=3)).outputs
assert evaluate(g, g.store(invalid[0], "invalid", invalid["Status"]))["invalid"] == [3] * 12
print("PASS invalid handle retains original")
linear = bpy.data.node_groups["BC Linear HEAD"]
sockets = {n.label: n.inputs[1] for n in linear.nodes if n.label.startswith("head[")}
assert len(sockets) == 132
weights = {k: s.default_value for k, s in sockets.items()}
try:
    for s in sockets.values():
        s.default_value = 0.0
    linear.update_tag()
    bad = log(0)
    assert bad["action"][0] == 0 and bad["result"][0] == 3
    print("PASS zeroed checkpoint head forces invalid call, verifier blocked it")
finally:
    for k, s in sockets.items():
        s.default_value = weights[k]
    linear.update_tag()
assert log(0)["action"] == expected[0]
(root / "reports/parity.json").write_text(
    json.dumps(dict(comparisons=totals, max_abs_error=errors, traces=traces), indent=1)
)
print("PASS restored checkpoint")
