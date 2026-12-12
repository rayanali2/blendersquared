"""Native smoke tests. Run from factory startup only."""
import sys,bpy,traceback
from pathlib import Path
sys.path.insert(0,str(Path(__file__).resolve().parents[1]))
from src.nodes import Graph,ROOT
fix=ROOT/'tests/fixtures'
def invoke(t):
    ctx=bpy.context
    w=ctx.window
    a=next(a for a in w.screen.areas if a.type=='VIEW_3D')
    r=next(r for r in a.regions if r.type=='WINDOW')
    with ctx.temp_override(window=w,area=a,region=r):
        print('poll',bpy.ops.geometry.execute_node_group.poll())
        print(bpy.ops.geometry.execute_node_group(name=t.name))
def run():
    bpy.context.preferences.filepaths.save_version=0
    o=bpy.data.objects['Cube']
    g=Graph('Project',{'Geometry':'GEOMETRY','Yaw':'FLOAT'},{'Geometry':'GEOMETRY'})
    geo=g.store(g.i[0],'proof',9)
    v=g.node('ShaderNodeVectorRotate',{'Vector':g.pos,'Angle':g.i[1]},rotation_type='Z_AXIS').outputs[0]
    p=g.vec('MULTIPLY',v,(1,1,0))
    m=o.modifiers.new('gate','NODES')
    m.node_group=g.finish({'Geometry':g.node('GeometryNodeSetPosition',{0:geo,'Position':p}).outputs[0]})
    def read():
        mesh=bpy.context.object.evaluated_get(bpy.context.evaluated_depsgraph_get()).data
        assert mesh.attributes['proof'].data[0].value==9 and all(v.co.z==0 for v in mesh.vertices)
        return tuple(mesh.vertices[0].co)
    before=read()
    key=next(i.identifier for i in m.node_group.interface.items_tree if i.name=='Yaw')
    m[key]=0.75
    o.update_tag()
    after=read()
    assert before!=after
    path=str(fix/'projection.blend')
    bpy.ops.wm.save_as_mainfile(filepath=path)
    bpy.ops.wm.open_mainfile(filepath=path)
    assert read()==after
    print('G1 PASS',before,after,flush=True)
    o=bpy.context.object
    g=Graph('Step',{'Geometry':'GEOMETRY'},{'Geometry':'GEOMETRY'})
    v=g.math('ADD',g.attr('steps'),1)
    x=g.store(g.i[0],'steps',v)
    t=g.finish({'Geometry':g.node('GeometryNodeSetPosition',{0:x,'Offset':(.5,0,0)}).outputs[0]})
    t.is_tool=t.is_mode_object=t.is_type_mesh=True
    t.asset_mark()
    start=o.data.vertices[0].co.x
    for i in [1,2]:
        invoke(t)
        print('step',o.data.vertices[0].co.x)
        assert o.data.attributes['steps'].data[0].value==i and o.data.vertices[0].co.x==start+.5*i
    path=str(fix/'step.blend')
    bpy.ops.wm.save_as_mainfile(filepath=path)
    bpy.ops.wm.open_mainfile(filepath=path)
    assert bpy.context.object.data.attributes['steps'].data[0].value==2
    print('G2 PASS',flush=True)
run()
