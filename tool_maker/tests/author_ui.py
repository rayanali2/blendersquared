"""Headless Blender smoke test of the zipped extension and live loopback model."""
from pathlib import Path
from zipfile import ZipFile
import sys
import bpy

archive, directory = map(Path, sys.argv[-2:])
with ZipFile(archive) as z:
    z.extractall(directory / "test_addon")
sys.path.insert(0, str(directory))
import test_addon
test_addon.register()
s = bpy.context.scene.tm_author
s.request = "Highlight overlapping mesh boxes in A and B when penetration exceeds 1 cm."
assert bpy.ops.tm.generate() == {"FINISHED"}
print(s.program)
for i, name in enumerate(("a", "b")):
    c = bpy.data.collections.new(name)
    bpy.context.scene.collection.children.link(c)
    obj = bpy.data.objects["Cube"].copy()
    c.objects.link(obj)
    obj.location.x = i * 0.2
    setattr(s, name, c)
assert bpy.ops.tm.preview() == {"FINISHED"}
def status():
    mesh = s.preview.evaluated_get(bpy.context.evaluated_depsgraph_get()).data
    return mesh.attributes["tm_status"].data[0].value
assert status() == 1
s.b.objects[0].location.x = 10
assert status() == 0
assert bpy.ops.tm.share(filepath=str(directory / "output.blend")) == {"FINISHED"}
test_addon.unregister()
print("Author operators passed")
