#!/usr/bin/env bash
# Always run in a disposable checkout. Rebuilds the embedded graph.
set -euo pipefail
cd "$(dirname "$0")/.."
version=$("${BLENDER:-blender}" --version)
[[ "$version" == "Blender 4.5.17 LTS"* ]] || { echo "Expected Blender 4.5.17 LTS" >&2; exit 1; }
unset B2_FRESH B2_MIX B2_LABEL PYTHONOPTIMIZE
for check in grounding proposals planner_test; do
  python3 "tests/$check.py"
done
bash run.sh build_bridge.py
python3 package_extension.py
"${BLENDER:-blender}" --command extension validate dist/blender_squared_bridge-0.4.0.zip
for check in bridge_accept guard fidelity isolated join; do
  bash run.sh "tests/$check.py"
done
B2_OFFLINE=1 bash run.sh tests/jobs_live.py
