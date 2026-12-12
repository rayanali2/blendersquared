"""Forced dependency-graph evaluations of the saved graphs. Excludes GUI redraw."""

from pathlib import Path
import sys, bpy, json, time, statistics, platform, resource

root = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(root))
from cpu import G

assert not bpy.app.online_access and not bpy.context.preferences.filepaths.use_scripts_auto_execute
print(bpy.app.version_string, bpy.app.build_hash, platform.machine(), platform.mac_ver()[0])
results = {}


def trial(what, case, expected):
    g = G("Benchmark", dict(Geometry="GEOMETRY", Case="INT"), dict(Geometry="GEOMETRY"))
    a, b = g.call("AG Scope", dict(Case=g.i["Case"])).outputs
    if what == "policy":
        ram = g.call("AG Records", dict(Geometry=a, Target=b, Phase=1, Handle=1)).outputs[0]
        o = g.call("AG Policy", dict(Memory=ram)).outputs
        mesh = g.store(o["Output"], "result", o["Action"])
    else:
        o = g.call("AG Agent", dict(Geometry=a, Target=b, Handle=1)).outputs
        mesh = g.store(o["Geometry"], "result", o["Status"])
    tree = g.finish(dict(Geometry=mesh))
    obj = bpy.data.objects.new("Timing", bpy.data.meshes.new("Empty"))
    bpy.context.scene.collection.objects.link(obj)
    mod = obj.modifiers.new("Timing", "NODES")
    mod.node_group = tree
    samples = []
    for n in range(24):
        mod[tree.interface.items_tree["Case"].identifier] = case
        obj.update_tag()
        start = time.perf_counter()
        data = obj.evaluated_get(bpy.context.evaluated_depsgraph_get()).data
        value = data.attributes["result"].data[0].value
        duration = (time.perf_counter() - start) * 1000
        assert value == expected, (value, expected)
        if n >= 4:
            samples.append(round(duration, 3))
    record = dict(median=statistics.median(samples), p95=sorted(samples)[18], series=samples)
    print(what, case, record, flush=True)
    results[what + str(case)] = record
    bpy.data.objects.remove(obj, do_unlink=True)
    bpy.data.node_groups.remove(tree)


trial("policy", 0, 2)
for i, expected in enumerate([1, 1, 4, 1, 2]):
    trial("loop", i, expected)
print(
    "Peak process RSS, including Blender and tests",
    resource.getrusage(resource.RUSAGE_SELF).ru_maxrss,
)
(root / "reports/bench.json").write_text(json.dumps(results, indent=2))
