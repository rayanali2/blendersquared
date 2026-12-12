"""Verify instrumented glyphs on the released screen after each native command.

Runs in a disposable session. The carrier is never saved. Use bash run.sh
tests/readouts.py from the source directory. Metric IDs 3 and 11 are in
thousandths. Instances of the same metric label share one readout value.
"""

from pathlib import Path
import bpy
bpy.ops.wm.open_mainfile(filepath=str(Path('dist/BlenderComputer-Slice1.blend').resolve()),use_scripts=False)
obj=bpy.data.objects['B2_State']
def step(code):
    m=obj.modifiers.new('Apply','NODES')
    m.node_group=bpy.data.node_groups['BC Command']
    m[m.node_group.interface.items_tree["Command"].identifier]=code
    obj.update_tag()
    bpy.ops.object.modifier_move_to_index(modifier=m.name,index=0)
    bpy.ops.object.modifier_apply(modifier=m.name)
    dg=bpy.context.evaluated_depsgraph_get()
    evaluated=obj.evaluated_get(dg).data
    measured=set((k.value,v.value) for k,v in zip(evaluated.attributes['bc_metric'].data,evaluated.attributes['bc_readout'].data) if k.value)
    assert len(measured)==11,measured
    read=dict(measured)
    src=obj.data
    xyz=[p.co for p,tag in zip(src.vertices,src.attributes['b2_kind'].data) if not tag.value]
    attr=lambda k:src.attributes['bc_'+k].data[0].value
    assert read[1]==len(xyz) and read[2]==len(src.polygons)
    assert abs(read[3]-(max(p.x for p in xyz)-min(p.x for p in xyz))*1e3)<.51
    assert abs(read[11]-(max(p.z for p in xyz)-min(p.z for p in xyz))*500)<.51
    assert read[4]==attr('action') and read[5]==attr('steps') and read[6]==attr('error')
    assert all(read[7+i]==attr('t'+str(i)) for i in range(4))
    print('PASS',code,'measured',dict(sorted(read.items())))
for i in range(1,5):
    for code in (i,5,6,6):
        step(code)
