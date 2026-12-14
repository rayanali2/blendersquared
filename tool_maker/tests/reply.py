"""New wording and clarification probe. Use the same tetrahedron oracle."""
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).parent))
from composition import scene, suite, verify, compile_tool
from tool_maker.author import observe, propose

layout = suite["layouts"][1]
a, b = scene(layout)
evidence = observe(a, b)
request = "I'd like to slide a copy of my mesh a little."
reply = propose(request, evidence, port=18097)
print("CLARIFY", reply, flush=True)
assert "question" in reply
program = propose("Move it 400 mm along -Y.", evidence, dict(request=request, **reply), 18097)
print("REPLY", program, flush=True)
verify(compile_tool(program, a), layout, "transform")
print("REPLY PASS")
