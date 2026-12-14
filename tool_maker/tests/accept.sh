#!/usr/bin/env bash
# Two explicit invocations. The operator stops their own language server between phases.
set -euo pipefail
cd "$(dirname "$0")/../.."
out="${2:?Use an absolute path to a new evidence directory}"
[[ $out = /* ]] || exit 2
B="${BLENDER:-blender}"
zip="$out/blender_squared_tool_maker-0.1.0.zip"
testdir=tool_maker/tests
if [[ $1 == author ]]; then
  mkdir "$out"
  python3 tool_maker/package.py "$zip"
  python3 "$testdir/language.py" "$out/model.json"
  for k in clearance rail; do
    BLENDER_USER_RESOURCES="$out/profile-$k" "$B" --factory-startup --offline-mode -Y --python-exit-code 1 -P "$testdir/installed.py" -- "$zip" "$out/authored" "$k"
  done
elif [[ $1 == recipient ]]; then
  python3 -c 'import socket; s=socket.socket(); assert s.connect_ex(("127.0.0.1",8097))!=0,"Stop the test model first"'
  mkdir "$out/recipient"
  run(){
    local profile
    profile=$(mktemp -d "$out/profile.XXXXXX")
    BLENDER_USER_RESOURCES="$profile" "$B" "$@"
  }
  for k in clearance rail; do
    clean="$out/recipient/$k"
    mkdir "$clean"
    cp "$out/authored/$k.blend" "$clean/input.blend"
    run -b --factory-startup --offline-mode -Y "$out/authored/$k-empty.blend" --python-exit-code 1 -P "$testdir/recipient.py" -- empty "$k"
    export TM_SAVE_STARTER=1
    run --enable-event-simulate --factory-startup --offline-mode -Y "$clean/input.blend" --python-exit-code 1 -P "$testdir/window.py" -- "$out/frames" "$k"
    run -b --factory-startup --offline-mode -Y "$out/frames/$k-rebound.blend" --python-exit-code 1 -P "$testdir/recipient.py" -- rebound "$k"
    cp "$out/frames/$k.blend" "$clean/input.blend"
    run -b --factory-startup --offline-mode -Y "$clean/input.blend" --python-exit-code 1 -P "$testdir/oracle.py" -- "$k"
  done
else
  echo 'Use author or recipient' >&2; exit 2
fi
