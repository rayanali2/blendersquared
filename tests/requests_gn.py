"""Run with ./run.sh tests/requests_gn.py. Exercise a live modifier, then save and reopen."""

from collections import Counter
from pathlib import Path
from statistics import median
import sys
import tempfile
from time import perf_counter

import bpy

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))
from cpu import G
import requests_gn

# Fixed, independently authored examples. The tests do not import grammar rules.
VALID = {
    2: [
        "Build a shelf under the selection",
        "Add a shelf",
        "PLEASE FIT A SHELF!",
        "Can you generate a shelf for my meshes?",
        "Make a fitted shelf beneath these selected objects.",
        "Would you please construct a shelf below my selected assets?",
        "Could you please build a fitted shelf below the selected objects please?",
        " create    the\rsHeLf\nfor the items\t . ",
        "Model shelf for selection",
        "make shelf".rjust(96),
    ],
    3: [
        "Fit a tray around these objects",
        "fit a tray",
        "Could you create a tray around the selection?",
        "Build the fitted tray for my assets.",
        "Please model a tray for selected meshes",
        "MAKE\n\tA   TRaY around THE selected models  ! ",
        "Add a tray for objects please",
        "Generate fitted tray around selection.",
    ],
    4: [
        "Clean up these meshes",
        "Prepare assets for handoff",
        "Clean the selection.",
        "Tidy my objects",
        "CAN YOU PREP THESE OBJECTS FOR HANDOFF?",
        "Clean selected meshes for handoff",
        "Would you tidy up the selected assets please?",
        "Please cleanup selection",
        "Clean up these selected items",
        "prepare my models for handoff please",
        "Could you please clean up the selected objects for handoff?",
        "CLEANUP\n\r\t  OBJECTS ",
    ],
    5: [
        "Make a channel",
        "Build a channel for my objects",
        "fit the channel around these meshes",
        "Please model a channel",
        "Generate a fitted channel around the selection!",
        "CAN YOU CREATE A CHANNEL?",
        "Construct channel for these assets",
    ],
}
INVALID = {
    1: ["", " ", "\r\n  \t", ".", " ?  "],
    2: [
        "make shelf".ljust(97),
        "Make a tray" + " " * 4000,
        "Could you please build a fitted shelf below the selected objects please please?",
        "make " * 12 + "tray",
    ],
    3: [
        "Do not build a tray",
        "Don't fit a shelf",
        "Never clean these meshes",
        "make a channel but not a tray",
        "clean no objects",
        "not a shelf",
        "Build a tray or shelf",
        "Fit a shelf and a tray",
        "shelf/tray",
        "Make a channel, then delete the source",
        "make a tray; clean objects",
        "Add a shelf for Suzanne",
        "Clean up Cube.001",
        "fit a tray around Bob",
        "Clean these meshes except Lamp",
        "Make a tray under my laptop",
        "build a shelf for the unavailable objects",
        "fit a tray around selected Camera",
        "Build a tray for both",
        "clean the whole scene",
        "remove duplicates",
        "Delete all meshes",
        "duplicate the channel",
        "make a bracket",
        "make a shelf 2mm",
        "Add a red tray",
        "Build a tray with 0.2 clearance",
        "prepare for export",
        "mAkE.a.tray",
        "make a tray!!",
        "Make a tray? no",
        "maKe a shélf",
        "Make a trаy",  # Cyrillic small a
        "clean\u200bup selection",
        "Make a tray\nDROP TABLE",
        "unmake a shelf",
        "make a shelfish",
    ],
    4: [
        "Build",
        "Make a",
        "shelf",
        "tray",
        "selection",
        "Build a tray shelf",
        "Build a shelf under",
        "Build a shelf around the selection",
        "Make a tray below these objects",
        "Make a channel under these assets",
        "Build a tray around these",
        "clean the",
        "prepare the meshes",
        "prep for handoff",
        "prepare handoff",
        "tidy up",
        "clean up for handoff",
        "prepare selected for handoff",
        "the tray make",
        "make a clean tray",
        "please please make a tray",
        "build build a shelf",
        "build a shelf fit a tray",
        "make a channel for the tray",
        "clean these selection",
        "clean these objects for shelf",
        "make a tray for these selected",
        "fit a shelf for these meshes clean these meshes",
        "can make a shelf",
        "clean the selection please please",
        "make a tray for the selected objects for handoff",
    ],
}


def examples():
    for intent, commands in VALID.items():
        for text in commands:
            yield text, intent, 0
    for reason, commands in INVALID.items():
        for text in commands:
            yield text, 0, reason
    # Additional cross-products, beyond the fixed corpus. Exercise every
    # construction verb with valid and contradictory fit relationships.
    for verb in ("add", "make", "build", "construct", "fit", "create", "model", "generate"):
        for shape, intent, relation, conflict in (
            ("shelf", 2, "below", "around"),
            ("tray", 3, "around", "under"),
            ("channel", 5, "around", "beneath"),
        ):
            prefix = f"Would you {verb} a fitted {shape}"
            yield f"{prefix} {relation} these selected objects?", intent, 0
            yield f"{prefix} {conflict} these selected objects?", 0, 4
            yield f"{prefix} {relation} Alice?", 0, 3


def fixture():
    parser = requests_gn.build()
    g = G("Test request parser", dict(Request="STRING"), dict(Geometry="GEOMETRY"))
    result = g.call(parser, dict(Request=g.i["Request"])).outputs
    mesh = g.line(1)
    for key in ("Intent", "Reason"):
        mesh = g.store(mesh, key, result[key])
    host = bpy.data.objects.new("Request host", bpy.data.meshes.new("Request host"))
    bpy.context.scene.collection.objects.link(host)
    host.modifiers.new("Command", "NODES").node_group = g.finish(dict(Geometry=mesh))


def run(corpus, label):
    host = bpy.data.objects["Request host"]
    mod = host.modifiers["Command"]
    identifier = mod.node_group.interface.items_tree["Request"].identifier
    times = []
    counts = Counter()
    deps = bpy.context.evaluated_depsgraph_get()
    for text, intent, reason in corpus:
        mod[identifier] = text
        assert mod[identifier] == text
        host.update_tag()
        t = perf_counter()
        deps.update()
        mesh = host.evaluated_get(deps).data
        actual = tuple(mesh.attributes[key].data[0].value for key in ("Intent", "Reason"))
        times.append((perf_counter() - t) * 1000)
        assert actual == (intent, reason), (text, actual, intent, reason)
        counts[(intent, reason)] += 1
    print(label, "PASS", len(times), "modifier edits. Intent/Reason counts", sorted(counts.items()))
    print(
        "Dependency update and readback, median %.3f ms, max %.3f ms" % (median(times), max(times))
    )


def main():
    print("Blender", bpy.app.version_string, bpy.app.build_hash.decode())
    assert (
        not bpy.app.online_access and not bpy.context.preferences.filepaths.use_scripts_auto_execute
    )
    fixture()
    print(
        "Native node count by group",
        {g.name: len(g.nodes) for g in bpy.data.node_groups if g.name.startswith("AG ")},
    )
    corpus = list(examples())
    assert len({q for q, _, _ in corpus}) == len(corpus)
    print(
        sum(intent != 0 for _, intent, _ in corpus),
        "supported and",
        sum(intent == 0 for _, intent, _ in corpus),
        "unsupported commands",
    )
    run(corpus, "Fresh")
    with tempfile.TemporaryDirectory(prefix="request-test-") as folder:
        path = str(Path(folder) / "test.blend")
        bpy.ops.wm.save_as_mainfile(filepath=path, compress=True)
        bpy.ops.wm.open_mainfile(filepath=path, load_ui=False, use_scripts=False)
        run(reversed(corpus), "Reopened in reverse order")
    print("PASS native AG Request modifier corpus")


if __name__ == "__main__":
    main()
