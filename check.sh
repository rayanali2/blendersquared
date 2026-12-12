#!/bin/bash
set -eu
cd "$(dirname "$0")"
"${BLENDER:-blender}" -b --factory-startup --offline-mode -Y dist/BlenderAgent-Studio.blend --python-exit-code 1 -P "$@"
