import sys, bpy
from pathlib import Path

root = Path(__file__).resolve().parent
sys.path.insert(0, str(root))
import cpu

bpy.ops.wm.read_factory_settings(use_empty=True)
print(
    "native",
    bpy.app.version_string,
    bpy.app.build_hash,
    "autoexec",
    bpy.context.preferences.filepaths.use_scripts_auto_execute,
)
cpu.gate_test()
import machine as m, time, json
from cpu import G

cpu.machine()


def probe(name, code, gas, weights=None, p=0, a=0):
    rom = cpu.rom(name, code, weights)
    g = G(name + " trace", {}, dict(Geometry="GEOMETRY"))
    o = g.call("BC CPU", dict(ROM=g.call(rom).outputs[0], Gas=gas, Debug=True, P=p, A=a)).outputs
    geo = o["Trace"]
    for k in ["Status", "Count", "Steps"]:
        geo = g.store(geo, "final" + k, o[k])
    geo = g.store(geo, "ram", g.read(o["RAM"], "word", g.index))
    geo = g.store(geo, "token", g.read(o["Output"], "token", g.index))
    tree = g.finish(dict(Geometry=geo))
    st = time.perf_counter()
    mesh = cpu.evalmesh(tree)
    ms = (time.perf_counter() - st) * 1000
    ref = m.run(code, weights, p, a, gas)

    def at(k, i=0):
        return mesh.attributes[k].data[i].value

    assert at("finalSteps") == ref["steps"], (at("finalSteps"), ref["steps"])
    for i, row in enumerate(ref["trace"]):
        observed = [at(k, i) for k in cpu.TRACE]
        assert observed == row, (i, observed, row)
    assert [at("ram", i) for i in range(min(16, gas))] == ref["ram"][:gas]
    assert [at("token", i) for i in range(at("finalCount"))] == [o[0] for o in ref["output"]]
    assert at("finalStatus") == ref["status"]
    print(
        "PASS",
        name,
        ref["steps"],
        "instructions",
        "status",
        ref["status"],
        "out",
        ref["output"],
        round(ms, 2),
        "ms",
        flush=True,
    )
    bpy.data.meshes.remove(mesh)
    return ref


alltrace = {}
for name, code in [("Memory loop", m.LOOP), ("Print squares", m.PRINT), *m.FAULTS.items()]:
    alltrace[name] = probe(name, code, 64)
(root / "reports" / "computer.json").write_text(
    json.dumps({"columns": cpu.TRACE, "programs": alltrace}, indent=1)
)
import learn

W, _ = learn.train()
assert W == json.loads((root / "weights.json").read_text())
Z = [[0] * 7 for i in range(7)]
changed = [row[:] for row in W]
changed[4][6] = 2
details = []
for i, (p, a, w) in enumerate(
    [(*k, W) for k in (*learn.TRAIN, learn.HOLD)] + [(1, 0, Z), (1, 0, changed)]
):
    out, logits = learn.generate(w, p, a)
    r = probe("Firmware " + str(i), m.FIRMWARE, m.GAS, w, p, a)
    dots = [step[2 + 9] for step in r["trace"] if step[1] == 14]
    assert dots == sum(logits, []) == r["logits"]
    assert [x[0] for x in r["output"]] == out
    if w == W:
        assert out == learn.corpus(p, a)
    if w == Z:
        assert out == [0] * 4
    if w == changed:
        assert out != learn.corpus(p, a)
    details.append(
        dict(
            prompt=[p, a],
            mode=("trained" if i < 4 else "zero" if i == 4 else "perturbed"),
            output=r["output"],
            steps=r["steps"],
            logits=logits,
        )
    )
    print("PASS exact native logits", logits, "tokens", out, flush=True)
(root / "reports/inference.json").write_text(json.dumps(details, indent=2))
