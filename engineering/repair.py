"""Preview a small, typed patch against independent assertions before approval."""

from contextlib import contextmanager
import hashlib
import json
import math
import time

import bpy
from engineering.measurements import measure
from engineering.rules import verdict
from engineering.inspect_tool import inspect_object

from engineering.registry import PATCHES


def patch(mod, change):
    kind = change["op"]
    if kind not in PATCHES or set(change) != {"op", *PATCHES[kind]}:
        raise ValueError("Invalid patch")
    tree = mod.node_group
    if kind in ("setting", "bind"):
        port = next(
            p
            for p in tree.interface.items_tree
            if getattr(p, "in_out", None) == "INPUT"
            and p.identifier == change["socket"]
        )
        if port.identifier not in mod:
            raise ValueError("Missing modifier port")
        if kind == "bind":
            choices = {
                "NodeSocketObject": bpy.context.scene.objects,
                "NodeSocketCollection": bpy.data.collections,
                "NodeSocketMaterial": bpy.data.materials,
            }
            mod[port.identifier] = choices[port.socket_type][change["name"]]
        else:
            value = change["value"]
            if port.socket_type == "NodeSocketBool":
                if type(value) != bool:
                    raise ValueError("Expected Boolean")
            elif port.socket_type in ("NodeSocketInt", "NodeSocketFloat"):
                if (
                    type(value) not in (int, float)
                    or not port.min_value <= value <= port.max_value
                ):
                    raise ValueError("Outside socket range")
                if port.socket_type == "NodeSocketInt" and type(value) != int:
                    raise ValueError("Expected integer")
                if port.socket_type == "NodeSocketFloat":
                    value = float(value)
            else:
                raise ValueError("Unsupported control type")
            mod[port.identifier] = value
    elif kind == "connect":
        src = tree.nodes[change["from_node"]].outputs[change["from_socket"]]
        dst = tree.nodes[change["to_node"]].inputs[change["to_socket"]]
        if src.type != dst.type or dst.is_multi_input or src.node == dst.node:
            raise ValueError("Incompatible graph connection")
        tree.links.new(src, dst)
    elif kind == "offset":
        v = change["xyz_m"]
        if len(v) != 3 or any(
            type(x) not in (int, float) or not math.isfinite(x) or abs(x) > 10000
            for x in v
        ):
            raise ValueError("Invalid displacement")
        out = next(
            n for n in tree.nodes if n.type == "GROUP_OUTPUT" and n.is_active_output
        )
        port = next(p for p in out.inputs if p.type == "GEOMETRY" and p.is_linked)
        source = port.links[0].from_socket
        node = tree.nodes.new("GeometryNodeSetPosition")
        node.label = "Verified placement offset"
        node.inputs["Offset"].default_value = [
            x / bpy.context.scene.unit_settings.scale_length for x in v
        ]
        tree.links.new(source, node.inputs["Geometry"])
        tree.links.new(node.outputs[0], port)
    mod.id_data.update_tag()


def fingerprint(ob):
    record = inspect_object(ob, "live")
    record["output"] = measure(ob)
    record["matrix"] = [list(row) for row in ob.matrix_world]
    return hashlib.sha256(
        json.dumps(record, sort_keys=True, allow_nan=False).encode()
    ).hexdigest()


@contextmanager
def sandbox(ob, changes):
    if (
        not ob.modifiers
        or ob.modifiers[-1].type != "NODES"
        or not ob.modifiers[-1].node_group
    ):
        raise ValueError("Expected a final Geometry Nodes modifier")
    duplicate = ob.copy()
    group = ob.modifiers[-1].node_group.copy()
    group.use_fake_user = False
    try:
        duplicate.modifiers[-1].node_group = group
        bpy.context.scene.collection.objects.link(duplicate)
        for action in changes:
            patch(duplicate.modifiers[-1], action)
        yield duplicate
    finally:
        bpy.data.objects.remove(duplicate, do_unlink=True)
        if group.users == 0:
            bpy.data.node_groups.remove(group)


def inspect_candidate(ob, checks):
    started = time.perf_counter()
    readings = measure(ob)
    failures = [
        w.message
        for m in ob.evaluated_get(bpy.context.evaluated_depsgraph_get()).modifiers
        for w in getattr(m, "node_warnings", [])
        if w.type == "ERROR"
    ]
    results = []
    for item in checks:
        c = dict(item)
        ref = c.pop("reference", None)
        values = dict(readings)
        if ref and "geometry_hash" in readings:
            values["changed"] = int(ref != readings["geometry_hash"])
        results.append(verdict(dict(assertion=c), values))
    return dict(
        measurements=readings,
        checks=results,
        errors=failures,
        ms=round(1000 * (time.perf_counter() - started), 3),
    )


def preview(ob, changes, checks):
    if not changes or not checks:
        raise ValueError("Provide a patch and acceptance checks")
    original = fingerprint(ob)
    before = inspect_candidate(ob, checks)
    with sandbox(ob, changes) as candidate:
        after = inspect_candidate(candidate, checks)
    protected = fingerprint(ob) == original
    passed = (
        protected
        and not after["errors"]
        and any(c["status"] == "fail" for c in before["checks"])
        and all(c["status"] == "pass" for c in after["checks"])
    )
    return dict(
        schema=1,
        object=ob.name,
        original=original,
        changes=changes,
        checks=checks,
        before=before,
        after=after,
        protected=protected,
        verified=passed,
    )


def apply_verified(ob, proposal):
    if (
        not proposal["verified"]
        or proposal["object"] != ob.name
        or proposal["original"] != fingerprint(ob)
    ):
        raise ValueError("Rejected or stale preview")
    current = preview(ob, proposal["changes"], proposal["checks"])
    if (
        not current["verified"]
        or current["after"]["measurements"] != proposal["after"]["measurements"]
    ):
        raise ValueError("Preview has changed")
    mod = ob.modifiers[-1]
    old = mod.node_group
    settings = {k: mod[k] for k in mod.keys()}
    with sandbox(ob, proposal["changes"]) as candidate:
        replacement = candidate.modifiers[-1]
        try:
            mod.node_group = replacement.node_group
            for change in proposal["changes"]:
                if change["op"] in ("setting", "bind"):
                    key = change["socket"]
                    mod[key] = replacement[key]
            ob.update_tag()
            if measure(ob) != current["after"]["measurements"]:
                raise ValueError("Commit differs from preview")
        except Exception:
            mod.node_group = old
            for key, val in settings.items():
                if key in mod and isinstance(
                    val, (bpy.types.ID, int, float, bool, str, type(None))
                ):
                    mod[key] = val
            ob.update_tag()
            raise


def candidates(ob, checks, bindings):
    mod = ob.modifiers[-1]
    graph = mod.node_group
    for socket, name in bindings.items():
        yield [dict(op="bind", socket=socket, name=name)]
    readings = measure(ob)
    offset = [0.0, 0.0, 0.0]
    for check in checks:
        key = check["metric"]
        if (
            check["comparison"] == "=="
            and key in readings
            and key in {p + a for a in "xyz" for p in ("min_", "max_")}
        ):
            offset["xyz".index(key[-1])] = check["value"] - readings[key]
    if (
        any(offset)
        and not ob.parent
        and all(abs(x - 1) < 1e-6 for x in ob.scale)
        and not any(ob.rotation_euler)
    ):
        yield [dict(op="offset", xyz_m=offset)]
    for port in graph.interface.items_tree:
        if (
            getattr(port, "in_out", None) == "INPUT"
            and port.socket_type
            in ("NodeSocketInt", "NodeSocketBool", "NodeSocketFloat")
            and port.identifier in mod
            and mod[port.identifier] != port.default_value
        ):
            yield [dict(op="setting", socket=port.identifier, value=port.default_value)]
    for out in graph.nodes:
        if out.type != "GROUP_OUTPUT" or not out.is_active_output:
            continue
        for i, destination in enumerate(out.inputs):
            if destination.type != "GEOMETRY":
                continue
            for node in graph.nodes:
                for j, source in enumerate(node.outputs):
                    if (
                        source.type == "GEOMETRY"
                        and source.enabled
                        and not source.is_linked
                    ):
                        yield [
                            dict(
                                op="connect",
                                from_node=node.name,
                                from_socket=j,
                                to_node=out.name,
                                to_socket=i,
                            )
                        ]


def propose_repair(ob, checks, bindings=None):
    attempts = []
    for changes in candidates(ob, checks, bindings or {}):
        result = preview(ob, changes, checks)
        attempts.append(result)
        if result["verified"]:
            break
        if len(attempts) >= 12:
            break
    return attempts
