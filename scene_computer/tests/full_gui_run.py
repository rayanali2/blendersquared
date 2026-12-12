"""Build a temporary package and drive two isolated Blender windows.

Default runs a scripted loopback endpoint for repeatable error injection.
--live uses the local llama.cpp endpoint for actual model decisions.
"""

from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path
from tempfile import TemporaryDirectory
from threading import Thread
from zipfile import ZipFile, ZIP_DEFLATED
import argparse
import json
import os
import shutil
import subprocess
import time

ROOT = Path(__file__).resolve().parents[1]


def call(op, t=0, v=(0, 0, 0), value=0):
    return dict(op=op, target=t, other=0, vector=list(v), value=value)


class Fixture(BaseHTTPRequestHandler):
    def log_message(self, *args):
        pass

    def send(self, doc):
        data = json.dumps(doc).encode()
        self.send_response(200)
        self.send_header("Content-Type", "application/json")
        self.send_header("Content-Length", str(len(data)))
        self.end_headers()
        self.wfile.write(data)

    def do_GET(self):
        self.send(
            dict(
                build_info="SCRIPTED fault injection",
                model_alias="test-fixture",
                chat_template="test",
            )
        )

    def do_POST(self):
        doc = json.loads(self.rfile.read(int(self.headers["Content-Length"])))
        user = json.loads(doc["messages"][1]["content"])
        request = user["request"]
        n = (
            len(user["this_turn"])
            if "this_turn" in user
            else sum(m["role"] == "assistant" for m in doc["messages"])
        )
        result = call("accept")
        if request == "Invalid":
            result = dict(op="out-of-contract")
        elif request == "Loop":
            result = call("move", 1, [1 + n, 0, 0])
        elif request == "Repeat":
            result = call("inspect", 1)
        elif request == "Refusal":
            result = call("refuse")
        elif request == "Recover":
            if not n:
                result = call("move", 16, [1, 0, 0])
            elif n == 1:
                assert "BAD_HANDLE" in str(doc["messages"])
                result = call("move", 1, [0, 0, 1])
        elif not n:
            if request == "Slow":
                time.sleep(1.6)
            if request.startswith("Scale"):
                assert "Cube" in user["previous_turns"][-1]["result"]
                assert user["current_objects"]["1"]["center"][0] == 2.0
                result = call("scale", 1, value=1.5)
            elif request.endswith("positive Y"):
                assert user["previous_turns"]
                result = call("move", 1, [0, 1, 0])
            elif request.endswith("positive Z"):
                result = call("move", 1, [0, 0, 1])
            else:
                result = call("move", 1, [2, 0, 0])
        self.send(dict(choices=[dict(message=dict(content=json.dumps(result)))]))


def main():
    p = argparse.ArgumentParser()
    p.add_argument("--live", action="store_true")
    p.add_argument("--port", type=int, default=8088)
    p.add_argument("--model", default="blender-local")
    p.add_argument("--package", type=Path)
    p.add_argument("--output", type=Path, default=ROOT / "reports/bridge")
    p.add_argument("--bridge", action="store_true")
    args = p.parse_args()
    binary = os.environ.get("BLENDER") or shutil.which("blender")
    if not binary:
        raise SystemExit("Set BLENDER to Blender 4.5.17 LTS")
    profile = "bridge" if args.bridge else "live" if args.live else "fixture"
    output = args.output.resolve() / ("full-gui-" + profile)
    output.mkdir(parents=True, exist_ok=True)
    if not (args.live or args.bridge):
        server = ThreadingHTTPServer(("127.0.0.1", 0), Fixture)
        args.port = server.server_port
        args.model = "test-fixture"
        Thread(target=server.serve_forever, daemon=True).start()
    with TemporaryDirectory(prefix="full-gui-") as tmp:
        base = Path(tmp).resolve()
        env = dict(os.environ, BLENDER_USER_RESOURCES=str(base / "profile"), TMPDIR=str(base))
        if args.package:
            shutil.copyfile(args.package, base / "agent.zip")
        else:
            with ZipFile(base / "agent.zip", "w", ZIP_DEFLATED) as z:
                for f in sorted((ROOT / "extension").iterdir()):
                    if f.suffix in (".py", ".toml", ".blend"):
                        z.write(f, f.name)
        for phase in ("install", "reopen"):
            argv = [binary, "--factory-startup", "-Y", "--offline-mode", "--enable-event-simulate"]
            if phase == "reopen":
                argv.extend([str(base / "edited.blend")])
            argv.extend(
                [
                    "--python-exit-code",
                    "1",
                    "--python",
                    str(ROOT / "tests/full_gui.py"),
                    "--",
                    str(base),
                    str(output),
                    phase,
                    profile,
                    str(args.port),
                    args.model,
                ]
            )
            logfile = output / (phase + ".log")
            print("Launch", profile, phase, flush=True)
            with logfile.open("w") as out:
                code = subprocess.run(
                    argv, cwd=base, env=env, stdout=out, stderr=subprocess.STDOUT, timeout=480
                ).returncode
            log = (
                logfile.read_text().replace(str(base), "<isolated>").replace(str(ROOT), "<project>")
            )
            logfile.write_text(log)
            if code or "Traceback" in log or "GUI PASS" not in log:
                raise SystemExit(log)
            print("PASS", phase, flush=True)
        if args.bridge:
            for src, name in [
                ("start.blend", "Bridge-Start.blend"),
                ("edited.blend", "Bridge-Review.blend"),
            ]:
                shutil.copyfile(base / src, output / name)


if __name__ == "__main__":
    main()
