"""Small fail-fast Geometry Nodes builder. All math here creates links."""

from pathlib import Path
import json
import bpy
from functools import cached_property

ROOT = Path(__file__).resolve().parents[1]
CFG = json.loads((ROOT / "config/defaults.json").read_text())
TYPES = dict(
    OBJECT="Object",
    GEOMETRY="Geometry",
    FLOAT="Float",
    INT="Int",
    BOOLEAN="Bool",
    VECTOR="Vector",
    FLOAT_VECTOR="Vector",
    MATERIAL="Material",
    STRING="String",
    MATRIX="Matrix",
    ROTATION="Rotation",
    RGBA="Color",
)


def enabled(sockets, key):
    if isinstance(key, int):
        s = sockets[key]
        assert s.enabled, (s.node.name, key, s.name)
        return s
    return next(s for s in sockets if s.enabled and (s.name == key or s.identifier == key))


class Graph:
    def __init__(self, name, inputs, outputs):
        self.tree = t = bpy.data.node_groups.new(name, "GeometryNodeTree")
        assert t.name == name, name
        t.use_fake_user = True
        for side, fields in [("INPUT", inputs), ("OUTPUT", outputs)]:
            for key, typ in fields.items():
                t.interface.new_socket(name=key, in_out=side, socket_type="NodeSocket" + TYPES[typ])
        self.i = self.node("NodeGroupInput").outputs
        self.out = self.node("NodeGroupOutput")

    def set(self, n, inputs):
        for key, value in inputs.items():
            try:
                s = enabled(n.inputs, key)
                if isinstance(value, bpy.types.NodeSocket):
                    assert value.enabled and value.is_output
                    link = self.tree.links.new(value, s)
                    assert link.is_valid
                else:
                    s.default_value = value
            except Exception as e:
                raise ValueError((self.tree.name, n.name, key, value)) from e
        return n

    def node(self, bl_idname, inputs=None, label="", **props):
        n = self.tree.nodes.new(bl_idname)
        for k, v in props.items():
            setattr(n, k, v)
        n.label = label
        return self.set(n, inputs or {})

    def call(self, group_or_name, inputs=None):
        t = bpy.data.node_groups[group_or_name] if isinstance(group_or_name, str) else group_or_name
        return self.node("GeometryNodeGroup", inputs, node_tree=t)

    def finish(self, outputs):
        self.set(self.out, outputs)
        deps = {n: [] for n in self.tree.nodes}
        for link in self.tree.links:
            assert link.is_valid, (self.tree.name, link.from_node.name, link.to_node.name)
            deps[link.to_node].append(link.from_node)
        levels = {}

        def visit(n):
            if n not in levels:
                levels[n] = 1 + max((visit(d) for d in deps[n]), default=-1)
            return levels[n]

        # Work back from the output so each comparison/constant stays near
        # its first consumer. Balance the columns about the editor origin.
        width = visit(self.out)
        uses = {n: [] for n in deps}
        for node, parents in deps.items():
            for parent in parents:
                uses[parent].append(node)
        rank = {}
        for n in sorted(deps, key=visit, reverse=True):
            last = min((rank[q] - 1 for q in uses[n]), default=levels[n])
            rank[n] = 0 if n.type == "GROUP_INPUT" else last
        columns = {}
        for n in deps:
            columns.setdefault(rank[n], []).append(n)
        for col in sorted(columns, reverse=True):
            nodes = columns[col]

            def order(n):
                return min((-q.location.y for q in uses[n] if rank[q] == col + 1), default=0.0)

            nodes.sort(key=order)
            heights = [182 + 25 * sum(s.enabled for s in [*n.inputs, *n.outputs]) for n in nodes]
            y = sum(heights) / 2 - 38
            for n, h in zip(nodes, heights):
                n.width = 195
                n.location = ((col - width / 2) * 273 - 97, y)
                y -= h
                n.select = False
        return self.tree

    @cached_property
    def pos(self):
        return self.node("GeometryNodeInputPosition").outputs[0]

    @cached_property
    def index(self):
        return self.node("GeometryNodeInputIndex").outputs[0]

    def math(self, op, *args):
        return self.node("ShaderNodeMath", dict(enumerate(args)), operation=op).outputs[0]

    def vec(self, op, *args):
        ins = dict(enumerate(args))
        if op == "SCALE":
            ins["Scale"] = ins.pop(1)
        n = self.node("ShaderNodeVectorMath", ins, operation=op)
        return next(s for s in n.outputs if s.enabled)

    def xyz(self, x, y, z):
        return self.node("ShaderNodeCombineXYZ", {0: x, 1: y, 2: z}).outputs[0]

    def cmp(self, op, a, b, typ="INT"):
        return self.node(
            "FunctionNodeCompare", {"A": a, "B": b}, data_type=typ, operation=op
        ).outputs[0]

    def bool(self, op, *args):
        return self.node("FunctionNodeBooleanMath", dict(enumerate(args)), operation=op).outputs[0]

    def switch(self, typ, condition, false, true):
        return self.node(
            "GeometryNodeSwitch", {0: condition, 1: false, 2: true}, input_type=typ
        ).outputs[0]

    def attr(self, name, typ="INT"):
        return self.node(
            "GeometryNodeInputNamedAttribute", {"Name": name}, name, data_type=typ
        ).outputs[0]

    def store(self, geo, name, value, typ="INT", domain="POINT", selection=True):
        return self.node(
            "GeometryNodeStoreNamedAttribute",
            {"Geometry": geo, "Name": name, "Value": value, "Selection": selection},
            name,
            data_type=typ,
            domain=domain,
        ).outputs[0]

    def sample(self, geo, value, index=0, typ="INT", domain="POINT"):
        return self.node(
            "GeometryNodeSampleIndex",
            {"Geometry": geo, "Value": value, "Index": index},
            data_type=typ,
            domain=domain,
        ).outputs[0]

    def join(self, *geos):
        n = self.node("GeometryNodeJoinGeometry")
        for geo in geos:
            self.set(n, {0: geo})
        return n.outputs[0]
