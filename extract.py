"""Use stock Blender 5.3.1 to export the two historical regression outputs unchanged."""

import bpy, json, hashlib
from pathlib import Path

root = Path(__file__).resolve().parent


def extract(name):
    obj = next(o for o in bpy.data.objects if o.name.startswith(name))
    return dict(
        vertices=[list(obj.matrix_world @ v.co) for v in obj.data.vertices],
        faces=[list(p.vertices) for p in obj.data.polygons],
    )


data = dict(
    old=extract("01  Before"),
    fixed=extract("02  After"),
    sha256=hashlib.sha256(Path(bpy.data.filepath).read_bytes()).hexdigest(),
)
assert (len(data["old"]["vertices"]), len(data["fixed"]["vertices"])) == (10, 12)
(root / "fixtures.json").write_text(json.dumps(data, indent=1))
print(data)
