"""Reopen the GUI-edited file in a separate host, continue editing and time clicks."""
import sys, statistics, time, math, json
from pathlib import Path
import bpy
sys.path.insert(0,str(Path(__file__).resolve().parents[1]))
from tests.gui import *
from tests.gate_click import event
from tests.benchmark import host

def actions():
    yield .8
    assert topology(data())==(12,20,10) and len(selected(data()))==1
    yield from button(8)
    assert topology(data())==(16,28,14)
    screenshot('reopened.png')
    print('GUI REOPEN PASS',flush=True)
    yield from button(1)
    assert topology(data())==(8,12,6)
    t=[]
    for i in range(23):
        cmd=11 if i%2==0 else 13
        b=next(b for b in BUTTONS if b['cmd']==cmd)
        move(-1,0)
        yield .04
        # Let Blender resolve the native F3 item. The timed path starts at click.
        key('F3')
        yield .10
        for c in 'b2 click':key({' ':'SPACE','2':'TWO'}.get(c,c.upper()),c)
        yield .10
        key('RET')
        yield .12
        move(b['x'],b['y'])
        yield .06
        yaw=state(data())['yaw']
        start=time.perf_counter()
        key('LEFTMOUSE')
        while abs(state(data())['yaw']-yaw)<.01:
            assert time.perf_counter()-start<2
            yield .001
        dg=bpy.context.evaluated_depsgraph_get()
        out=bpy.data.objects['B2_State'].evaluated_get(dg).data
        n=len(out.polygons)
        elapsed=(time.perf_counter()-start)*1000
        assert n>1000 and abs(abs(state(data())['yaw']-yaw)-math.pi/12)<1e-5
        if i>=3:t.append(round(elapsed,3))
        yield .08
    report=dict(hardware=host(),version=bpy.app.version_string,fixture='8 vertices, 6 faces, tilted perspective outer viewport',
                metric='Simulated mouse press through native B2 Click orbit commit and evaluated B2_Display read. Includes host event queue and timer polling. Excludes prior search, aiming and final GPU presentation.',
                warmup=3,samples_ms=t,median_ms=statistics.median(t),p95_ms=sorted(t)[math.ceil(.95*len(t))-1])
    print(json.dumps(report,indent=2),flush=True)
    (ROOT/'reports/gui-benchmark.json').write_text(json.dumps(report,indent=2)+'\n')
    print('TIMING PASS',flush=True)

launch(actions)
