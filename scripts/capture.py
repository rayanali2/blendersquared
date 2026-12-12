"""Edit a short sequence of real Blender GUI frames. Run via project.py capture."""
from pathlib import Path
import sys
import bpy
from mathutils import Euler
sys.path.insert(0,str(Path(__file__).resolve().parents[1]))
from tests.gui import click,button,data,topology,state,selected
from tests.gate_click import context,launch,move,key
from src.nodes import ROOT

folder=Path(sys.argv[-1])
shots=[]

def frame(duration,copy=None):
    path=folder/f'frame-{len(shots):04}.png'
    bpy.ops.screen.screenshot(filepath=str(path))
    shots.append((path,duration))
    if copy:(ROOT/'reports'/copy).write_bytes(path.read_bytes())

def shoot():
    area,region,space=context()
    rv=space.region_3d
    rv.view_location=(0,0,0)
    rv.view_distance=11.96
    yield 1.
    frame(1.5)
    move(0,0)
    yield .1
    key('F3')
    yield .25
    for c in 'b2 click':
        key({' ':'SPACE','2':'TWO'}.get(c,c.upper()),c)
    yield .35
    area.tag_redraw()
    yield .22
    frame(1.15,'search.png')
    key('RET')
    yield .25
    move(-6.8,3.355)
    yield .1
    key('LEFTMOUSE')
    yield .4
    assert state(data())['count']==2
    frame(1.)
    yield from button(14)
    frame(.8)
    yield from button(18)
    frame(.85)
    yield from click(-.5,1.05)
    assert len(selected(data()))==1
    frame(.95)
    yield from button(8)
    assert topology(data())==(20,32,16)
    frame(1.25)
    yield from button(6)
    frame(.8)
    for _ in range(3):
        yield from button(13)
        frame(.56)
    yield from button(20)
    assert state(data())['count']==3
    frame(1.3)
    # Orbit the actual host view. All following images come from a redrawn region.
    rv.view_perspective='PERSP'
    for i in range(39):
        t=i/38
        t=t*t*(3-2*t)
        rv.view_rotation=Euler((-.16*t,.58*t,0)).to_quaternion()
        rv.view_distance=11.96+5.0*t
        rv.view_location=(0,-.8*t,0)
        area.tag_redraw()
        yield .065
        frame(.08 if i<38 else 1.5)
    # Inspect the actual groups, with no changes to the saved file.
    area.type='NODE_EDITOR'
    area.ui_type='GeometryNodeTree'
    yield .4
    editor=area.spaces.active
    editor.pin=True
    editor.show_region_ui=False
    editor.show_region_toolbar=False
    for name in ['B2_Display','B2_Render','B2_ApplyCommand']:
        editor.node_tree=bpy.data.node_groups[name]
        area.tag_redraw()
        yield .4
        window=next(r for r in area.regions if r.type=='WINDOW')
        with bpy.context.temp_override(area=area,region=window):
            bpy.ops.node.view_all()
        yield .55
        area.tag_redraw()
        yield .24
        frame(1.6,name+'.png')
    area.type='VIEW_3D'
    yield .7
    frame(1.5,'final-view.png')
    manifest=''.join(f"file '{path.name}'\nduration {duration}\n" for path,duration in shots)
    (folder/'shots.txt').write_text(manifest+f"file '{shots[-1][0].name}'\n")
    print('CAPTURE PASS',len(shots),'Blender screenshots',flush=True)

launch(shoot)
