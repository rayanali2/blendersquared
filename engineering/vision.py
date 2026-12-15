"""Contrast axis projections against image-only decisions and human visual labels."""
import json
import subprocess
import sys
from pathlib import Path

folder, model, cli = map(Path, sys.argv[1:])
data = json.loads((folder / "observation.json").read_text())
lo, hi = data["objects"][0]["output"]["bounds"]
dimensions = [b-a for a,b in zip(lo, hi)]
rows = []
labels = json.loads((folder / "labels.json").read_text())
for view, (x,y) in {"FRONT":(0,2), "TOP":(0,1), "RIGHT":(1,2)}.items():
    image = folder / data["images"][view]
    structured = "horizontal" if dimensions[x] > dimensions[y] else "vertical"
    for field, prompt, choices in [
        ("orientation","Is the central panel horizontal or vertical? Does it show readable lettering? Answer briefly.", ["horizontal","vertical"]),
        ("readable","Can you read any words in this image? Answer yes or no.", ["yes","no"]),
    ]:
        response = subprocess.run([str(cli), "-m", str(model/"SmolVLM-500M-Instruct-Q8_0.gguf"),
            "--mmproj", str(model/"mmproj-SmolVLM-500M-Instruct-Q8_0.gguf"),
            "--image", str(image), "--temp","0","-n","35","-p",prompt],
            capture_output=True, text=True, timeout=120, check=True)
        raw = response.stdout.strip()
        prediction = next((s for s in choices if raw.lower().startswith(s)), "unknown")
        rows.append(dict(view=view, question=field, prompt=prompt, response=raw,
                         visual=prediction, measured=structured if field=="orientation" else "unknown",
                         expected=labels[view][field]))
        print(view, field, prediction, flush=True)
(folder/"vision.json").write_text(json.dumps(dict(schema=1, revision=data["revision"], rows=rows), indent=2))
