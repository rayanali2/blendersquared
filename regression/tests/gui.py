"""Run in a temporary Blender user profile with the extension installed."""
import bpy, sys, tempfile, traceback
from pathlib import Path
from time import monotonic

root=Path(__file__).resolve().parents[1]
workspace=tempfile.TemporaryDirectory()

def test():
    yield .7
    a=next(a for a in bpy.context.screen.areas if a.type=='VIEW_3D')
    space=a.spaces.active
    ui=next(r for r in a.regions if r.type=='UI')
    assert bpy.context.window_manager.gnreg
    assert bpy.data.texts.get('GN Regression • replay.json')
    assert bpy.data.objects['01  Before • ghost'].display_type=='WIRE'
    assert bpy.data.objects['02  After • evaluated'].visible_get()
    bpy.ops.screen.screenshot(filepath=str(root/'reports/tube-review.png'))
    print('PASS reopened editable difference',flush=True)
    s=bpy.context.window_manager.gnreg
    s.directory=workspace.name
    s.case_name='weld'
    s.modifier='Tube'
    s.old='Curve to Tube fd26937c'
    s.new='Curve to Tube d14ab62a'
    o=bpy.data.objects['Path • missing']
    o.hide_set(False)
    bpy.context.view_layer.objects.active=o
    space.show_region_ui=True
    yield .4
    if hasattr(ui,'active_panel_category'):
        ui.active_panel_category='GN Tests'
    with bpy.context.temp_override(area=a,region=next(r for r in a.regions if r.type=='WINDOW')):
        assert bpy.ops.gnreg.capture_case()=={'FINISHED'}
        assert bpy.ops.gnreg.run_suite()=={'RUNNING_MODAL'}
    t=monotonic()
    while s.message.startswith('Running'):
        assert monotonic()-t<30
        yield .2
    print('Result',s.message,flush=True)
    assert '1 changed' in s.message and '0 errors' in s.message
    a.tag_redraw()
    yield .5
    bpy.ops.screen.screenshot(filepath=str(root/'reports/sidebar.png'))
    print('PASS installed extension in GUI with real modal suite',flush=True)

it=test()
def tick():
    try:return next(it)
    except StopIteration:pass
    except Exception:traceback.print_exc()
    workspace.cleanup()
    bpy.ops.wm.quit_blender()

bpy.app.timers.register(tick,first_interval=1.)
