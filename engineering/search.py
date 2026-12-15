"""One isolated worker per fixture. Bound RSS, time and generated geometry."""

import json
import os
from pathlib import Path
import subprocess
import sys
import time
import psutil
from engineering.baseline import PINS, ROOT

FIXTURES = {
    "array": ("B5", "regression/fixtures/third.blend"),
    "tube": ("B5", "regression/fixtures/tube.blend"),
    "led": ("B4", "engineering/fixtures/led/GeoNodes_LED_Display.blend"),
}


def worker(kind, script, arguments, log, timeout=120):
    engine, path = FIXTURES[kind]
    command = [
        os.environ[engine],
        "-b",
        "--factory-startup",
        "--offline-mode",
        "-Y",
        str(ROOT / path),
        "--python-exit-code",
        "1",
        "-P",
        str(ROOT / "engineering" / script),
        "--",
        kind,
        *map(str, arguments),
    ]
    with log.open("w") as f:
        proc = subprocess.Popen(command, stdout=f, stderr=subprocess.STDOUT)
        monitor = psutil.Process(proc.pid)
        started = time.monotonic()
        try:
            while proc.poll() is None:
                try:
                    rss = monitor.memory_info().rss
                except psutil.NoSuchProcess:
                    break
                if rss > 3 * 1024**3 or time.monotonic() - started > timeout:
                    raise RuntimeError("Worker exceeded resource budget")
                time.sleep(0.1)
            if proc.wait() != 0:
                raise RuntimeError(f"Worker failed. See {log}")
        finally:
            if proc.poll() is None:
                proc.kill()
                proc.wait()


if __name__ == "__main__":
    output = Path(sys.argv[1]).resolve()
    output.mkdir(parents=True, exist_ok=True)
    total = 0
    for kind, (engine, fixture) in FIXTURES.items():
        path = output / f"{kind}.json"
        worker(kind, "scenarios.py", [439, path], output / f"{kind}.log")
        data = json.loads(path.read_text())
        assert data["build"] == PINS[engine][1]
        rows = data["scenarios"]
        valid = {
            json.dumps(r["case"], sort_keys=True)
            for r in rows
            if r["status"] == "evaluated"
        }
        print(kind, len(valid), len(rows), flush=True)
        assert valid and all(r.get("translation", True) for r in rows)
        total += len(valid)
    assert total >= 100
