"""Attach the demo's optional English subtitles and recorded synthetic narration."""

from pathlib import Path
import subprocess
import sys

ROOT = Path(__file__).resolve().parents[1]


def narrate(silent):
    subprocess.run(
        [
            "ffmpeg",
            "-loglevel",
            "error",
            "-y",
            "-i",
            str(silent),
            "-i",
            str(ROOT / "media/narration.m4a"),
            "-i",
            str(ROOT / "media/en.srt"),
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
            "title=Blender² Computer 02 | A transformer in Geometry Nodes",
            "-movflags",
            "+faststart",
            str(ROOT / "dist/demo.mp4"),
        ],
        check=True,
    )


if __name__ == "__main__":
    narrate(Path(sys.argv[1]))
