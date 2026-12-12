#!/bin/bash
set -eu
cd "$(dirname "$0")"
export BLENDER="${BLENDER:-blender}"
mkdir -p dist reports
check(){
 local log="reports/$1.log"
 echo "Running $1"
 shift
 "$@" > "$log" 2>&1 || { tail -30 "$log"; return 1; }
}
if [ "${1:-}" = "--rebuild" ]; then
 check collect bash run.sh tests/collect.py
 check train python3 learn.py
 check build bash run.sh build.py
fi
check gates bash run.sh tests/gates.py
check eyes bash run.sh tests/eyes.py
check probe bash run.sh tests/probe.py
check core bash run.sh tests/core.py
check requests bash run.sh tests/requests_gn.py
check panels bash check.sh tests/panels.py
check policy bash check.sh tests/policy.py
check shapes bash run.sh tests/shapes.py
check studio-jobs bash check.sh tests/studio_jobs.py
check studio-rules bash check.sh tests/studio_jobs.py -- rules
check studio-fixed bash check.sh tests/studio_jobs.py -- fixed
check still bash run.sh tests/still.py
check audit bash check.sh tests/audit.py
check parity bash check.sh verify.py
check field bash check.sh tests/field.py -- --report
check bench bash check.sh tests/bench.py
check studio-bench bash check.sh tests/studio_bench.py
echo 'PASS native acceptance'
