#!/bin/bash
set -eu
cd "$(dirname "$0")"
"${BLENDER:-blender}" -b --factory-startup --offline-mode -Y dist/BlenderAgent.blend --python-exit-code 1 -P "$@"
