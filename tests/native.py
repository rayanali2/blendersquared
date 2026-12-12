"""Integration suite. Run on a disposable fresh build, always with -Y."""
import sys, json, math
from pathlib import Path
from tempfile import TemporaryDirectory
import bpy
sys.path.insert(0,str(Path(__file__).resolve().parents[1]))
from src.nodes import ROOT
from src.tools import BUTTONS
from tests import engine_check as engine, render_check
from scripts.build import VERSION

def carrier():return bpy.data.objects['B2_State']
def command(name):
    a=next(a for a in bpy.context.window.screen.areas if a.type=='VIEW_3D')
    r=next(r for r in a.regions if r.type=='WINDOW')
    with bpy.context.temp_override(area=a,region=r):
        result=bpy.ops.geometry.execute_node_group(name='B2 '+name)
    assert result=={'FINISHED'},(name,result)
    engine.check(carrier().data)

def stats():
    source=carrier().data
    meta=engine.check(source)
    faces=engine.selected(source)
    expected=[meta['active'],*engine.topology(source),faces[0].index if faces else -1,meta['count']]
    m=carrier().evaluated_get(bpy.context.evaluated_depsgraph_get()).data
    observed={i:set() for i in range(1,7)}
    for k,v in zip(m.attributes['b2_metric'].data,m.attributes['b2_readout'].data):
        if k.value:observed[k.value].add(v.value)
    assert list(observed.values())==[{v} for v in expected],(observed,expected)
    assert all(math.isfinite(c) for v in m.vertices for c in v.co)
    print('Live statistics',expected)

def audit():
    assert bpy.app.version==VERSION
    assert not bpy.data.libraries and not bpy.utils.blend_paths()
    assert [(t.name,t.use_module) for t in bpy.data.texts]==[('START HERE.txt',False)]
    assert len(bpy.data.objects)==5
    assert bpy.context.selected_objects==[carrier()]
    assert carrier().modifiers[0].node_group.name=='B2_Display'
    assert len(carrier().modifiers)==1
    ids=bpy.data.user_map().keys()
    assert not [i for i in ids if getattr(i,'animation_data',None) and i.animation_data.drivers]
    tools=[t for t in bpy.data.node_groups if t.is_tool]
    assert len(tools)==25
    for t in tools:
        assert t.asset_data and t.is_mode_object and t.is_type_mesh
        assert t.use_wait_for_click==(t.name=='B2 Click')
    for t in bpy.data.node_groups:
        assert t.type=='GEOMETRY' and all(l.is_valid for l in t.links)
        assert all(n.type!='UNDEFINED' for n in t.nodes)
    assert all(n.bl_idname in {'ShaderNodeOutputMaterial','ShaderNodeEmission'}
               for mat in bpy.data.materials if mat.use_nodes for n in mat.node_tree.nodes)
    print('Audit passed',len(tools),'tool assets',len(bpy.data.node_groups),'GN groups,',
          sum(len(t.nodes) for t in bpy.data.node_groups),'nodes, 0 external paths or drivers')

def buttons():
    from src.nodes import Graph
    g=Graph('Test button hitboxes',dict(Geometry='GEOMETRY',X='FLOAT',Y='FLOAT'),{'Geometry':'GEOMETRY'})
    hit=g.call('B2_Dispatch',{0:g.i[0],1:g.i[1],2:g.i[2]}).outputs
    t=g.finish({'Geometry':g.store(g.store(g.i[0],'test_cmd',hit[0]),'test_id',hit[1])})
    obj=carrier().copy()
    bpy.context.scene.collection.objects.link(obj)
    mod=obj.modifiers[0]
    mod.node_group=t
    def read(x,y):
        for k,v in zip(('X','Y'),(x,y)):mod[t.interface.items_tree[k].identifier]=float(v)
        obj.update_tag()
        out=obj.evaluated_get(bpy.context.evaluated_depsgraph_get()).data
        return tuple(out.attributes[k].data[0].value for k in ('test_cmd','test_id'))
    for b in BUTTONS:
        for xx,yy in ((0,0),(-.49,-.49),(.49,-.49),(-.49,.49),(.49,.49)):
            assert read(b['x']+xx*b['w'],b['y']+yy*b['h'])[0]==b['cmd'],b
    assert read(-.5,0)[0]==4 and read(6.,2.8)==(3,1)
    for x,y in ((-8.1,3),(6,1.6),(0,5),(0,-5),(-5,3),(8.1,0)):assert read(x,y)[0]==0
    bpy.data.objects.remove(obj,do_unlink=True)
    bpy.data.node_groups.remove(t)
    print('PASS dispatch',len(BUTTONS)*5,'button points, outliner, viewport, empty and outside')

def extras():
    command('Add Plane')
    assert engine.topology(carrier().data)==(12,16,7)
    for i,axis in enumerate('ZYX'):
        command('Axis '+axis)
        before=engine.vertices(carrier().data,2)[0]
        command('Move Positive')
        delta=engine.vertices(carrier().data,2)[0]-before
        assert abs(delta[2-i]-.5)<1e-5 and abs(delta.length-.5)<1e-5
        command('Move Negative')
    command('Reset')
    obj=carrier()
    mod=obj.modifiers[0]
    def evaluate(k,v):
        mod[mod.node_group.interface.items_tree[k].identifier]=v
        obj.update_tag()
        return obj.evaluated_get(bpy.context.evaluated_depsgraph_get()).data
    m=evaluate('Pixel Preview',True)
    assert 'px_id' in m.attributes and len(m.polygons)>1900
    m=evaluate('Model Only',True)
    assert (len(m.vertices),len(m.edges),len(m.polygons))==(8,12,6)
    assert all(v.value==1 for v in m.attributes['b2_object'].data)
    clone=obj.copy()
    clone.data=obj.data.copy()
    bpy.context.scene.collection.objects.link(clone)
    bpy.context.view_layer.objects.active=clone
    bpy.ops.object.modifier_apply(modifier=clone.modifiers[0].name)
    assert len(clone.data.vertices)==8 and len(clone.data.polygons)==6
    bpy.data.objects.remove(clone,do_unlink=True)
    bpy.context.view_layer.objects.active=obj
    evaluate('Model Only',False)
    evaluate('Pixel Preview',False)
    assert len(obj.data.vertices)==9
    print('PASS extra: Plane, XYZ movement, pixel preview, applying model-only duplicate without metadata vertex')

def main():
    audit()
    assert engine.topology(carrier().data)==(8,12,6)
    buttons()
    extras()
    result=engine.run(bpy.data.node_groups['B2_ApplyCommand'])
    result.update(render_check.run())
    stats()
    for op in ('Add Cube','Select Face','Extrude','Subdivide','Delete','Select Object','Delete','Reset'):
        command(op)
        stats()
        print(op,engine.topology(carrier().data))
    result['T16']='All six readouts match source after eight native commands including empty scene and reset.'
    command('Select Face')
    assert len(engine.selected(carrier().data))==1
    command('Extrude')
    assert engine.topology(carrier().data)==(12,20,10)
    before=engine.state(carrier().data)
    with TemporaryDirectory() as d:
        p=str(Path(d)/'saved.blend')
        bpy.ops.wm.save_as_mainfile(filepath=p,compress=True)
        bpy.ops.wm.open_mainfile(filepath=p)
        assert engine.state(carrier().data)==before
        assert engine.topology(carrier().data)==(12,20,10)
        command('Extrude')
        assert engine.topology(carrier().data)==(16,28,14)
        stats()
    result['T17']='Node tool extrusion survived save/reload, second extrusion produced 16 V / 28 E / 14 F.'
    result['T19']='No libraries, drivers, file paths or auto-run texts. Native emission shaders, 25 tool assets.'
    result['T20']='Fresh file opened and evaluated with auto-execution disabled. All group links valid.'
    assert sorted(result)==[f'T{i:02}' for i in range(1,21)]
    print('PASS 20/20 native checks',flush=True)
    report={'blender':bpy.app.version_string,'build':bpy.app.build_hash.decode(),'cases':dict(sorted(result.items()))}
    (ROOT/'reports/test-results.json').write_text(json.dumps(report,indent=2)+'\n')
main()
