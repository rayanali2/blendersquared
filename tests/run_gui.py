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
BIN = os.environ.get("BLENDER") or shutil.which("blender") or next(
    (str(p) for p in (ROOT.parent.parent / "work/Blender.app/Contents/MacOS/Blender",
                       Path("/Applications/Blender.app/Contents/MacOS/Blender")) if p.is_file()),
    None)


def run(name, scene, marker, save):
    command = [BIN, "--factory-startup", "--offline-mode", "--disable-autoexec", "--enable-event-simulate",
               str(scene), "--python-exit-code", "1", "--python-expr",
               "import bpy; bpy.context.preferences.view.show_splash=False",
               "--python", str(ROOT/"tests"/(name+".py")), "--", str(save)]
    if args.video:
        command.append("--video")
    print("Launching", name, scene, flush=True)
    log = REPORT/(name+".log")
    with log.open("w") as stream:
        status = subprocess.run(command, cwd=scene.parent, stdout=stream,
                                stderr=subprocess.STDOUT, timeout=240).returncode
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
    elapsed = 0

    def frame(stem, frames):
        nonlocal elapsed
        path = tmp if stem.startswith("orbit-") else REPORT / "gui"
        timing.append((path / (stem + ".png"), frames / 25))
        elapsed += frames

    def press(stem, frames):
        e = events.pop(0)
        p = e["pixel"]
        marks.append((p["x"], p["y"], (elapsed-5)/25, (elapsed+6)/25))
        frame(stem, frames)

    frame("close", 32)
    frame("search", 25)
    press("cube-grow-prompt", 19)
    press("cube-grow-boot", 27)
    press("cube-grow-edit", 24)
    press("cube-grow-again", 35)
    for stem in ("sphere-subdivide", "cube-subdivide", "sphere-grow"):
        press(stem+"-prompt", 26)
        if stem == "sphere-grow":
            for gas, length in [(24, 28), (84, 24), (168, 24), (252, 24), (336, 24), (341, 38)]:
                frame(f"cpu-{gas}", length)
            frame(stem+"-prompt", 12)
        press(stem+"-boot", 34)
        press(stem+"-edit", 33)
    frame("resume-close", 14)
    press("reopened-edited", 26)
    assert not events
    for i in range(48):
        frame(f"orbit-{i:02}", 1)
    frame("oblique", 17)
    frame("reveal", 38)
    frame("BC-CPU", 35)
    frame("BC-CPU-detail", 30)
    frame("BC-Firmware-detail", 37)
    frame("BC-Command", 33)
    frame("reveal", 40)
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
    subprocess.run(["ffmpeg", "-loglevel", "error", "-y", "-f", "concat", "-safe", "1",
                    "-i", "shots.txt", "-filter_complex", graph, "-map", "[out]",
                    "-c:v", "libx264", "-preset", "fast", "-crf", "15", "-pix_fmt", "yuv420p",
                    "-movflags", "+faststart", str(tmp/"silent.mp4")], cwd=tmp, check=True)
    from narrate import narrate
    narrate(tmp/"silent.mp4")


if __name__ == "__main__":
    parser = argparse.ArgumentParser()
    parser.add_argument("--video", action="store_true", help="Also encode the screenshots with ffmpeg")
    parser.add_argument("--scene", type=Path, default=DIST/"BlenderComputer-Slice1.blend")
    args = parser.parse_args()
    if not BIN:
        raise SystemExit("Set BLENDER to the executable for Blender 4.5.17 LTS")
    REPORT.mkdir(exist_ok=True)
    with tempfile.TemporaryDirectory(prefix="BC-GUI-") as base:
        tmp = Path(base)
        isolated = tmp / "isolated.blend"
        save = tmp / "edited.blend"
        shutil.copyfile(args.scene, isolated)
        run("gui", isolated, "GUI PASS", save)
        run("resume", save, "REOPEN PASS", save)
        if args.video:
            movie(tmp)
