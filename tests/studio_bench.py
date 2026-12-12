"""Force an evaluated modifier update. Measure wall time including mesh access."""

import bpy, json, math, resource, statistics, sys, time
from pathlib import Path

assert (
    not bpy.app.online_access
    and not bpy.context.preferences.filepaths.use_scripts_auto_execute
)
ob = bpy.data.objects["Agent Studio"]
mod = ob.modifiers[0]
pins = {
    s.name: s.identifier
    for s in mod.node_group.interface.items_tree
    if s.in_out == "INPUT"
}
runs = {}
for task in (
    "Make a shelf",
    "Make a channel",
    "Make a tray",
    "Clean up these meshes",
    "delete everything",
):
    mod[pins["Request"]] = task
    for view in (0, 1):
        mod[pins["View"]] = view
        times = []
        for n in range(23):
            start = time.perf_counter_ns()
            ob.update_tag()
            result = ob.evaluated_get(bpy.context.evaluated_depsgraph_get()).data
            v, f = len(result.vertices), len(result.polygons)
            dt = (time.perf_counter_ns() - start) / 1e6
            if view:
                expected = [6, 18, 30, 12, 0][
                    [
                        "Make a shelf",
                        "Make a channel",
                        "Make a tray",
                        "Clean up these meshes",
                        "delete everything",
                    ].index(task)
                ]
                assert f == expected, (task, v, f)
            if n >= 3:
                times.append(round(dt, 3))
        key = task + " / " + str(view)
        runs[key] = dict(
            vertices=v,
            faces=f,
            median_ms=round(statistics.median(times), 3),
            p95_ms=sorted(times)[18],
            samples_ms=times,
        )
        print(key, v, f, runs[key]["median_ms"], runs[key]["p95_ms"], flush=True)
rss = resource.getrusage(resource.RUSAGE_SELF).ru_maxrss
report = dict(
    runs=runs,
    platform=sys.platform,
    peak_process_bytes=rss if sys.platform == "darwin" else rss * 1024,
)
print("Peak Blender process bytes", report["peak_process_bytes"])
Path(__file__).resolve().parents[1].joinpath("reports/studio-bench.json").write_text(
    json.dumps(report, indent=2) + "\n"
)
