"""Shrink only candidates already observed to reproduce a measured failure."""

import json
import os
from pathlib import Path
import random
import subprocess
import sys
from hypothesis import find, settings, strategies as st
from engineering.search import worker, ROOT

folder = Path(sys.argv[2]).resolve()
folder.mkdir(parents=True, exist_ok=False)


def batch(name, cases, save=False):
    source = folder / (name + ".cases.json")
    output = folder / (name + ".results.json")
    source.write_text(json.dumps(cases))
    worker(
        "array",
        "find_worker.py",
        [source, output, folder / (name + ".blend") if save else "-"],
        folder / (name + ".log"),
    )
    return json.loads(output.read_text())


def replay(path, name):
    destination = folder / name
    result = subprocess.run(
        [
            sys.executable,
            str(ROOT / "regression/gn.py"),
            "run",
            str(path),
            "--out",
            str(destination),
        ],
        env=dict(os.environ, BLENDER=os.environ["B5"]),
        timeout=90,
        capture_output=True,
        text=True,
    )
    if result.returncode != 2:
        raise RuntimeError(result.stdout[-1000:])
    (row,) = json.loads((destination / "summary.json").read_text())
    if row["status"] != "different":
        raise RuntimeError(row)
    return row


data = json.loads(Path(sys.argv[1]).read_text())
rows = batch("scan", [r["case"] for r in data["scenarios"]])
failures = [r for r in rows if r["signature"]]
original = failures[0]
(confirmed,) = batch("original", [original["case"]], True)
assert (
    confirmed["signature"] == original["signature"]
    and confirmed["before"] == original["before"]
)
count = original["case"]["value"]
trials = batch(
    "reduce",
    [
        dict(original["case"], value=n, points=k)
        for n in range(1, count + 1)
        for k in range(3, 9)
    ],
)
matches = {
    (r["case"]["value"], r["case"]["points"])
    for r in trials
    if r["signature"] == original["signature"]
}
small = find(
    st.tuples(st.integers(1, count), st.integers(3, 8)),
    lambda pair: pair in matches,
    settings=settings(database=None, max_examples=200),
    random=random.Random(439),
)
candidate = dict(original["case"], value=small[0], points=small[1])
(best,) = batch("minimal", [candidate], True)
assert best["signature"] == original["signature"]
manifest = json.loads((ROOT / "regression/cases/third.json").read_text())
manifest["fixture"] = "minimal.blend"
case_path = folder / "case.json"
case_path.write_text(json.dumps(manifest, indent=2))
first = replay(case_path, "difference")
signatures = []
for i in range(3):
    fresh = replay(Path(first["difference"]), f"repeat-{i}")
    assert (
        fresh["signature"] == first["signature"]
        and fresh["metrics"] == first["metrics"]
    )
    signatures.append(fresh["signature"])
report = dict(
    schema=1,
    evaluated=len(rows),
    failures=len(failures),
    unique=len({r["signature"] for r in failures}),
    original=original,
    reduced=best,
    signatures=signatures,
    metrics=first["metrics"],
)
(folder / "discovery.json").write_text(json.dumps(report, indent=2))
print("DISCOVERY PASS", len(failures), len(rows), small, len(signatures))
