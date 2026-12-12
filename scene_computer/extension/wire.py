"""Short-lived GN transaction. Geometry is created and edited by the node graph."""

import bpy
from pathlib import Path
from contextlib import contextmanager
from .contract import BRIDGE
from .revision import require
from mathutils import Vector


def read(mesh, key, index=0):
    a = mesh.attributes.get(key)
    require(a is not None and index < len(a.data), "VM_FAULT", "Missing native record " + key)
    v = a.data[index]
    return list(v.vector) if a.data_type == "FLOAT_VECTOR" else v.value


def measurement(m):
    a = {
        k: read(m, "b2_" + v)
        for k, v in dict(
            vertices="V",
            edges="E",
            faces="F",
            min="Min",
            max="Max",
            islands="Islands",
            boundary="Boundary",
            branch="Branch",
            loose="loose",
            coincident="coincident",
        ).items()
    }
    low, high = Vector(a["min"]), Vector(a["max"])
    return dict(**a, dimensions=list(high - low), center=list((low + high) * 0.5))


def load():
    path = Path(__file__).with_name("bridge.blend")
    with bpy.data.libraries.load(str(path), link=False) as (src, dst):
        dst.node_groups = ["B2 • Bridge 1"]
    tree = dst.node_groups[0]
    require(tree is not None, "VM_FAULT", "Missing computer asset")
    return tree


def write_program(rom, calls):
    # Only code is uploaded. Object Info reads every geometry input in Blender.
    rom.vertices.add(len(calls))
    for key, typ in dict(
        opcode="INT", target="INT", other="INT", vector="FLOAT_VECTOR", value="FLOAT"
    ).items():
        a = rom.attributes.new(key, typ, "POINT")
        for i, c in enumerate(calls):
            if typ == "FLOAT_VECTOR":
                a.data[i].vector = c[key]
            else:
                a.data[i].value = BRIDGE[c["op"]] if key == "opcode" else c[key]
    rom.update()


class Port:
    def __init__(self, tree, scene, objects, unit, program, request):
        self.rom = bpy.data.meshes.new("Blender² • program")
        self.obj = bpy.data.objects.new("Blender² • temporary computer", self.rom)
        self.tree = tree
        write_program(self.rom, program)
        scene.collection.objects.link(self.obj)
        self.mod = self.obj.modifiers.new("Blender² • execute", "NODES")
        self.mod.node_group = tree
        for i, o in objects.items():
            self.set(f"Input {i}", o)
        self.set("Units", float(unit))
        self.set("Count", len(objects))
        self.set("Request", request)

    def set(self, key, value):
        self.mod[self.tree.interface.items_tree[key].identifier] = value

    def sample(self, view, handle=1):
        self.set("View", view)
        self.set("Handle", handle)
        self.obj.update_tag()
        dg = bpy.context.evaluated_depsgraph_get()
        ob = self.obj.evaluated_get(dg)
        return ob.data

    def trace(self):
        mesh = self.sample(1)
        keys = "pc executed bound reference cycles cpu result before after output".split()
        return [{k: read(mesh, k, i) for k in keys} for i in range(len(mesh.vertices))]


@contextmanager
def transaction(*args):
    # Import a fresh copy, never use homonymous user groups or persist scene helpers.
    data = bpy.data
    sources = (
        data.objects,
        data.meshes,
        data.node_groups,
        data.materials,
        data.curves,
        data.libraries,
    )
    existing = {p for block in sources for p in block}
    try:
        tree = load()
        port = Port(tree, *args)
    finally:
        added = [p for block in sources for p in block if p not in existing]
        if "port" not in locals() and added:
            data.batch_remove(added)
    try:
        yield port
    finally:
        if added:
            data.batch_remove(added)
