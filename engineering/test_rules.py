"""Exercise live interpretations and save a replay suite."""

import hashlib
import json
import sys
from pathlib import Path
from engineering.rules import interpret, save_rule

requests = [
    "The LED display must never exceed 15000 faces",
    "Keep this object at or below 15000 polygons",
    "Only allow up to 15000 faces",
    "Keep the polygon count reasonable",
    "The width must be at least 200 cm",
]
binding = {
    "object": "LED-Text-Display",
    "revision": hashlib.sha256(
        Path("engineering/fixtures/led/GeoNodes_LED_Display.blend").read_bytes()
    ).hexdigest(),
}
rules = []
for i, request in enumerate(requests):
    answer = interpret(request)
    print(request, answer, flush=True)
    if i == 3:
        assert "question" in answer
        continue
    if i == 4:
        assert answer == dict(metric="extent_x", value=2, comparison=">=", tolerance=0)
    else:
        assert answer == dict(metric="faces", value=15000, comparison="<=", tolerance=0)
    rules.append(save_rule(request, binding, answer))
Path(sys.argv[-1]).write_text(json.dumps(rules, indent=2))
