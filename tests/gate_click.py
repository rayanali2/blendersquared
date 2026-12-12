import sys,bpy,traceback
from pathlib import Path
sys.path.insert(0,str(Path(__file__).resolve().parents[1]))
from src.nodes import Graph,ROOT
from src.tools import asset,pointer,rect
from mathutils import Vector
from bpy_extras.view3d_utils import location_3d_to_region_2d
def build():
    bpy.context.preferences.filepaths.save_version=0
    bpy.ops.object.select_all(action='SELECT')
    bpy.ops.object.delete()
    for i,x in enumerate([-2,2,0]):
        bpy.ops.mesh.primitive_cube_add(size=1,location=(x,0,0))
        o=bpy.context.object
        o.scale=(1.6,2,.02)
        o.color=[(.8,.3,.1,1),(.2,.5,.8,1),(.5,.5,.5,1)][i]
        o.select_set(False)
    o.select_set(True)
    bpy.ops.object.transform_apply(location=False,rotation=False,scale=True)
    g=Graph('B2 Click',{'Geometry':'GEOMETRY'},{'Geometry':'GEOMETRY'})
    x,y,ok=g.call(pointer()).outputs
    cmd=g.attr('counter')
    for idx,c in enumerate([-2,2,0]):
        cmd=g.switch('INT',rect(g,x,y,c-.8,c+.8,-1,1),cmd,idx+1)
    geo=g.store(g.i[0],'counter',g.switch('INT',ok,g.attr('counter'),cmd))
    geo=g.store(g.store(geo,'mx',x,'FLOAT'),'my',y,'FLOAT')
    asset(g.finish({'Geometry':geo}),'Test click',True)
    area,region,space=context()
    space.overlay.show_overlays=False
    space.shading.color_type='OBJECT'
    rv=space.region_3d
    rv.view_rotation=(1,0,0,0)
    rv.view_location=(0,0,0)
    rv.view_distance=7
    rv.view_perspective='ORTHO'
    bpy.ops.wm.save_as_mainfile(filepath=str(ROOT/'tests/fixtures/buttons.blend'))
def context():
    area=next(a for a in bpy.context.window.screen.areas if a.type=='VIEW_3D')
    region=next(r for r in area.regions if r.type=='WINDOW')
    return area,region,area.spaces.active
def event(type,value='PRESS',char='',**kw):
    bpy.context.window.event_simulate(type=type,value=value,**({"unicode":char} if char else {}),x=xy[0],y=xy[1],**kw)
def key(k,char='',**kw):
    event(k,'PRESS',char,**kw)
    event(k,'RELEASE','',**kw)
def move(x,y):
    global xy
    a,r,s=context()
    p=location_3d_to_region_2d(r,s.region_3d,Vector((x,y,0)))
    xy=(int(r.x+p.x),int(r.y+p.y))
    event('MOUSEMOVE','NOTHING')
def search(name):
    key('F3')
    yield .22
    for c in name:
        key({' ':'SPACE','2':'TWO'}.get(c,c.upper()),c)
    yield .32
    key('RET')
    yield .25
def screenshot(name):
    bpy.ops.screen.screenshot(filepath=str(ROOT/'reports'/name))
def actions():
    build()
    yield 1.8
    move(0,0)
    yield .3
    for i,(x,y,want) in enumerate([(-2,0,1),(2,0,2),(0,0,3),(-2.74,.93,1),(-1.26,-.93,1),(2.74,.93,2),(1.26,-.93,2),(3.1,1.2,2)]):
        move(0,0)
        yield .1
        yield from search('b2 click')
        if i==0:screenshot('gate-armed.png')
        move(x,y)
        yield .15
        key('LEFTMOUSE')
        yield .4
        if i==0:screenshot('gate-result.png')
        m=bpy.data.objects['Cube.002'].data
        print('Target',x,y,'attributes',[(a.name,a.data[0].value) for a in m.attributes if a.name in ['mx','my','counter']],flush=True)
        assert m.attributes['counter'].data[0].value==want
        for k,u in [('mx',x),('my',y)]:
            assert abs(m.attributes[k].data[0].value-u)<.05
    print('G3 PASS',flush=True)
def launch(fun):
    it=fun()
    def tick():
        try:return next(it)
        except StopIteration:pass
        except Exception:traceback.print_exc()
        bpy.ops.wm.quit_blender()
    bpy.app.timers.register(tick,first_interval=1.5)
if __name__=='__main__':launch(actions)
