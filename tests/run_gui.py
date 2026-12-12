"""Launch two stock, script-disabled Blender windows on isolated temporary copies."""

from pathlib import Path
import argparse
import os
import shutil
import subprocess
import tempfile

ROOT = Path(__file__).resolve().parents[1]
DIST = ROOT / "dist"
REPORT = ROOT / "reports"
BIN = (
    os.environ.get("BLENDER")
    or shutil.which("blender")
    or next(
        (
            str(p)
            for p in (
                ROOT.parent.parent / "work/Blender.app/Contents/MacOS/Blender",
                Path("/Applications/Blender.app/Contents/MacOS/Blender"),
            )
            if p.is_file()
        ),
        None,
    )
)


def run(name, scene, marker, save):
    command = [
        BIN,
        "--factory-startup",
        "--offline-mode",
        "--disable-autoexec",
        "--enable-event-simulate",
        str(scene),
        "--python-exit-code",
        "1",
        "--python-expr",
        "import bpy; bpy.context.preferences.view.show_splash=False",
        "--python",
        str(ROOT / "tests" / (name + ".py")),
        "--",
        str(save),
    ]
    if args.video:
        command.append("--video")
    print("Launching", name, scene, flush=True)
    log = REPORT / (name + ".log")
    with log.open("w") as stream:
        status = subprocess.run(
            command, cwd=scene.parent, stdout=stream, stderr=subprocess.STDOUT, timeout=240
        ).returncode
    output = log.read_text()
    if status or marker not in output or "Traceback (most recent call last)" in output:
        raise SystemExit(output + "\nGUI verification failed")
    print(marker, log, flush=True)


def movie(tmp):
    """Encode actual viewport captures. Annotate presses at their logged pixel coordinates."""
    import json

    events = json.loads((REPORT / "gui.json").read_text())[1:]
    events.extend(json.loads((REPORT / "resume.json").read_text()))
    timing = []
    marks = []
    cues = []
    elapsed = 0

    def frame(stem, frames):
        nonlocal elapsed
        path = tmp if stem.startswith("orbit-") else REPORT / "gui"
        if not stem.startswith("orbit-") or stem == "orbit-00":
            cues.append(
                dict(
                    shot=stem,
                    start=elapsed / 25,
                    duration=(48 if stem == "orbit-00" else frames) / 25,
                )
            )
        timing.append((path / (stem + ".png"), frames / 25))
        elapsed += frames

    def press(stem, frames):
        e = events.pop(0)
        assert e["shot"] == stem, (e["shot"], stem)
        p = e["pixel"]
        marks.append((p["x"], p["y"], (elapsed - 5) / 25, (elapsed + 6) / 25))
        frame(stem, frames)

    # A cold open from the actual completed tube precedes its full replay.
    frame("tube-applied", 60)
    frame("close", 40)
    frame("search", 25)
    press("tube-preview", 85)
    press("tube-applied", 40)
    frame("tube-undo", 25)
    press("tube-reapplied", 25)
    frame("resume-close", 25)
    press("tube-reset", 25)
    assert elapsed == 14 * 25
    press("gap-input", 30)
    press("gap-preview", 53)
    press("gap-applied", 42)
    press("clean-input", 22)
    press("clean-preview", 37)
    press("clean-blocked", 16)
    press("ambiguous-input", 25)
    press("ambiguous-preview", 43)
    press("ambiguous-blocked", 22)
    press("recovery-input", 20)
    press("recovery-preview", 40)
    press("recovery-applied", 25)
    assert not events and elapsed == 29 * 25
    for i in range(48):
        frame(f"orbit-{i:02}", 1)
    frame("oblique", 17)
    frame("reveal", 35)
    frame("AG-Observe-ROM", 28)
    frame("BC-Tensor-CPU", 32)
    frame("AG-Agent", 33)
    frame("AG-Verify", 32)
    frame("reveal", 50)
    assert elapsed == 40 * 25
    (REPORT / "video-cues.json").write_text(json.dumps(cues, indent=2) + "\n")
    lines = []
    for i, (src, duration) in enumerate(timing):
        target = tmp / f"{i}.png"
        shutil.copyfile(src, target)
        lines.extend([f"file '{target.name}'", f"duration {duration}"])
    lines.append(lines[-2])
    (tmp / "shots.txt").write_text("\n".join(lines) + "\n")

    # The Blender screenshot operator does not include the OS cursor.
    def dynamic(i):
        return "+".join(f"{row[i]}*between(t,{row[2]},{row[3]})" for row in marks)

    on = "+".join(f"between(t,{a},{b})" for _, _, a, b in marks)
    distance = "hypot(X-48,Y-48)"
    channel = f"if(between({distance},24,31),255,15)"
    opacity = f"if(between({distance},20,35),245,0)"
    graph = (
        "[0:v]fps=25[base];color=black:size=96x96:rate=25,format=rgba,"
        f"geq=r='{channel}':g='{channel}':b='{channel}':a='{opacity}'[ring];"
        f"[base][ring]overlay=x='{dynamic(0)}-48':y='H-({dynamic(1)})-48':"
        f"enable='{on}':shortest=1,scale=1920:-2:flags=lanczos[out]"
    )
    subprocess.run(
        [
            "ffmpeg",
            "-loglevel",
            "error",
            "-y",
            "-f",
            "concat",
            "-safe",
            "1",
            "-i",
            "shots.txt",
            "-filter_complex",
            graph,
            "-map",
            "[out]",
            "-c:v",
            "libx264",
            "-preset",
            "fast",
            "-crf",
            "15",
            "-pix_fmt",
            "yuv420p",
            "-frames:v",
            str(elapsed),
            "-an",
            "-movflags",
            "+faststart",
            str(tmp / "silent.mp4"),
        ],
        cwd=tmp,
        check=True,
    )
    shutil.copyfile(tmp / "silent.mp4", DIST / "demo-silent.mp4")


if __name__ == "__main__":
    parser = argparse.ArgumentParser()
    parser.add_argument(
        "--video", action="store_true", help="Also encode the screenshots with ffmpeg"
    )
    parser.add_argument("--scene", type=Path, default=DIST / "BlenderAgent-Studio.blend")
    args = parser.parse_args()
    if not BIN:
        raise SystemExit("Set BLENDER to the executable for Blender 4.5.17 LTS")
    REPORT.mkdir(exist_ok=True)
    with tempfile.TemporaryDirectory(prefix="AG-GUI-") as base:
        tmp = Path(base)
        isolated = tmp / "isolated.blend"
        save = tmp / "edited.blend"
        shutil.copyfile(args.scene, isolated)
        run("gui", isolated, "GUI PASS", save)
        run("resume", save, "REOPEN PASS", save)
        if args.video:
            movie(tmp)
