#!/bin/sh
set -eu
cd "$(dirname "$0")/.."
B="${BLENDER:-blender}"
tmp=$(mktemp -d)
trap 'rm -rf "$tmp"' EXIT
export BLENDER_USER_RESOURCES="$tmp"
"$B" --command extension build --source-dir extension --output-filepath gn_regression.zip
"$B" --command extension validate gn_regression.zip
"$B" --command extension install-file -r user_default -e "$PWD/gn_regression.zip"
"$B" -b -Y --python-exit-code 1 --python tests/extension_check.py -- --installed
if [ "${1:-}" = "--gui" ]; then
    "$B" -Y differences/tube-missing.difference.blend --python-expr 'import bpy;bpy.context.preferences.view.show_splash=False' --python-exit-code 1 --python tests/gui.py >reports/gui.log 2>&1
    grep 'PASS installed extension in GUI' reports/gui.log
fi
