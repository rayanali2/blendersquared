"""Launch Blender twice on isolated files. Add --video for the edited silent film."""

from pathlib import Path
import argparse
import json
import os
import shutil
import subprocess
import tempfile

ROOT = Path(__file__).resolve().parents[1]
DIST = ROOT / "dist"
REPORT = ROOT / "reports"
BIN = os.environ.get("BLENDER") or shutil.which("blender")


def run(tmp, reopen, video):
    name = "studio-gui" + ("-reopened" if reopen else "")
    scene = tmp / ("applied.blend" if reopen else "isolated.blend")
    command = [
        BIN,
        "--factory-startup",
        "--offline-mode",
        "-Y",
        "--enable-event-simulate",
        str(scene),
        "--python-exit-code",
        "1",
        "--python-expr",
        "import bpy; bpy.context.preferences.view.show_splash=False",
        "--python",
        str(ROOT / "tests/studio_gui.py"),
        "--",
        str(tmp),
    ]
    if reopen:
        command.append("--reopen")
    if video:
        command.append("--video")
    path = REPORT / (name + ".log")
    print("Launching", name, scene, flush=True)
    with path.open("w") as f:
        result = subprocess.run(command, cwd=tmp, stdout=f, stderr=subprocess.STDOUT, timeout=240)
    text = path.read_text()
    marker = "STUDIO REOPEN PASS" if reopen else "STUDIO GUI PASS"
    if result.returncode or marker not in text or "Traceback" in text:
        raise SystemExit(text + "\nStudio GUI check failed")
    print(marker, flush=True)


def encode(tmp):
    """24 fps cut from actual screenshots. No simulated text or generated geometry."""
    cues = []
    concat = []
    elapsed = 0

    def shot(stem, frames):
        nonlocal elapsed
        sequence = stem.startswith(("orbit-", "move-"))
        source = (tmp if sequence else REPORT / "studio-gui") / (stem + ".png")
        target = tmp / f"shot{elapsed:03d}.png"
        shutil.copyfile(source, target)
        cues.append(dict(shot=stem, start=elapsed / 24, duration=frames / 24))
        concat.extend([f"file '{target.name}'", "option framerate 24", f"duration {frames/24:.8f}"])
        elapsed += frames

    shot("tray", 72)
    for i in range(1, 13):
        shot(f"move-{i:02d}", 2)
    shot("moved", 48)
    for i in range(4):
        shot(f"typing-{i}", 12)
    shot("shelf-entry", 24)
    for name in ("shelf", "channel", "cleanup", "refuse"):
        shot(name, 72)
    shot("restored", 48)
    for i in range(48):
        shot(f"orbit-{i:02d}", 1)
    shot("reveal", 12)
    shot("raw", 60)
    shot("applied", 48)
    shot("editable", 48)
    assert elapsed == 32 * 24
    (REPORT / "studio-gui-cues.json").write_text(json.dumps(cues, indent=2) + "\n")
    concat.extend(concat[-3:-1])
    (tmp / "timeline.txt").write_text("\n".join(concat) + "\n")
    subprocess.run(
        [
            "ffmpeg",
            "-v",
            "error",
            "-y",
            "-f",
            "concat",
            "-safe",
            "0",
            "-i",
            "timeline.txt",
            "-vf",
            "fps=24,scale=1920:-2:flags=lanczos",
            "-frames:v",
            str(elapsed),
            "-an",
            "-c:v",
            "libx264",
            "-pix_fmt",
            "yuv420p",
            "-crf",
            "15",
            "-preset",
            "fast",
            "-movflags",
            "+faststart",
            "studio.mp4",
        ],
        check=True,
        cwd=tmp,
    )
    shutil.copyfile(tmp / "studio.mp4", DIST / "studio-silent.mp4")


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("--video", action="store_true")
    parser.add_argument("--scene", type=Path, default=DIST / "BlenderAgent-Studio.blend")
    args = parser.parse_args()
    if not BIN:
        raise SystemExit("Set BLENDER to the Blender 4.5.17 LTS executable")
    REPORT.mkdir(exist_ok=True)
    with tempfile.TemporaryDirectory(prefix="Studio-") as folder:
        tmp = Path(folder)
        shutil.copyfile(args.scene, tmp / "isolated.blend")
        run(tmp, False, args.video)
        run(tmp, True, args.video)
        if args.video:
            encode(tmp)


if __name__ == "__main__":
    main()
