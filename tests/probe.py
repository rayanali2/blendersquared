from pathlib import Path
import sys, bpy, json

root = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(root))
import fixtures, eyes, cpu, sensor, abi, machine
from cpu import G

bpy.ops.wm.read_factory_settings(use_empty=True)
pairs = fixtures.install()
eyes.build()
sensor.build()
sensor.source(pairs)


def probe(i):
    g = G("Case " + str(i), {}, dict(Geometry="GEOMETRY"))
    pair = g.call("AG Scope", dict(Case=i)).outputs
    o = g.call("AG Records", dict(Geometry=pair[0], Target=pair[1], Phase=1, Handle=1)).outputs
    diag = g.call("AG Probe", dict(Memory=o[0])).outputs
    geo = diag["Trace"]
    for k in abi.FIELDS:
        geo = g.store(geo, k, o[k])
    for k in range(5):
        geo = g.store(geo, "byte" + str(k), g.read(diag["Output"], "token", k))
    mesh = cpu.evalmesh(g.finish(dict(Geometry=geo)))
    data = {a.name: [x.value for x in a.data] for a in mesh.attributes if a.data_type == "INT"}
    rec = [data[k][0] for k in abi.FIELDS]
    print(
        i,
        dict(zip(abi.FIELDS, rec)),
        data["status"][-1],
        [data["byte" + str(k)][0] for k in range(5)],
        flush=True,
    )
    assert data["status"][-1] == 1
    assert [data["R" + str(j)][29] for j in range(15)] == rec[:15]
    return rec


cases = [probe(i) for i in range(5)]
assert (
    cases[0][:5] == [1, 1, 90, 1, 2]
    and cases[1][2] == 160
    and cases[3][2] == 120
    and cases[2][2] == 0
    and cases[4][0] == 0
)
(root / "reports/probe.json").write_text(json.dumps(cases))
