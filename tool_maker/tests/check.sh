#!/usr/bin/env bash
set -euo pipefail
cd "$(dirname "$0")/../.."
tmp=$(mktemp -d)
trap 'rm -rf "$tmp"' EXIT
B="${BLENDER:-blender}"
run(){ "$B" -b --factory-startup --offline-mode -Y --python-exit-code 1 "$@"; }
python3 tool_maker/tests/abi.py
python3 tool_maker/tests/author.py
run -P tool_maker/tests/analytic.py
run -P tool_maker/tests/native.py -- "$tmp/demo.blend"
run "$tmp/demo.blend" -P tool_maker/tests/native_reopen.py
for k in clearance rail; do
  run -P tool_maker/tests/build_samples.py -- "$tmp" "$k"
  run "$tmp/$k.blend" -P tool_maker/tests/oracle.py -- "$k"
done
run "$tmp/rail.blend" -P tool_maker/tests/distinct.py
python3 tool_maker/package.py "$tmp/tool.zip"
"$B" --command extension validate "$tmp/tool.zip"
run -P tool_maker/tests/author_share.py -- "$tmp"
run "$tmp/clearance.blend" -P tool_maker/tests/equipment.py -- "$tmp/equipment.blend"
run "$tmp/equipment.blend" -P tool_maker/tests/equipment.py -- reopen
run -P tool_maker/tests/composition.py
