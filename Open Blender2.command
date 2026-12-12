#!/bin/sh
cd "$(dirname "$0")" || exit 1
for executable in "${BLENDER:-}" "../../work/Blender.app/Contents/MacOS/Blender" "/Applications/Blender.app/Contents/MacOS/Blender"; do
    if [ -x "$executable" ]; then
        exec "$executable" --disable-autoexec "$PWD/dist/Blender2.blend"
    fi
done
exec blender --disable-autoexec "$PWD/dist/Blender2.blend"
