"""Run each existing suite in a disposable copy, bound to its supported executable."""
import argparse
import json
import os
from pathlib import Path
import re
import shutil
import subprocess
import sys
import tempfile
import time

ROOT = Path(__file__).resolve().parents[1]
PINS = {"B4": ("4.5.17", "2f5ec98689b8"), "B5": ("5.3.1", "6dba84d904e6")}
SUITES = {
    "historical": ("B5", [sys.executable, "regression/gn.py", "verify"]),
    "maker": ("B4", ["bash", "tool_maker/tests/check.sh"]),
    "computer": ("B4", ["bash", "scene_computer/tests/check.sh"]),
    "original": ("B4", ["bash", "-ec", "python3 scripts/project.py build && python3 scripts/project.py test"]),
    "live": ("B4", ["bash", "tool_maker/tests/accept_mesh.sh"]),
}


def run(name, output):
    worker, command = SUITES[name]
    version, commit = PINS[worker]
    row = dict(schema=1, suite=name, version=version, build=commit, status="error")
    start = time.monotonic()
    try:
        binary = Path(os.environ[worker]).resolve(strict=True)
        details = subprocess.check_output([binary, "--version"], text=True, timeout=20)
        if details.splitlines()[0].split()[1] != version or f"build hash: {commit}" not in details:
            raise ValueError(f"Expected Blender {version} build {commit}")
        with tempfile.TemporaryDirectory() as folder:
            root = Path(folder) / "suite"
            shutil.copytree(ROOT, root, ignore=shutil.ignore_patterns(".git", "__pycache__", ".local-model", "runs"))
            env = dict(os.environ, BLENDER=str(binary), BLENDER_USER_RESOURCES=folder + "/profile")
            env.pop("PYTHONOPTIMIZE", None)
            log = output / (name + ".log")
            with log.open("w") as stream:
                subprocess.run(command, cwd=root, env=env, stdout=stream,
                               stderr=subprocess.STDOUT, check=True, timeout=600)
            data = log.read_text()
            row["checks"] = [line for line in data.splitlines() if re.search(r"\b(PASS|passed|OK)\b", line)]
            if name == "live":
                row["correct"] = len(re.findall("^OK ", data, re.M))
                row["total"] = 12
                if row["correct"] != 12:
                    raise ValueError("Incomplete live suite")
            row["status"] = "passed"
    except (OSError, ValueError, KeyError, subprocess.SubprocessError) as exc:
        row["error"] = str(exc)
    row["seconds"] = round(time.monotonic() - start, 3)
    (output / (name + ".json")).write_text(json.dumps(row, indent=2))
    print(name, row["status"], row["seconds"], row.get("error", ""), flush=True)
    return row


if __name__ == "__main__":
    parser = argparse.ArgumentParser()
    parser.add_argument("--out", type=Path, required=True)
    parser.add_argument("suites", nargs="+", choices=SUITES)
    args = parser.parse_args()
    output = args.out.resolve()
    if output.is_relative_to(ROOT):
        parser.error("Use an output directory outside the checkout")
    output.mkdir(parents=True, exist_ok=True)
    results = [run(name, output) for name in args.suites]
    sys.exit(0 if all(row["status"] == "passed" for row in results) else 3)
