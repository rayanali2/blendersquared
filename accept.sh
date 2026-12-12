#!/bin/bash
set -eu
cd "$(dirname "$0")"
export BLENDER="${BLENDER:-$PWD/../../work/Blender.app/Contents/MacOS/Blender}"
scene=dist/BlenderComputer-Slice2.blend
check() {
    echo "Running $1"
    local log="reports/$1.log"
    shift
    "$BLENDER" -b --factory-startup --offline-mode -Y "$@" > "$log" 2>&1 || { tail -30 "$log"; return 1; }
}
mkdir -p reports dist
if [ "${1:-}" = "--rebuild" ]; then
    python3 learn.py
    python3 tests/checkpoint.py > reports/checkpoint.log
    check environment --python-exit-code 1 -P probe.py
    check build --python-exit-code 1 -P build.py
fi
check parity "$scene" --python-exit-code 1 -P verify.py
check audit "$scene" --python-exit-code 1 -P tests/audit.py
check hit-test --python-exit-code 1 -P tests/hit_test.py
check readouts --python-exit-code 1 -P tests/readouts.py
check inspection "$scene" --python-exit-code 1 -P tests/inspection.py -- --render
check app "$scene" --python-exit-code 1 -P tests/app.py -- --benchmark
check bench "$scene" --python-exit-code 1 -P tests/bench.py
echo "PASS headless acceptance"
