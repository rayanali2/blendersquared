# SPDX-License-Identifier: GPL-3.0-or-later
"""Rebuild and verify the single cyclic curve regression (Blender #158103).

Run on stock Blender 5.3.1 in background with --disable-autoexec.
With -- --source-dir PATH, read pinned old.blend and new.blend locally.
The embedded Blender Essentials Array assets are CC0.
"""
import argparse
from hashlib import sha256
import json
from math import cos, pi, sin, sqrt
from pathlib import Path
import sys
from tempfile import TemporaryDirectory
from urllib.request import urlopen

import bpy
from mathutils import Vector

ROOT = Path(__file__).resolve().parents[1]
OUT = ROOT / "fixtures" / "third.blend"
API = "https://projects.blender.org/api/v1/repos/blender/blender-assets"
ASSET = "work/bundled/nodes/geometry_nodes_essentials.blend"
REVISIONS = {
    "old": ("5fd9e49e446cc79e63700bfc69509f0f1a0c8317",
            "cbc6548b13c5dd140820c606ed8d8c89ea10bea2764b232744157792c797e80c", 866397),
    "new": ("03934af3b06d68016917e0cfdac343fa6e8fdaba",
            "ac31feb95c864e62a6f82d84487a12a84464e33770f7aceb3de2224f015b4da2", 855273),
}
GROUPS = {k: "Array " + v[0][:8] for k, v in REVISIONS.items()}
OBJECTS = {"Cyclic": False, "Per Curve": True}


def append_tree(key, source, download):
    commit, digest, size = REVISIONS[key]
    if download:
        with urlopen(f"{API}/raw/{ASSET}?ref={commit}", timeout=60) as pointer:
            lines = pointer.read(1024).decode().splitlines()
            assert f"oid sha256:{digest}" in lines and f"size {size}" in lines
        with urlopen(f"{API}/media/{ASSET}?ref={commit}", timeout=90) as content:
            source.write_bytes(content.read(size+1))
    if source.stat().st_size != size or sha256(source.read_bytes()).hexdigest() != digest:
        raise ValueError(f"Source does not match pinned Git LFS object: {source}")
    with bpy.data.libraries.load(str(source), link=False) as (data, target):
        assert "Array" in data.node_groups
        target.node_groups = ["Array"]
    tree = target.node_groups[0]
    assert tree.asset_data.license == "CC0 - Public Domain" and tree.is_modifier
    tree.name = GROUPS[key]
    tree.use_fake_user = True
    print(key, commit, digest, size, tree.asset_data.license,
          len(tree.nodes), "nodes", len(tree.links), "links", flush=True)
    return [(s.in_out, s.identifier, s.socket_type, s.name)
            for s in tree.interface.items_tree if s.item_type == "SOCKET"]


def fixture(label, per_curve):
    # Offset the passing pair together, leaving all input coordinates identical.
    origin = (0, -8 if per_curve else 0, 0)
    curve = bpy.data.curves.new("Octagon " + label, type="CURVE")
    curve.dimensions = "3D"
    spline = curve.splines.new("POLY")
    spline.points.add(7)
    spline.use_cyclic_u = True
    for i, p in enumerate(spline.points):
        t = pi*i/4
        p.co = (3*cos(t), 3*sin(t), 0, 1)
    guide = bpy.data.objects.new(curve.name, curve)
    bpy.context.collection.objects.link(guide)
    guide.location = origin
    bpy.ops.mesh.primitive_cube_add(size=.5, location=origin)
    obj = bpy.context.active_object
    obj.name = label
    modifier = obj.modifiers.new("Nodes", "NODES")
    modifier.node_group = bpy.data.node_groups[GROUPS["old"]]
    inputs = modifier.properties.inputs
    inputs.Socket_2.value = "Curve"
    inputs.Socket_5.value = 4
    inputs.Socket_27.value = guide
    inputs.Socket_12.value = False  # Leave all cubes axis-aligned.
    inputs.Socket_38.value = True   # Realize the four instances.
    inputs.Socket_35.value = per_curve
    obj.update_tag()


def centres(mesh):
    """Find centers from connectivity, independent of the output vertex order."""
    adjacent = {v.index: set() for v in mesh.vertices}
    for e in mesh.edges:
        a, b = e.vertices
        adjacent[a].add(b)
        adjacent[b].add(a)
    remaining = set(adjacent)
    result = []
    while remaining:
        todo = [min(remaining)]
        island = set()
        while todo:
            i = todo.pop()
            if i not in island:
                island.add(i)
                todo.extend(adjacent[i]-island)
        remaining -= island
        assert len(island) == 8
        center = sum((mesh.vertices[i].co for i in island), Vector()) / 8
        assert all(abs(abs(d)-.25) < 1e-5
                   for i in island for d in mesh.vertices[i].co-center)
        result.append(center)
    return result


def verify():
    assert not bpy.data.libraries and not bpy.data.texts
    fixed = [(3,0,0), (0,3,0), (-3,0,0), (0,-3,0)]
    d = sqrt(2)
    repeated = [(3,0,0), (-d,1+d,0), (-d,-1-d,0), (3,0,0)]
    for label, per_curve in OBJECTS.items():
        obj = bpy.data.objects[label]
        mod = obj.modifiers["Nodes"]
        for key, name in GROUPS.items():
            mod.node_group = bpy.data.node_groups[name]
            obj.update_tag()
            mesh = obj.evaluated_get(bpy.context.evaluated_depsgraph_get()).data
            i = mod.properties.inputs
            assert i.Socket_2.value == "Curve" and i.Socket_5.value == 4
            assert i.Socket_27.value == bpy.data.objects["Octagon "+label]
            assert i.Socket_35.value == per_curve and not i.Socket_12.value and i.Socket_38.value
            counts = (len(mesh.vertices), len(mesh.edges), len(mesh.polygons))
            assert counts == (32,48,24)
            centers = centres(mesh)
            expected = list(repeated if not per_curve and key == "old" else fixed)
            for point in centers:
                nearest = min(expected, key=lambda p:(Vector(p)-point).length)
                assert (Vector(nearest)-point).length < 1e-5, centers
                expected.remove(nearest)
            assert not expected
            print(label, key, "V/E/F", counts, "local centers",
                  [tuple(round(v,6) for v in c) for c in centers])
    print("PASS single cyclic curve regression and Per Curve control after save/reopen")


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("--source-dir", type=Path)
    args = parser.parse_args(sys.argv[sys.argv.index("--")+1:] if "--" in sys.argv else [])
    print("Blender", bpy.app.version_string, bpy.app.build_hash.decode())
    assert bpy.app.background and bpy.app.version == (5,3,1)
    bpy.ops.wm.read_factory_settings(use_empty=True)
    bpy.context.preferences.filepaths.save_version = 0
    with TemporaryDirectory() as temp:
        source = (args.source_dir or Path(temp)).resolve()
        signatures = [append_tree(k, source / (k+".blend"), args.source_dir is None)
                      for k in REVISIONS]
    assert signatures[0] == signatures[1]
    print("Identical interface,", len(signatures[0]), "sockets", flush=True)
    for label, control in reversed(list(OBJECTS.items())):
        fixture(label, control)
    OUT.parent.mkdir(parents=True, exist_ok=True)
    bpy.ops.wm.save_as_mainfile(filepath=str(OUT), compress=True)
    bpy.ops.wm.open_mainfile(filepath=str(OUT), use_scripts=False)
    verify()
    for label, control in OBJECTS.items():
        case = {
            "fixture": "../fixtures/third.blend", "object": label, "modifier": "Nodes",
            **GROUPS, "frame": 1, "tolerances": {"distance": 1e-5, "bounds": 1e-5},
            "samples": 2048, "expected": "pass" if control else "different",
        }
        path = ROOT / "cases" / ("third-control.json" if control else "third.json")
        path.parent.mkdir(parents=True, exist_ok=True)
        path.write_text(json.dumps(case, indent=2)+"\n")


if __name__ == "__main__":
    main()
