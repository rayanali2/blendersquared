#!/usr/bin/env bash
# Supply B4 and a fresh report directory. Model inference is never required.
set -eu
cd "$(dirname "$0")/.."
out="$1"
mkdir "$out"
out=$(cd "$out" && pwd)
export BLENDER="${B4:?Set B4 to the Blender 4.5.17 executable}"
run(){ "$B4" -b --factory-startup --offline-mode -Y --python-exit-code 1 "$@"; }
check(){
    actual=0
    python3 engineering/check.py "$2" "$3" "$out/$4" || actual=$?
    test "$actual" = "$1"
}
fixtures=engineering/fixtures/repairs
python3 -m engineering.test_grounding
run -P engineering/test_geometry.py
run -P engineering/test_evaluation.py
run "$fixtures/repairs.blend" -P engineering/test_repair.py -- "$out"
check 3 "$fixtures/repairs.blend" engineering/fixtures/led/suite.json wrong-revision
check 0 engineering/fixtures/led/GeoNodes_LED_Display.blend engineering/fixtures/led/suite.json led
run "$fixtures/repairs.blend" -P engineering/showcase.py -- "$out/Investigation.blend"
for n in 1 2 3; do
    check 2 "$fixtures/repairs.blend" "$fixtures/checks.json" "faults-$n"
    check 0 "$out/verified.blend" "$fixtures/checks.json" "repaired-$n"
    run "$out/Investigation.blend" -P engineering/test_showcase.py -- "$out/trace-$n.json"
    cmp "$out/trace-1.json" "$out/trace-$n.json"
done
python3 tool_maker/package.py "$out/tool.zip"
"$B4" --command extension validate "$out/tool.zip"
echo "Offline verification passed"
