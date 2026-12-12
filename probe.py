import bpy

t = bpy.data.node_groups.new("Test", "GeometryNodeTree")
a = t.nodes.new("GeometryNodeRepeatInput")
b = t.nodes.new("GeometryNodeRepeatOutput")
a.pair_with_output(b)
b.repeat_items.clear()
for k in ["INT", "GEOMETRY"]:
    b.repeat_items.new(k, k)
for n in [a, b] + [
    t.nodes.new(k)
    for k in [
        "FunctionNodeBooleanMath",
        "FunctionNodeBitMath",
        "FunctionNodeIntegerMath",
        "GeometryNodeSampleIndex",
        "GeometryNodeStoreNamedAttribute",
        "GeometryNodeIndexSwitch",
    ]
]:
    if hasattr(n, "data_type"):
        n.data_type = "INT"
    print(
        n.bl_idname,
        [(s.name, s.identifier) for s in n.inputs if s.enabled],
        [(s.name, s.identifier) for s in n.outputs if s.enabled],
    )
    if hasattr(n, "operation"):
        print([a.identifier for a in n.bl_rna.properties["operation"].enum_items])
