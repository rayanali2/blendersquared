"""Measure the saved CPU unchanged, including the stock dependency graph."""

import sys, statistics, time, json, platform
from pathlib import Path
import bpy

root = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(root))
from cpu import G
from machine import GAS

assert not bpy.context.preferences.filepaths.use_scripts_auto_execute
results = {}


def measure(name, rom, steps, gas, count, debug):
    g = G("Time " + name, dict(Geometry="GEOMETRY", P="INT", A="INT"), dict(Geometry="GEOMETRY"))
    node = g.call(
        "BC CPU", dict(ROM=g.call(rom).outputs[0], Debug=debug, Gas=gas, P=g.i["P"], A=g.i["A"])
    )
    geo = node.outputs["Output"]
    for k in ("Status", "Steps", "Count"):
        geo = g.store(geo, k, node.outputs[k])
    if debug:
        geo = g.store(geo, "last", g.read(node.outputs["Trace"], "op", steps - 1))
    if rom == "BC Loop ROM":
        geo = g.store(geo, "cell", g.read(node.outputs["RAM"], "word", 5))
    tree = g.finish(dict(Geometry=geo))
    obj = bpy.data.objects.new("Disposable benchmark", bpy.data.meshes.new("Seed"))
    bpy.context.scene.collection.objects.link(obj)
    mod = obj.modifiers.new(name, "NODES")
    mod.node_group = tree
    values = []
    for i in range(24):
        p, a = divmod(i % 4, 2)
        for key, val in [("P", p), ("A", a)]:
            mod[tree.interface.items_tree[key].identifier] = val
        obj.update_tag()
        start = time.perf_counter_ns()
        result = obj.evaluated_get(bpy.context.evaluated_depsgraph_get()).data
        read = lambda k: result.attributes[k].data[0].value
        tokens = [v.value for v in result.attributes["token"].data][:count]
        dt = (time.perf_counter_ns() - start) / 1e6
        if debug:
            assert read("last") == 0
        assert read("Steps") == steps and read("Status") == 1 and read("Count") == count
        if rom == "BC Loop ROM":
            assert read("cell") == 15 and tokens == [15]
        elif rom == "BC Squares ROM":
            assert tokens == [9, 4, 1]
        else:
            assert tokens == [1, p + 2, a + 4, 6]
        if i >= 4:
            values.append(round(dt, 3))
    results[name] = dict(
        median=round(statistics.median(values), 3),
        p95=sorted(values)[18],
        series=values,
        gas=gas,
        instructions=steps,
        tokens=count,
        debug=debug,
    )
    print(name, results[name], flush=True)
    bpy.data.objects.remove(obj, do_unlink=True)
    bpy.data.node_groups.remove(tree)


print(
    "Stock Blender",
    bpy.app.version_string,
    bpy.app.build_hash,
    platform.machine(),
    platform.mac_ver()[0],
)
print(
    "Graph count, nodes", len(bpy.data.node_groups), sum(len(g.nodes) for g in bpy.data.node_groups)
)
print("4 warm-ups + 20 evaluations, milliseconds incl. depsgraph and output read. No GPU redraw.")
measure("Memory loop", "BC Loop ROM", 37, 40, 1, False)
measure("Print squares", "BC Squares ROM", 21, 24, 3, False)
measure("Firmware", "BC Program ROM", 341, GAS, 4, False)
measure("Firmware with per-instruction trace", "BC Program ROM", 341, GAS, 4, True)
if sys.platform == "darwin":
    import resource

    print(
        "Process peak RSS bytes on macOS incl. Blender and instrumentation",
        resource.getrusage(resource.RUSAGE_SELF).ru_maxrss,
    )
(root / "reports/bench.json").write_text(json.dumps(results, indent=2))
