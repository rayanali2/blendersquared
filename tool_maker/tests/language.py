"""Score generation after validation. No expected program enters the model context."""

from pathlib import Path
import json, sys, time, os

sys.path.insert(0, str(Path(__file__).resolve().parents[2]))
from tool_maker.author import generate
from tool_maker.contract import EXAMPLES

cases = json.loads(Path(__file__).with_name("prompts.json").read_text())
rows = []
for kind, expected in zip(cases, EXAMPLES, strict=True):
    for request in cases[kind]:
        t = time.perf_counter()
        try:
            result = generate(request, int(os.getenv("B2_PORT", "8097")))
        except ValueError as e:
            result = str(e)
        rows.append(
            dict(
                request=request,
                program=result,
                passed=result == expected,
                seconds=round(time.perf_counter() - t, 2),
            )
        )
        print(rows[-1], flush=True)
        Path(sys.argv[-1]).write_text(json.dumps(rows, indent=2))
assert all(r["passed"] for r in rows)
