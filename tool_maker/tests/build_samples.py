"""Build in an isolated factory session. Only public synthetic fixtures are exported."""

import json, sys, os
from pathlib import Path

root = Path(__file__).resolve().parents[2]
sys.path[:0] = [str(root), str(Path(__file__).parent)]
from scene import *
from tool_maker.contract import EXAMPLES
from tool_maker.runtime import compile_tool

args = sys.argv[sys.argv.index("--") + 1 :]
out = Path(args[0])
out.mkdir(exist_ok=True, parents=True)
kind = args[1]
idx = ["clearance", "rail"].index(kind)
live = "--live" in args
bpy.ops.wm.read_factory_settings(use_empty=True)
a, b = inputs(kind)
C.view_layer.update()
if live:
    from tool_maker.author import generate, share

    text = json.loads(Path(__file__).with_name("prompts.json").read_text())[kind][0]
    start = perf_counter()
    program = generate(text, int(os.getenv("B2_PORT", "8097")))
    print("LIVE", text, program, perf_counter() - start)
    assert program == EXAMPLES[idx]
else:
    program = EXAMPLES[idx]
obj = compile_tool(program, a, b)
result = read(obj)
print("PREVIEW", result)
assert result["status"] == 1
obj.select_set(True)
C.view_layer.objects.active = obj
file = str(out / (kind + ".blend"))
if live:
    share(obj, file, include_inputs=True)
else:
    bpy.ops.wm.save_as_mainfile(filepath=file, compress=True)
