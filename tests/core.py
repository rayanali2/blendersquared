from pathlib import Path
import bpy, sys, time

root = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(root))
from cpu import G
import sensor, eyes, cpu, operations, agent, fixtures

bpy.ops.wm.read_factory_settings(use_empty=True)
pairs = fixtures.install()
eyes.build()
sensor.build()
sensor.source(pairs)
operations.dispatch()
operations.verify()
agent.loop()
for i in range(5):
    g = G("Harness " + str(i), {}, dict(Geometry="GEOMETRY"))
    pair = g.call("AG Scope", dict(Case=i)).outputs
    agentout = g.call("AG Agent", dict(Geometry=pair[0], Target=pair[1], Handle=1)).outputs
    log = agentout["Log"]
    log = g.store(log, "final", agentout["Status"])
    start = time.perf_counter()
    mesh = cpu.evalmesh(g.finish(dict(Geometry=log)))
    r = {
        k: [v.value for v in mesh.attributes[k].data]
        for k in (
            "Phase",
            "action",
            "result",
            "step",
            "Delta",
            "Valid",
            "Branch",
            "Unique",
            "final",
        )
    }
    print(i, r, time.perf_counter() - start, flush=True)
