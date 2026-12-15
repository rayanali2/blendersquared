"""Run a suite with a clean, offline Blender. 0 pass, 2 regression, 3 errors."""

import argparse, json, os, subprocess, tempfile
from pathlib import Path


def run(scene, suite, out, blender):
    out.mkdir(parents=True, exist_ok=False)
    try:
        with tempfile.TemporaryDirectory() as tmp:
            raw = Path(tmp) / "report.json"
            command = [
                blender,
                "-b",
                "--factory-startup",
                "--offline-mode",
                "-Y",
                str(scene.resolve()),
                "--python-exit-code",
                "1",
                "-P",
                str(Path(__file__).with_name("replay.py").resolve()),
                "--",
                str(suite.resolve()),
                str(raw),
            ]
            subprocess.run(
                command,
                check=True,
                timeout=120,
                env=dict(os.environ, BLENDER_USER_RESOURCES=tmp),
            )
            report = json.loads(raw.read_text())
    except (OSError, ValueError, subprocess.SubprocessError) as exc:
        report = dict(schema=1, results=[dict(status="inconclusive", reason=str(exc))])
    rows = report["results"]
    code = (
        3
        if any(r["status"] not in ("pass", "fail") for r in rows)
        else 2 if any(r["status"] == "fail" for r in rows) else 0
    )
    report["exit"] = code
    (out / "report.json").write_text(json.dumps(report, indent=2))
    lines = [
        "# Geometry checks",
        "",
        f"Source revision `{report.get('revision','unknown')}`",
        "",
    ]
    for row in rows:
        test = row.get("expected", {})
        lines.append(
            f"- **{row['status']}** {row.get('object','')} {row.get('metric','')} {test.get('comparison','')} {test.get('value','')}  {row.get('reason','measured '+str(row.get('observed')))}"
        )
    summary = "\n".join(lines) + "\n"
    print(summary)
    (out / "summary.md").write_text(summary)
    return code


if __name__ == "__main__":
    parser = argparse.ArgumentParser()
    for key in ("scene", "suite", "out"):
        parser.add_argument(key, type=Path)
    parser.add_argument("--blender", default=os.getenv("BLENDER", "blender"))
    try:
        raise SystemExit(run(**vars(parser.parse_args())))
    except OSError as exc:
        print(exc)
        raise SystemExit(3)
