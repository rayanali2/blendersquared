"""Prepare public logs and generate checksums without publishing anything."""

import hashlib
from pathlib import Path
import re

root = Path(__file__).resolve().parent
reports = root / "reports"
for log in reports.glob("*.log"):
    s = log.read_text()
    s = s.replace(str(root), "<project>")
    s = re.sub(
        r'/Users/[^"\n\']*?/(?:isolated|restore|edited|BlenderAgent)\.blend',
        lambda m: "<isolated>/" + m.group().split("/")[-1],
        s,
    )
    s = re.sub(r'/var/folders/[^"\n\']*/', "<temporary>/", s)
    s = s.replace(str(root.parent.parent / "work/t4"), "<scratch>").replace(
        str(root.parent), "<outputs>"
    )
    log.write_text(s)
for md in [root / "README.md", *(root / "docs").glob("*.md")]:
    for path in re.findall(r"\]\(([^)]+)\)", md.read_text()):
        if "://" not in path and not path.endswith("SHA256SUMS"):
            assert (md.parent / path).exists(), (md, path)
with (reports / "SHA256SUMS").open("w") as out:
    for p in sorted(
        [
            *root.glob("*.json"),
            *(root / "provenance").glob("*"),
            *(root / "dist").glob("*"),
            *reports.glob("*.log"),
            *reports.glob("*.json"),
            *(reports / "gui").glob("*.png"),
            *(reports / "studio-gui").glob("*.png"),
            *(root / "media").glob("*"),
        ]
    ):
        print(hashlib.sha256(p.read_bytes()).hexdigest(), p.relative_to(root), sep="  ", file=out)
