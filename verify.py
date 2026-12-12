"""Native differential tests, run in a new Blender or against the saved release."""

from pathlib import Path
import bpy, sys, math, json, time, itertools, hashlib

root = Path(__file__).resolve().parent
sys.path.insert(0, str(root))
import cpu, tensor, reference, machine
from cpu import G

assert not bpy.context.preferences.filepaths.use_scripts_auto_execute and not bpy.app.online_access
print(
    "Stock Blender",
    bpy.app.version_string,
    bpy.app.build_hash,
    "online and autoexec off",
    flush=True,
)
if "BC Tensor CPU" not in bpy.data.node_groups:
    bpy.ops.wm.read_factory_settings(use_empty=True)
    tensor.build()
print("Checkpoint", hashlib.sha256((root / "weights.json").read_bytes()).hexdigest(), flush=True)


def evaluate(p, gas=227, mode="Output", rom="BC Program ROM", debug=True):
    g = G(f"Probe {len(bpy.data.node_groups)}", {}, dict(Geometry="GEOMETRY"))
    o = g.call(
        "BC Tensor CPU",
        dict(ROM=g.call(rom).outputs[0], Gas=gas, Debug=debug, **dict(zip(tensor.PINS, p))),
    ).outputs
    geo = o[mode]
    for k in ("Steps", "Status", "Count"):
        geo = g.store(geo, "final" + k, o[k])
    tree = g.finish(dict(Geometry=geo))
    mesh = cpu.evalmesh(tree)
    read = {
        a.name: [v.value for v in a.data]
        for a in mesh.attributes
        if a.data_type in ("INT", "FLOAT")
    }
    bpy.data.meshes.remove(mesh)
    bpy.data.node_groups.remove(tree)
    return read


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


H = [(5, 6, 8, 9), (6, 5, 9, 8)]
for p in H:
    target, rows = reference.generate(p)
    for i in range(14):
        ctx = reference.prompt(p) + target[:i]
        native = evaluate(p, 15 + 16 * i, "Tape")
        assert native["finalStatus"][0] == 8 and native["finalCount"][0] == i
        checkstage(native, rows[i], ctx)
    print("PASS all stages, prefixes 5 to 18", p, errors, flush=True)
results = []
for p in itertools.product((5, 6), (5, 6), (8, 9), (8, 9)):
    y = evaluate(p)
    ref, rows = reference.generate(p)
    a, b, x, v = p
    actual = y["token"]
    assert y["finalSteps"][0] == 227 and y["finalStatus"][0] == 1 and y["finalCount"][0] == 14
    assert actual == ref == [1, 2, 3, a, 2, 4, b, 7, 3, x, 7, 4, v, 10], (p, actual, ref)
    assert y["step"] == list(range(16, 225, 16)) and y["pc"] == [15] * 14
    native = [[y["logit" + str(k)][i] for k in range(11)] for i in range(14)]
    for i, row in enumerate(rows):
        compare("autoregressive logits", native[i], row["logit"])
    results.append(dict(prompt=p, held=p in H, tokens=actual, steps=y["step"], logits=native))
    print("PASS", p, actual, "held" if p in H else "train", flush=True)
r = reference.generate(H[0])[0]
tr = evaluate(H[0], mode="Trace")
pcs = [0, 1] + list(range(2, 18)) * 14 + [18]
assert tr["pc"] == pcs
assert tr["op"] == [machine.FIRMWARE[i][0] for i in pcs]
assert [x for x in tr["emit"] if x >= 0] == r
assert tr["status"] == [0] * 226 + [1]
for prompt in H:
    trace = tr if prompt == H[0] else evaluate(prompt, mode="Trace")
    expected = machine.run(machine.FIRMWARE, factors=prompt)["trace"]
    for key, col in zip(cpu.TRACE, zip(*expected), strict=True):
        assert trace[key] == list(col), (key, trace[key], col)
print("PASS all 16 registers and trace fields, 227 instructions on both holdouts")
print("PASS all 227 PCs, opcodes and writes to the 14-byte output buffer")
for name, code, expected in [("squares", machine.PRINT, [9, 4, 1]), ("ram", machine.LOOP, [15])]:
    rom = cpu.rom("Independent " + name, code)
    y = evaluate(H[0], 64, rom=rom)
    assert y["token"][: y["finalCount"][0]] == expected and y["finalStatus"][0] == 1
    print("PASS interchangeable", name, expected)
for case, code, expected in [
    ("bank", machine.assemble("PROJECT 7"), 10),
    ("opcode", [(24, 0, 0, 0)], 3),
    ("address", machine.assemble("LI 2 20\nREAD 3 2"), 5),
    ("gas", machine.assemble("JMP 0"), 8),
    ("capacity", machine.assemble("EMIT 0\nJMP 0"), 6),
]:
    rom = cpu.rom("Invalid " + case, code)
    assert evaluate(H[0], 64, rom=rom)["finalStatus"][0] == expected
    print("PASS trap", case, expected)
head = bpy.data.node_groups["BC Linear Q"]
sockets = [n.inputs[1] for n in head.nodes if n.label.startswith("q[")]
initial = [s.default_value for s in sockets]
assert len(sockets) == 144
try:
    for s in sockets:
        s.default_value = 0.0
    head.update_tag()
    tape = evaluate(H[0], 63, "Tape")
    assert max(abs(a - 1 / 8) for a in tape["att"][:8]) < 1e-6
    erased = evaluate(H[0])["token"]
    print("PASS zero query matrix makes attention uniform and changes bytes", erased, flush=True)
    assert erased != r
finally:
    for s, w in zip(sockets, initial):
        s.default_value = w
    head.update_tag()
assert evaluate(H[0], debug=False)["token"] == r
print("PASS restore Q. Worst absolute errors", errors, "values", sum(totals.values()))
(root / "reports/parity.json").write_text(
    json.dumps(
        dict(max_abs_error=errors, compared=totals, programs=results, zero_Q=erased), indent=1
    )
)

# Counterfactual in a disposable ROM only. Inject one bad first token, keeping
# the prompt and learned graph fixed. Let the model predict the remaining 13.
diagnostic = machine.assemble("LI 0 5\nEMIT 0\n" + machine.SOURCE.replace("LI 13 14", "LI 13 13"))
probe = cpu.rom("Feedback intervention", diagnostic)
obs = evaluate(H[0], rom=probe)
prefix = reference.prompt(H[0]) + [5]
feedback_error = 0.0
for i in range(1, 14):
    expected_row = reference.step(prefix)["logit"]
    for j, value in enumerate(expected_row):
        feedback_error = max(feedback_error, abs(value - obs[f"logit{j}"][i]))
    prefix.append(max(range(11), key=expected_row.__getitem__))
assert feedback_error < 1e-4
assert obs["finalStatus"][0] == 1 and obs["token"] == prefix[5:]
assert obs["token"][3] == 6 and r[3] == 5
print(
    "PASS feedback intervention. Forcing initial 5 instead of 1 changed fourth prediction 5 to 6.",
    "Remaining 143 logits max absolute error",
    feedback_error,
    obs["token"],
)
