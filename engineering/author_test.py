"""Generate a rule and preserve its binding to this exact source."""

import argparse, json, hashlib
from pathlib import Path
from engineering.rules import interpret, save_rule

parser = argparse.ArgumentParser()
parser.add_argument("fixture", type=Path)
parser.add_argument("object")
parser.add_argument("request")
parser.add_argument("output", type=Path)
parser.add_argument("--port", type=int, default=18097)
args = parser.parse_args()
test = interpret(args.request, args.port)
if "metric" not in test:
    print(json.dumps(test))
    raise SystemExit(3)
binding = dict(
    object=args.object, revision=hashlib.sha256(args.fixture.read_bytes()).hexdigest()
)
rule = save_rule(args.request, binding, test)
with args.output.open("x") as f:
    json.dump(rule, f, indent=2)
print(json.dumps(rule))
