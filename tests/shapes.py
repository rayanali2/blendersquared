"""Compare fresh native autoregressive runs to scalar math. Synthetic weights only."""

import bpy, sys, random, time, resource
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
import tensor, reference, cpu
from tensor_spec import Layout

assert not bpy.app.online_access and not bpy.context.preferences.filepaths.use_scripts_auto_execute


def run(d, h, v, p, c, n):
    bpy.ops.wm.read_factory_settings(use_empty=True)
    rng = random.Random(1200 + d)

    def matrix(rows, cols):
        return [[rng.uniform(-0.3, 0.3) for i in range(cols)] for j in range(rows)]

    w = {k: matrix(d, d) for k in "qkvo"}
    w.update(
        token=matrix(v, d),
        pos=matrix(p, d),
        up=matrix(h, d),
        down=matrix(d, h),
        head=matrix(c, d),
    )
    reference.W = w
    spec = Layout.inspect(w, n)
    for key, invalid in (("down", []), ("q", [[0]]), ("head", [[float("nan")] * d])):
        try:
            Layout.inspect({**w, key: invalid}, n)
        except ValueError:
            pass
        else:
            raise AssertionError(key)
    for prefix, count in (([0] * n, p - n + 2), ([0] * (n - 1), 1), ([v] * n, 1)):
        try:
            spec.generate(prefix, count)
        except ValueError:
            pass
        else:
            raise AssertionError("Invalid generation accepted")
    cpu.gates()
    cpu.machine()
    tensor.computer(w, n)
    print(spec, "nodes", sum(len(t.nodes) for t in bpy.data.node_groups))
    for j in range(2):
        prefix = [rng.randrange(v) for _ in range(n)]
        count = p - n + 1
        code = spec.generate(prefix, count)
        rom = cpu.rom("Program " + str(j), code)
        g = cpu.G("Test " + str(j), {}, dict(Geometry="GEOMETRY"))
        out = g.call(
            "BC Tensor CPU",
            dict(ROM=g.call(rom).outputs[0], Gas=len(code), Debug=True, Memory=g.line(16)),
        ).outputs
        geo = g.store(out["Output"], "halt", out["Status"])
        tree = g.finish(dict(Geometry=geo))
        start = time.perf_counter()
        mesh = cpu.evalmesh(tree)
        took = time.perf_counter() - start

        def get(key, i):
            return mesh.attributes[key].data[i].value

        assert get("halt", 0) == 1
        ids = prefix[:]
        error = 0
        for i in range(count):
            logits = reference.step(ids)["logit"]
            assert get("token", i) == logits.index(max(logits))
            ids.append(get("token", i))
            for k, x in enumerate(logits):
                error = max(error, abs(get("logit" + str(k), i) - x))
        assert error < 1e-4
        print(
            "PASS",
            prefix,
            "=>",
            ids[n:],
            len(code),
            "steps",
            c * count,
            "logits",
            "max error",
            error,
            "cold ms",
            round(1000 * took, 2),
            flush=True,
        )


run(7, 11, 13, 10, 9, 3)
run(16, 24, 23, 16, 17, 8)
print("Peak process RSS", resource.getrusage(resource.RUSAGE_SELF).ru_maxrss)
