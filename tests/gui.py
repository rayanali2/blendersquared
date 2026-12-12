"""Test the saved file with Blender's own window event queue. No geometry edits from Python."""
import sys,time,statistics,math,json
from pathlib import Path
import bpy
from mathutils import Euler
sys.path.insert(0,str(Path(__file__).resolve().parents[1]))
from tests.gate_click import move,key,context,launch,search,screenshot
from tests.engine_check import state,vertices,selected,topology,check
from src.tools import BUTTONS
from src.nodes import ROOT

def data():return bpy.data.objects['B2_State'].data
def inspect():
    m=data()
    st=check(m)
    print('Mesh',topology(m),'Active',st['active'],'Face',[p.index for p in selected(m)],'Yaw',st['yaw'],flush=True)
    return st

def click(x,y):
    move(-1,0)
    yield .08
    yield from search('b2 click')
    move(x,y)
    yield .09
    key('LEFTMOUSE')
    yield .24
    inspect()
def button(cmd):
    b=next(b for b in BUTTONS if b['cmd']==cmd)
    print('Click',b['label'],flush=True)
    yield from click(b['x'],b['y'])

def actions():
    yield 1.
    screenshot('open.png')
    a,r,s=context()
    print('Window region',r.width,r.height,'outer',s.region_3d.view_perspective,flush=True)
    assert inspect()['count']==1
    cam=bpy.context.scene.camera.matrix_world.copy()
    yield from button(2)
    assert state(data())['active']==2 and topology(data())==(16,24,12)
    screenshot('add.png')
    # F3 remembers the last item. Confirm an immediate Return re-arms it.
    move(0,0)
    yield .12
    key('F3')
    yield .3
    key('RET')
    yield .25
    move(5.45,2.8)
    yield .15
    key('LEFTMOUSE')
    yield .35
    print('F3 REPEAT',inspect()['active'],flush=True)
    assert state(data())['active']==1
    yield from click(5.45,2.4)
    assert state(data())['active']==2
    prev=vertices(data(),2)[0]
    yield from button(5)
    assert abs(vertices(data(),2)[0].x-prev.x-.5)<1e-5
    yield from button(18)
    yield from click(-.5,1.13)
    assert len(selected(data()))==1 and state(data())['active']==1
    screenshot('pick.png')
    yield from button(8)
    assert topology(data())==(20,32,16)
    screenshot('extrude.png')
    yield from button(6)
    yaw=state(data())['yaw']
    yield from button(11)
    assert state(data())['yaw']>yaw+.2 and bpy.context.scene.camera.matrix_world==cam
    screenshot('orbit.png')
    print('Undo via native shortcut',flush=True)
    key('Z',oskey=True)
    yield .6
    if abs(state(data())['yaw']-yaw)>.001:
        key('Z',ctrl=True)
        yield .6
    assert abs(inspect()['yaw']-yaw)<.001
    print('UNDO PASS',flush=True)
    yield from button(13)
    before=state(data())
    yield from click(0,-4.9)
    assert before==state(data()) and topology(data())==(20,32,16)
    # Test a tilted perspective outer view and button near an edge.
    a,r,s=context()
    s.region_3d.view_perspective='PERSP'
    s.region_3d.view_distance=27
    s.region_3d.view_rotation=Euler((-.19,.38,0)).to_quaternion()
    yield .6
    screenshot('reveal.png')
    yield from button(20)
    assert state(data())['count']==3
    yield from button(14)
    assert state(data())['distance']==9
    screenshot('sphere.png')
    yield from button(23)
    assert state(data())["axis"]==2
    before_z=vertices(data(),3)[0].z
    yield from button(5)
    assert abs(vertices(data(),3)[0].z-before_z-.5)<1e-5
    yield from button(24)
    assert len(vertices(data(),4))==4
    print('PERSPECTIVE PASS',flush=True)
    yield from button(1)
    assert topology(data())==(8,12,6)
    yield from click(-.5,1.1)
    assert len(selected(data()))==1
    yield from button(8)
    assert topology(data())==(12,20,10)
    bpy.context.preferences.filepaths.save_version=0
    bpy.ops.wm.save_as_mainfile(filepath=str(ROOT/'tests/fixtures/gui-edit.blend'),compress=True)
    print('GUI PASS',flush=True)
if __name__=='__main__':launch(actions)
