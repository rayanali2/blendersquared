"""Allow-list an installable authoring extension from the integrated checkout."""

import hashlib
from pathlib import Path
import sys
from zipfile import ZipFile, ZipInfo, ZIP_DEFLATED

root = Path(__file__).resolve().parent
source = root.parent / "scene_computer"
files = {
    name: (root / name).read_bytes()
    for name in (
        "blender_manifest.toml",
        "__init__.py",
        "author.py",
        "contract.py",
        "runtime.py",
        "engineering_ui.py",
    )
}
files["COPYING"] = (source / "extension/COPYING").read_bytes()
files["scene_computer/__init__.py"] = files["scene_computer/extension/__init__.py"] = (
    b""
)
for name in (
    "machine.py",
    "cpu.py",
    "src/nodes.py",
    "src/__init__.py",
    "config/defaults.json",
    "extension/planner.py",
    "extension/contract.py",
    "extension/proposal.py",
    "extension/intent.py",
):
    data = (source / name).read_bytes()
    if name == "cpu.py":
        data = data.replace(b"from src.nodes import", b"from .src.nodes import")
        data = data.replace(b"from machine import", b"from .machine import")
    files["scene_computer/" + name] = data

for name in ("__init__", "inspect_tool", "measurements", "rules", "repair", "registry"):
    data = (root.parent / "engineering" / (name + ".py")).read_bytes()
    files["engineering/" + name + ".py"] = data.replace(
        b"from tool_maker.", b"from .."
    ).replace(b"from engineering.", b"from .")

output = (
    Path(sys.argv[1])
    if len(sys.argv) > 1
    else Path("blender_squared_tool_maker-0.2.0.zip")
)
with ZipFile(output, "w") as archive:
    for name, data in sorted(files.items()):
        archive.writestr(ZipInfo(name), data, compress_type=ZIP_DEFLATED)
print(hashlib.sha256(output.read_bytes()).hexdigest(), output)
