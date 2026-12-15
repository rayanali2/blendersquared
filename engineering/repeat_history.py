"""Compare signatures AND measured samples from three fresh stock workers per file."""

from pathlib import Path
import sys, json, subprocess, os

root = Path(__file__).resolve().parents[1]
out = Path(sys.argv[1]).resolve()
out.mkdir(parents=True, exist_ok=False)
files = sorted((root / "regression/differences").glob("*.difference.blend"))
files.extend(Path(name).resolve() for name in sys.argv[2:])
results = []
for scene in files:
    trials = []
    for n in range(3):
        destination = out / f"{scene.stem}-{n}"
        ret = subprocess.run(
            [
                sys.executable,
                str(root / "regression/gn.py"),
                "run",
                str(scene),
                "--out",
                str(destination),
            ],
            timeout=120,
            env=dict(os.environ, BLENDER=os.environ["B5"]),
        )
        if ret.returncode != 2:
            raise RuntimeError(
                f"{scene.name} expected a difference, got {ret.returncode}"
            )
        (row,) = json.loads((destination / "summary.json").read_text())
        if row["status"] != "different" or row["build"] != "6dba84d904e6":
            raise RuntimeError("Unexpected verdict or Blender build")
        trials.append([row["signature"], row["metrics"]])
    if trials[1:] != trials[:2]:
        raise RuntimeError(f"Inconsistent evidence for {scene.name}")
    results.append(
        dict(
            file=scene.name,
            attempts=len(trials),
            signature=trials[0][0],
            metrics=trials[0][1],
        )
    )
    print("REPLAY PASS", scene.name, flush=True)
if len(results) < 3:
    raise RuntimeError("Missing shipped cases")
(out / "results.json").write_text(json.dumps(results, indent=2))
