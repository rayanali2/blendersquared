import bpy
g=bpy.data.node_groups.new('Gate','GeometryNodeTree')
print(bpy.app.version_string, [p for p in dir(g) if p.startswith(('is_','use_','wait'))])
print([p for p in dir(bpy.types) if 'Mouse' in p or 'ViewportTransform' in p])
print([p for p in dir(bpy.ops.geometry) if 'group' in p])
for p in bpy.ops.geometry.execute_node_group.get_rna_type().properties:print(p.identifier,p.type)
for cls in ['GeometryNodeToolMousePosition','GeometryNodeViewportTransform','FunctionNodeProjectPoint','FunctionNodeInvertMatrix','FunctionNodeMatrixMultiply','GeometryNodeRaycast','GeometryNodeSampleIndex']:
    if hasattr(bpy.types,cls):
        n=g.nodes.new(cls)
        print(cls,[[s.identifier for s in ports] for ports in (n.inputs,n.outputs)])
