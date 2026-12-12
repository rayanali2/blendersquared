"""Render the saved Studio scene and compare its visible labels with the live mesh.

Run with bash run.sh tests/still.py. No file changes are saved into the .blend.
"""

import bpy
from pathlib import Path
import sys

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))

from studio_screen import FIELDS


def main():
    folder = ROOT / "dist"
    bpy.ops.wm.open_mainfile(filepath=str(folder / "BlenderAgent-Studio.blend"), use_scripts=False)
    scene = bpy.context.scene
    assert scene.name == "02   Studio", scene.name
    assert scene.camera and scene.camera.data.type == "ORTHO"
    obj = scene.objects["Agent Studio"]
    mod = obj.modifiers["Request • preview"]
    inputs = {
        s.name: s.identifier
        for s in mod.node_group.interface.items_tree
        if getattr(s, "in_out", None) == "INPUT"
    }
    default = mod[inputs["Request"]]
    assert mod[inputs["View"]] == 0
    assert default.strip()

    def evaluate(view):
        mod[inputs["View"]] = view
        obj.update_tag()
        return obj.evaluated_get(bpy.context.evaluated_depsgraph_get()).data

    def compare(query, intent, status, calls):
        mod[inputs["Request"]] = query
        mesh = evaluate(0)
        labels = {}
        for k, v in zip(mesh.attributes["bc_metric"].data, mesh.attributes["bc_readout"].data):
            if k.value:
                key = FIELDS[k.value - 1]
                assert labels.setdefault(key, v.value) == v.value
        print(query, labels, flush=True)
        assert set(labels) == set(FIELDS)
        assert labels["Intent"] == intent and labels["Status"] == status
        assert all(abs(v.co.x) < 8 and abs(v.co.y) < 4.5 for v in mesh.vertices)
        trace = tuple(labels[f"Call{i}"] for i in range(1, 6))
        assert trace == calls + (0,) * (5 - len(calls)), trace
        if intent:
            assert labels["Steps"] > 0
            log = evaluate(2)
            assert tuple(a.value for a in log.attributes["action"].data) == trace
            assert sum(a.value for a in log.attributes["step"].data) == labels["Steps"]
            preview = evaluate(1)
            assert len(preview.vertices) == labels["Preview V"]
            if intent in (2, 3, 5):
                parts = {p.value for p in preview.attributes["ag_part"].data}
                assert len(parts) == labels["Measure B"]
                assert labels["Measure A"] == round(mod[inputs["Clearance"]] * 1000)
            source = evaluate(3)
            assert len(source.vertices) == labels["Scope V"]
            if intent == 4:
                used = {v for poly in source.polygons for v in poly.vertices}
                counts = {}
                for poly in source.polygons:
                    for edge in poly.edge_keys:
                        counts[edge] = counts.get(edge, 0) + 1
                assert labels["Measure A"] == len(source.vertices) - len(used) > 0
                assert labels["Measure B"] == sum(count == 1 for count in counts.values()) > 0

    compare("Make a shelf", 2, 1, (1, 7, 5))
    compare("Make a channel", 5, 1, (1, 7, 8, 5))
    compare("Clean up these meshes", 4, 1, (1, 10, 4, 5))
    compare("Please sing a song", 0, 2, ())
    compare(default, 3, 1, (1, 7, 8, 9, 5))
    evaluate(0)
    scene.render.filepath = str(folder / "studio.png")
    assert "FINISHED" in bpy.ops.render.render(write_still=True)
    print("PASS Studio monitor labels, actual meshes and saved scene render")


if __name__ == "__main__":
    main()
