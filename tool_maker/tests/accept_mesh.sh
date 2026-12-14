#!/usr/bin/env bash
# Run with a loopback llama.cpp model on port 18097 and a desktop session.
set -euo pipefail
cd "$(dirname "$0")/../.."
B="${BLENDER:-blender}"
dest=$(mktemp -d "${TMPDIR:-/tmp}/mesh-tools.XXXXXX")
echo "Evidence directory $dest"
run() {
    "$B" -b --factory-startup --offline-mode -Y --python-exit-code 1 "$@"
}
run -P tool_maker/tests/live_composition.py | tee "$dest/live.log"
run -P tool_maker/tests/reply.py | tee "$dest/reply.log"
python3 tool_maker/package.py "$dest/tool.zip"
BLENDER_USER_RESOURCES="$dest/profile" "$B" -p 30 50 1320 820 --factory-startup --offline-mode -Y \
    --python-exit-code 1 -P tool_maker/tests/installed_mesh.py -- "$dest/tool.zip" "$dest" compose | tee "$dest/gui.log"
grep -q 'UI UNDO PASS' "$dest/gui.log"
run "$dest/Author.blend" -P tool_maker/tests/reopen_mesh.py | tee "$dest/reopen.log"
run -P tool_maker/tests/portable_mesh.py -- "$dest/portable.blend" | tee "$dest/offline.log"
for kind in clearance rail; do
    TM_PORT=18097 BLENDER_USER_RESOURCES="$dest/profile-$kind" "$B" --factory-startup --offline-mode -Y \
        --python-exit-code 1 -P tool_maker/tests/installed.py -- "$dest/tool.zip" "$dest" "$kind" | tee "$dest/$kind.log"
    grep -q "AUTHOR PASS $kind" "$dest/$kind.log"
done
