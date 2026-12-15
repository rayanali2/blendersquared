"""Read evaluated Blender data. The stable key scopes an object to one file revision."""
import hashlib
import json
from pathlib import Path
import bpy
from tool_maker.author import measure


def value(item):
    if isinstance(item, bpy.types.ID):
        return {"name": item.name_full, "type": item.bl_rna.identifier}
    if item is None or isinstance(item, (str, int, bool, float)):
        return item
    return [value(x) for x in item]


def graph(group, graphs, references):
    if group.name_full in graphs:
        return
    nodes = []
    links = [[link.from_node.name, link.from_socket.identifier,
              link.to_node.name, link.to_socket.identifier] for link in group.links]
    graphs[group.name_full] = dict(nodes=nodes, links=links)
    for node in group.nodes:
        record = dict(name=node.name, operation=node.bl_idname, muted=node.mute)
        if getattr(node, "node_tree", None):
            record["group"] = node.node_tree.name_full
            graph(node.node_tree, graphs, references)
        for prop in ("image", "texture", "font"):
            resource = getattr(node, prop, None)
            if isinstance(resource, bpy.types.ID):
                references.add(resource)
        record["constants"] = {}
        for port in node.inputs:
            if port.enabled and not port.is_linked and hasattr(port, "default_value"):
                datum = port.default_value
                if isinstance(datum, bpy.types.ID):
                    references.add(datum)
                record["constants"][port.identifier] = value(datum)
        nodes.append(record)


def inspect_object(obj, revision):
    graphs, references, modifiers = {}, set(), []
    unbound=[]
    for mod in obj.modifiers:
        entry = dict(name=mod.name, type=mod.type, enabled=mod.show_viewport,
                     active=mod == obj.modifiers.active, controls=[])
        modifiers.append(entry)
        group = getattr(mod, "node_group", None)
        if not group:
            if mod.type == "NODES":
                entry["error"] = "missing node group"
            continue
        entry["group"] = group.name_full
        graph(group, graphs, references)
        for port in group.interface.items_tree:
            if port.item_type != "SOCKET" or port.in_out != "INPUT":
                continue
            control = dict(id=port.identifier, name=port.name, type=port.socket_type)
            for field in ("default_value", "min_value", "max_value", "subtype", "description"):
                if hasattr(port, field):
                    control[field] = value(getattr(port, field))
            datum = mod.get(port.identifier, getattr(port, "default_value", None))
            if isinstance(datum, bpy.types.ID):
                references.add(datum)
            if datum is None and port.socket_type in ("NodeSocketObject","NodeSocketCollection","NodeSocketImage","NodeSocketTexture","NodeSocketMaterial"):
                used=any(n.type=="GROUP_INPUT" and any(s.identifier==port.identifier and s.is_linked for s in n.outputs) for n in group.nodes)
                if used:unbound.append(dict(name=mod.name+" / "+port.name,type=port.socket_type,missing=True))
            control["value"] = value(datum)
            entry["controls"].append(control)
    references.update(s.material for s in obj.material_slots if s.material)
    visited, dependencies = set(), unbound
    while references:
        item = references.pop()
        if item in visited:
            continue
        visited.add(item)
        info = value(item)
        if isinstance(item, bpy.types.Collection):
            references.update(item.all_objects)
        if isinstance(item, bpy.types.Object):
            info["geometry"] = item.type
            references.update(s.material for s in item.material_slots if s.material)
            if item.type == "FONT":
                references.add(item.data.font)
            if item.type == "CURVE":
                info["splines"] = [dict(type=s.type, cyclic=s.use_cyclic_u,
                                     points=len(s.points)+len(s.bezier_points)) for s in item.data.splines]
        if isinstance(item, bpy.types.Material) and item.node_tree:
            graph(item.node_tree, graphs, references)
        path = getattr(item, "filepath", "")
        if path and path != "<builtin>" and not getattr(item, "packed_file", None):
            info["file"] = Path(path).name
            info["missing"] = not Path(bpy.path.abspath(path, library=item.library)).is_file()
        dependencies.append(info)
    return dict(binding=dict(revision=revision, object=obj.name_full),
                collections=sorted(c.name_full for c in obj.users_collection),
                modifiers=modifiers, graphs=graphs, output=measure(obj),
                dependencies=sorted(dependencies, key=lambda x: (x["type"], x["name"])))


def snapshot():
    path = Path(bpy.data.filepath)
    if not path.is_file() or not bpy.context.selected_objects:
        raise ValueError("Select at least one object in a saved file")
    revision = hashlib.sha256(path.read_bytes()).hexdigest()
    scene = bpy.context.scene
    return dict(schema=1, revision=revision, scene=scene.name, frame=scene.frame_current,
                units=scene.unit_settings.system, metres_per_unit=scene.unit_settings.scale_length,
                objects=[inspect_object(ob, revision) for ob in bpy.context.selected_objects])
