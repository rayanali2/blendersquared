# SPDX-License-Identifier: GPL-3.0-only
"""Extract and test two MolecularNodes revisions. See reports/independent.md.

Use -- --source-dir PATH to read old.blend and new.blend locally, otherwise
download the immutable sources into a disposable directory. Imports no add-ons.
"""
import argparse
from hashlib import sha256
import json
from pathlib import Path
import sys
from tempfile import TemporaryDirectory
from urllib.request import urlopen

import bpy
from mathutils import Vector

ROOT = Path(__file__).resolve().parents[1]
OUT = ROOT / "fixtures" / "independent.blend"
REPO = "https://raw.githubusercontent.com/BradyAJohnston/MolecularNodes"
ASSET = "molecularnodes/assets/MN_data_file_4.2.blend"
GROUP = "Centre on Selection"
REVISIONS = {
    "old": ("7fe5e54243a0b70b37731f6f108e7e6574127980",
            "b0fddc998abeb4a3a5da601a51807dda41d46ff5789ff0936097e17b6cf10f69"),
    "new": ("32a2ad8d09b9635530d64d45c946266f12520cda",
            "e1e33e396ae6118babcccc7cc13aa92657e1cdd6647f6b1f9240c329ea594bb4"),
}
ADAPTERS = {"old": "MN611 Before", "new": "MN611 Fixed"}
SHIFTS = {"Translated": [(3, 1, 0), (-2, 0, 1)], "Centred": [(0, 0, 0)] * 2}


def load_source(revision, path):
    commit, checksum = REVISIONS[revision]
    assert sha256(path.read_bytes()).hexdigest() == checksum, path
    print(revision, commit, checksum, flush=True)
    with bpy.data.libraries.load(str(path), link=False) as (source, target):
        assert GROUP in source.node_groups
        target.node_groups = [GROUP]
    group = target.node_groups[0]
    child = next(n.node_tree for n in group.nodes if n.type == "GROUP")
    # Rename only the IDs so the two original trees remain easy to inspect.
    for tree, title in ((group, GROUP), (child, "Centroid")):
        tree.name = f"{title} [{commit[:8]}]"
    offset = next(n for n in group.nodes if n.type == "SET_POSITION").inputs["Offset"]
    origin = offset.links[0].from_node.bl_idname
    assert origin == {"old":"GeometryNodeCaptureAttribute", "new":"ShaderNodeVectorMath"}[revision]
    print("Set Position offset supplied by", origin)
    return group


def wrapper(revision, source):
    tree = bpy.data.node_groups.new(ADAPTERS[revision], "GeometryNodeTree")
    tree.is_modifier = tree.use_fake_user = True
    tree.interface.new_socket(name="Geometry", in_out="INPUT", socket_type="NodeSocketGeometry")
    flag = tree.interface.new_socket(name="Selection", in_out="INPUT", socket_type="NodeSocketBool")
    flag.default_value = True
    tree.interface.new_socket(name="Geometry", in_out="OUTPUT", socket_type="NodeSocketGeometry")
    inp = tree.nodes.new("NodeGroupInput")
    field = tree.nodes.new("GeometryNodeInputNamedAttribute")
    field.data_type = "INT"
    field.inputs["Name"].default_value = "chain_id"
    gn = tree.nodes.new("GeometryNodeGroup")
    gn.node_tree = source
    out = tree.nodes.new("NodeGroupOutput")
    inp.location = (-450, 180)
    field.location = (-450, -20)
    gn.location = (-160, 180)
    gn.width = 210
    out.location = (150, 180)
    tree.links.new(inp.outputs["Geometry"], gn.inputs["Atoms"])
    tree.links.new(inp.outputs["Selection"], gn.inputs["Selection"])
    tree.links.new(field.outputs["Attribute"], gn.inputs["Group ID"])
    tree.links.new(gn.outputs["Atoms"], out.inputs["Geometry"])
    assert len(tree.links) == 4 and all(link.is_valid for link in tree.links)
    return tree


def create_mesh(label, shifts):
    base = [(1, 1, 1), (1, -1, -1), (-1, 1, -1), (-1, -1, 1)]
    winding = [(0, 1, 2), (0, 2, 3), (0, 3, 1), (1, 3, 2)]
    vertices = [Vector(p)*scale + Vector(delta)
                for scale, delta in zip((1, .5), shifts) for p in base]
    faces = [tuple(i+start for i in f) for start in (0, 4) for f in winding]
    mesh = bpy.data.meshes.new(label)
    mesh.from_pydata(vertices, [], faces)
    mesh.update()
    attr = mesh.attributes.new("chain_id", "INT", "POINT")
    attr.data.foreach_set("value", [1]*4+[2]*4)
    ob = bpy.data.objects.new(label, mesh)
    bpy.context.scene.collection.objects.link(ob)
    ob.modifiers.new("Nodes", "NODES").node_group = bpy.data.node_groups[ADAPTERS["old"]]
    if label == "Centred":
        ob.location.y = -5
    return ob


def verify():
    assert not bpy.data.libraries and not bpy.data.texts
    for label, shifts in SHIFTS.items():
        ob = bpy.data.objects[label]
        for revision, name in ADAPTERS.items():
            ob.modifiers["Nodes"].node_group = bpy.data.node_groups[name]
            ob.update_tag()
            mesh = ob.evaluated_get(bpy.context.evaluated_depsgraph_get()).data
            assert (len(mesh.vertices), len(mesh.edges), len(mesh.polygons)) == (8, 12, 8)
            ids = [v.value for v in mesh.attributes["chain_id"].data]
            assert ids == [1]*4+[2]*4
            centres = []
            for k, shift in enumerate(shifts, start=1):
                indices = [i for i in range(8) if ids[i] == k]
                centre = sum((mesh.vertices[i].co for i in indices), Vector())/len(indices)
                centres.append(tuple(centre))
                sign = 1 if revision == "old" else -1
                assert (centre - Vector(shift)*(1+sign)).length < 1e-5
                for i in indices:
                    expected = ob.data.vertices[i].co + sign*Vector(shift)
                    assert (mesh.vertices[i].co-expected).length < 1e-5
            print(label, revision, "local centroids", centres)
    print("PASS both revision signatures and zero-offset control")


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("--source-dir", type=Path)
    args = parser.parse_args(sys.argv[sys.argv.index("--")+1:] if "--" in sys.argv else [])
    print("Blender", bpy.app.version_string, bpy.app.build_hash.decode())
    bpy.ops.wm.read_factory_settings(use_empty=True)
    bpy.context.preferences.filepaths.save_version = 0
    signatures = []
    with TemporaryDirectory() as tmp:
        for key, (commit, _) in REVISIONS.items():
            file = ((args.source_dir or Path(tmp)) / (key+".blend")).resolve()
            if not args.source_dir:
                with urlopen(f"{REPO}/{commit}/{ASSET}", timeout=90) as response:
                    file.write_bytes(response.read())
            tree = wrapper(key, load_source(key, file))
            signatures.append([(s.identifier, s.name, s.socket_type) for s in tree.interface.items_tree])
    assert signatures[0] == signatures[1]
    print("Shared interface", signatures[0])
    for label, shifts in SHIFTS.items():
        ob = create_mesh(label, shifts)
        control = label == "Centred"
        if not control:
            bpy.context.view_layer.objects.active = ob
            ob.select_set(True)
        case = {
            "fixture":"../fixtures/independent.blend", "object":label, "modifier":"Nodes",
            **ADAPTERS, "frame":1, "tolerances":{"distance":1e-5, "bounds":1e-5},
            "samples":2048, "expected":"pass" if control else "different"
        }
        suffix = "-control" if control else ""
        path = ROOT / "cases" / f"independent{suffix}.json"
        path.write_text(json.dumps(case, indent=2) + "\n")
    bpy.ops.wm.save_as_mainfile(filepath=str(OUT), compress=True)
    bpy.ops.wm.open_mainfile(filepath=str(OUT), use_scripts=False)
    verify()


if __name__ == "__main__":
    main()
