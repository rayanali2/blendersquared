"""Attach the demo's optional English subtitles and recorded synthetic narration."""

from pathlib import Path
import subprocess
import sys

ROOT = Path(__file__).resolve().parents[1]


def narrate(silent):
    studio = silent.name == "studio-silent.mp4"
    narration = "studio" if studio else "narration"
    subtitles = "studio" if studio else "en"
    title = (
        "Studio | From two meshes to a fitted tray"
        if studio
        else "Finding a welded seam"
    )
    movie = "studio-demo" if studio else "demo"
    subprocess.run(
        [
            "ffmpeg",
            "-loglevel",
            "error",
            "-y",
            "-i",
            str(silent),
            "-i",
            str(ROOT / f"media/{narration}.m4a"),
            "-i",
            str(ROOT / f"media/{subtitles}.srt"),
            "-map",
            "0:v:0",
            "-map",
            "1:a:0",
            "-map",
            "2:s:0",
            "-c:v",
            "copy",
            "-c:a",
            "copy",
            "-c:s",
            "mov_text",
            "-metadata:s:s:0",
            "language=eng",
            "-metadata:s:a:0",
            "language=eng",
            "-metadata",
            f"title=Blender² Agent | {title}",
            "-movflags",
            "+faststart",
            str(ROOT / f"dist/{movie}.mp4"),
        ],
        check=True,
    )


if __name__ == "__main__":
    narrate(Path(sys.argv[1]))
