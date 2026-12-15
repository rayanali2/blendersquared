"""Set CHECKOUT, BLENDER, CORPUS, OUT_DIR then python3 score.py.

CORPUS_SHA256 is required to opt in to any corpus other than frozen blind v2.
Each run requires an unused output directory. JSON evidence and logs stay local.
"""

import hashlib
import itertools
import json
import math
import os
from pathlib import Path
import subprocess
import sys
import time

source = Path(__file__).resolve()
repo = Path(os.environ["CHECKOUT"]).resolve()
corpus_path = Path(
    os.environ.get("CORPUS", source.with_name("blind-v2.json"))
).resolve()
output = Path(os.environ["OUT_DIR"]).resolve()
digest = hashlib.sha256(corpus_path.read_bytes()).hexdigest()
expected_digest = os.environ.get(
    "CORPUS_SHA256", "558552c2b5682c4191c308e5e2cae1b6d1ea1f4409e88ee2569c35092d76ca3d"
)
if digest != expected_digest:
    raise ValueError("Frozen corpus digest mismatch")
cases = json.loads(corpus_path.read_text())
sys.path.insert(0, str(repo))
from engineering import rules


def save(name, data):
    target = output / name
    staging = target.with_suffix(".tmp")
    staging.write_text(json.dumps(data, indent=2) + "\n")
    staging.replace(target)


def blender_worker(index):
    import bpy
    from engineering.measurements import measure

    assert bpy.app.version == (4, 5, 17)
    assert (
        not bpy.app.online_access
        and not bpy.context.preferences.filepaths.use_scripts_auto_execute
    )
    start = time.monotonic()
    rows = []
    for item in cases["mutations"]:
        for key in ("control", "mutant"):
            verts, faces = [], []
            for box in item[key]:
                n = len(verts)
                for signs in itertools.product((-1, 1), repeat=3):
                    verts.append(
                        tuple(
                            c + s * d / 2
                            for c, s, d in zip(box["center"], signs, box["size"])
                        )
                    )
                faces.extend(
                    [
                        [n + i for i in f]
                        for f in [
                            (0, 1, 3, 2),
                            (4, 6, 7, 5),
                            (0, 4, 5, 1),
                            (2, 3, 7, 6),
                            (0, 2, 6, 4),
                            (1, 5, 7, 3),
                        ]
                    ]
                )
            mesh = bpy.data.meshes.new(item["id"] + key)
            mesh.from_pydata(verts, [], faces)
            mesh.update()
            ob = bpy.data.objects.new(mesh.name, mesh)
            bpy.context.scene.collection.objects.link(ob)
            bpy.context.view_layer.update()
            reading = measure(ob)
            result = rules.verdict(dict(assertion=item["assertion"]), reading)
            rows.append(
                dict(
                    id=item["id"],
                    role=key,
                    expected=item["expected"][key],
                    result=result,
                    readings=reading,
                )
            )
    save(
        f"run{index}.json",
        dict(
            version=bpy.app.version_string,
            build=bpy.app.build_hash.decode(),
            elapsed=time.monotonic() - start,
            rows=rows,
        ),
    )


def signatures():
    return {
        name: hashlib.sha256(
            (repo / "engineering" / (name + ".py")).read_bytes()
        ).hexdigest()
        for name in ("rules", "measurements", "inspect_tool")
    }


def run_model():
    rows = []
    for item in cases["requests"]:
        start = time.monotonic()
        try:
            got = rules.interpret(
                item["request"], port=int(os.environ.get("MODEL_PORT", "18097"))
            )
            valid = "metric" in got and rules.validate(got) == got
        except Exception as exc:
            got = dict(error=repr(exc))
            valid = False
        expected = item["expected"]
        match = valid and all(
            (
                got[k] == v
                if isinstance(v, str)
                else math.isclose(got[k], v, rel_tol=0, abs_tol=1e-10)
            )
            for k, v in expected.items()
        )
        row = dict(
            id=item["id"],
            got=got,
            valid=valid,
            strict=match,
            elapsed=time.monotonic() - start,
        )
        rows.append(row)
        print(
            item["id"],
            "correct" if match else "wrong" if valid else "unresolved",
            flush=True,
        )
        save("model.json", rows)
    return rows


def boundary_records(want, got):
    # Probe independent metric values in addition to actual Blender fixtures.
    # Only abstract counterexamples are claimed for these synthetic records.
    keys = sorted({want["metric"], got["metric"]})
    cuts = {0, 1, 2, 3}
    for test in (want, got):
        for multiplier in (-1, 0, 1):
            threshold = test["value"] + multiplier * test["tolerance"]
            cuts.update([threshold, math.floor(threshold), math.ceil(threshold)])
    samples = sorted(cuts)
    cuts.update((a + b) / 2 for a, b in zip(samples, samples[1:]))
    cuts.update(v + step for v in samples for step in (-1, 1))

    def domain(key):
        if key in ("empty", "changed"):
            return [0, 1]
        if key in rules.COUNTS:
            return sorted(int(v) for v in cuts if v >= 0 and float(v).is_integer())
        return sorted(
            v
            for v in cuts
            if v >= 0
            or key.startswith(("min_", "max_"))
            and key != "min_center_distance"
        )

    for values in itertools.product(*(domain(k) for k in keys)):
        record = dict(zip(keys, values))
        if (
            "empty" in record
            and "vertices" in record
            and record["empty"] != int(record["vertices"] == 0)
        ):
            continue
        yield record


def oracle(test, reading):
    x = reading[test["metric"]]
    lo = test["value"] - test["tolerance"]
    hi = test["value"] + test["tolerance"]
    return {"==": lo <= x <= hi, ">=": x >= lo, "<=": x <= hi}[test["comparison"]]


def audit_predictions(rows, fixtures):
    checks = []
    for item, model in zip(cases["requests"], rows):
        if not model["valid"]:
            continue
        want, got = item["expected"], model["got"]
        record = dict(id=item["id"], false_green=None, false_alarm=None)
        actual = ((f'{r["id"]}/{r["role"]}', r["readings"]) for r in fixtures)
        abstract = (("synthetic", r) for r in boundary_records(want, got))
        for label, reading in itertools.chain(actual, abstract):
            if not {want["metric"], got["metric"]} <= reading.keys():
                continue
            expected = oracle(want, reading)
            status = rules.verdict(dict(assertion=got), reading)["status"]
            if status == "inconclusive" or (status == "pass") == expected:
                continue
            category = "false_alarm" if expected else "false_green"
            if record[category] is None:
                record[category] = dict(
                    source=label,
                    readings={k: reading[k] for k in (want["metric"], got["metric"])},
                )
            if record["false_alarm"] and record["false_green"]:
                break
        checks.append(record)
    return checks


def run():
    output.mkdir(parents=True, exist_ok=True)
    if any(output.iterdir()):
        raise ValueError("Choose an empty OUT_DIR")
    started = time.monotonic()
    head = subprocess.run(
        ["git", "-C", str(repo), "rev-parse", "HEAD"], capture_output=True, text=True
    ).stdout.strip()
    before = signatures()
    runs = []
    for index in range(3):
        argv = [
            os.environ["BLENDER"],
            "-b",
            "--factory-startup",
            "--offline-mode",
            "-Y",
            "--python-exit-code",
            "1",
            "-P",
            str(source),
            "--",
            str(index),
        ]
        with (output / f"run{index}.log").open("w") as log:
            subprocess.run(
                argv, stdout=log, stderr=subprocess.STDOUT, check=True, timeout=90
            )
        runs.append(json.loads((output / f"run{index}.json").read_text()))
    rows = run_model()
    checks = audit_predictions(rows, runs[0]["rows"])
    save("semantic.json", checks)
    summary = dict(
        head=head,
        corpus_sha256=digest,
        before=before,
        after=signatures(),
        elapsed=time.monotonic() - started,
        queries=len(rows),
        valid=sum(r["valid"] for r in rows),
        strict=sum(r["strict"] for r in rows),
        false_green=[r["id"] for r in checks if r["false_green"]],
        false_green_on_real_mesh=[
            r["id"]
            for r in checks
            if r["false_green"] and r["false_green"]["source"] != "synthetic"
        ],
        identical_runs=all(r["rows"] == runs[0]["rows"] for r in runs),
        bad_geometry=[
            r
            for run in runs
            for r in run["rows"]
            if r["expected"] != r["result"]["status"]
        ],
    )
    save("summary.json", summary)
    print(summary)
    if (
        len(cases["mutations"]) < 10
        or summary["queries"] < 20
        or summary["strict"] * 5 < 4 * summary["queries"]
        or summary["before"] != summary["after"]
        or summary["false_green"]
        or not summary["identical_runs"]
        or summary["bad_geometry"]
    ):
        raise SystemExit(2)


if __name__ == "__main__":
    if "--" in sys.argv:
        blender_worker(int(sys.argv[-1]))
    else:
        run()
