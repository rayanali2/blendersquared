"""Reproducible installable ZIP. Includes the GN asset and no legacy modeling backend."""

from pathlib import Path
from zipfile import ZipFile, ZipInfo, ZIP_DEFLATED
from hashlib import sha256

root = Path(__file__).resolve().parent
(root / "dist").mkdir(exist_ok=True)
file = root / "dist/blender_squared_bridge-0.4.0.zip"
with ZipFile(file, "w") as z:
    for name in (
        "blender_manifest.toml",
        "__init__.py",
        "contract.py",
        "bridge.py",
        "intent.py",
        "proposal.py",
        "wire.py",
        "revision.py",
        "monitor.py",
        "bridge.blend",
        "planner.py",
        "COPYING",
    ):
        z.writestr(
            ZipInfo(name), (root / "extension" / name).read_bytes(), compress_type=ZIP_DEFLATED
        )
print(sha256(file.read_bytes()).hexdigest(), file.name)
