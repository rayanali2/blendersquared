"""Execute with Blender 4.5.17 -b --factory-startup --offline-mode -Y --python-exit-code 1 -P generate.py."""
from pathlib import Path
import json

import bpy

assert bpy.app.version == (4,5,17)
bpy.ops.wm.read_factory_settings(use_empty=True)
folder = Path(__file__).resolve().parent
manifest = dict(version=1, units="m", modifier="Fabrication", cases={})
for family in ("Height", "Pair"):
    for state in ("Fault", "Control"):
        name = family + state
        broken = state == "Fault"
        bpy.ops.mesh.primitive_cube_add(size=1)
        obj = bpy.context.object
        obj.name = name
        tree = bpy.data.node_groups.new(name + " Geometry", "GeometryNodeTree")
        mod = obj.modifiers.new(manifest["modifier"], "NODES")
        mod.node_group = tree
        tree.interface.new_socket(name="Geometry", in_out="INPUT", socket_type="NodeSocketGeometry")
        tree.interface.new_socket(name="Geometry", in_out="OUTPUT", socket_type="NodeSocketGeometry")

        def node(kind, title, x, y):
            item = tree.nodes.new(kind)
            item.name = item.label = title
            item.location = x, y
            return item

        start = node("NodeGroupInput","Input",-700,0)
        end = node("NodeGroupOutput","Result",340,0)
        transform = node("GeometryNodeTransform","Transform",-230,-70)
        link = tree.links.new
        link(start.outputs["Geometry"],transform.inputs["Geometry"])
        if family == "Height":
            height = tree.interface.new_socket(name="Height", in_out="INPUT", socket_type="NodeSocketFloat")
            height.min_value, height.max_value, height.default_value = .01, 10, 2
            axis = node("ShaderNodeCombineXYZ","Vertical scale",-470,-180)
            axis.inputs["X"].default_value = axis.inputs["Y"].default_value = 1
            link(start.outputs["Height"], axis.inputs["Z"])
            link(axis.outputs[0], transform.inputs["Scale"])
            link(transform.outputs[0],end.inputs[0])
            mod[height.identifier] = .5 if broken else 2.
            repair = dict(kind="setting", socket=height.identifier, value=2.)
            expected = dict(bounds=[[-.5,-.5,-1],[.5,.5,1]], components=1)
            wrong = dict(bounds=[[-.5,-.5,-.25],[.5,.5,.25]], components=1)
        else:
            transform.inputs["Translation"].default_value=(3,0,0)
            join = node("GeometryNodeJoinGeometry","Both",80,100)
            link(start.outputs[0],join.inputs[0])
            link(transform.outputs[0],join.inputs[0])
            link((transform if broken else join).outputs[0], end.inputs[0])
            repair = dict(kind="replace_link", source=["Both",0], destination=["Result",0])
            expected = dict(bounds=[[-.5,-.5,-.5],[3.5,.5,.5]], components=2)
            wrong = dict(bounds=[[2.5,-.5,-.5],[3.5,.5,.5]], components=1)
        obj.update_tag()
        manifest["cases"][name] = dict(before=wrong if broken else expected, expected=expected, repair=repair if broken else None)

def verify():
    for name, spec in manifest["cases"].items():
        ob = bpy.data.objects[name].evaluated_get(bpy.context.evaluated_depsgraph_get())
        pts = [ob.matrix_world @ v.co for v in ob.data.vertices]
        bounds = [[fn(axis) for axis in zip(*pts)] for fn in (min,max)]
        unseen = set(range(len(pts)))
        neighbors = [set() for _ in pts]
        for edge in ob.data.edges:
            a,b = edge.vertices
            neighbors[a].add(b)
            neighbors[b].add(a)
        count=0
        while unseen:
            count+=1
            stack=[unseen.pop()]
            while stack:
                nearby = neighbors[stack.pop()] & unseen
                stack.extend(nearby)
                unseen.difference_update(nearby)
        actual=dict(bounds=bounds,components=count)
        assert actual==spec["before"], (name,actual,spec)
        print("PASS", name, actual)

verify()
bpy.context.preferences.filepaths.save_version=0
dest = str(folder/'repairs.blend')
bpy.ops.wm.save_as_mainfile(filepath=dest,compress=True)
bpy.ops.wm.open_mainfile(filepath=dest)
verify()
(folder/'truth.json').write_text(json.dumps(manifest,indent=2)+'\n')
