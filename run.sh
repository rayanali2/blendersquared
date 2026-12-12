#!/bin/bash
set -eo pipefail
cd "$(dirname "$0")"
B="${BLENDER:-blender}"
"$B" -b --factory-startup --offline-mode -Y --python-exit-code 1 -P "$1" "${@:2}"
