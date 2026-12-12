"""Compile Blender². No generated object requires Python at runtime."""
import argparse
from pathlib import Path
import sys
import bpy
sys.path.insert(0,str(Path(__file__).resolve().parents[1]))
from src import commands,renderer,display,tools,shell,pixels
from src.nodes import ROOT

VERSION=(4,5,17)
def shading(s):
    s.light='FLAT'
    s.color_type='MATERIAL'
    s.background_type='WORLD'
    s.show_object_outline=False
    s.show_shadows=False
    s.show_specular_highlight=False
    s.show_cavity=False

def stage(scene):
    scene.world=bpy.data.worlds.new('Blue graphite')
    scene.world.color=(.025,.037,.06)
    scene.render.engine='BLENDER_WORKBENCH'
    scene.render.resolution_x=2100
    scene.render.resolution_y=1430
    scene.render.resolution_percentage=100
    scene.view_settings.view_transform='Standard'
    scene.render.image_settings.file_format='PNG'
    scene.render.filepath='//preview.png'
    shading(scene.display.shading)
    shell.build()
    camdata=bpy.data.cameras.new('Outer lens')
    cam=bpy.data.objects.new('Photograph',camdata)
    scene.collection.objects.link(cam)
    scene.camera=cam
    cam.location=(0,-.80,28)
    camdata.type='ORTHO'
    camdata.ortho_scale=17.95
    cam.hide_select=True
    a=next(a for a in bpy.context.screen.areas if a.type=='VIEW_3D')
    for area in bpy.context.screen.areas:
        if area.type=='PROPERTIES':area.spaces.active.context='MODIFIER'
    space=a.spaces.active
    space.shading.type='SOLID'
    shading(space.shading)
    space.overlay.show_overlays=False
    space.show_gizmo=False
    space.show_region_toolbar=False
    space.show_region_ui=False
    space.clip_start=.05
    space.clip_end=100
    rv=space.region_3d
    rv.view_location=(0,-.8,0)
    rv.view_rotation=(1,0,0,0)
    rv.view_distance=14.2
    rv.view_perspective='ORTHO'

def carrier(scene,cmd,screen):
    data=bpy.data.meshes.new('Blank')
    obj=bpy.data.objects.new('B2_State',data)
    scene.collection.objects.link(obj)
    bpy.ops.object.select_all(action='DESELECT')
    obj.select_set(True)
    bpy.context.view_layer.objects.active=obj
    obj.lock_location=obj.lock_rotation=obj.lock_scale=(True,True,True)
    mod=obj.modifiers.new('Seed','NODES')
    mod.node_group=cmd
    key=next(s.identifier for s in cmd.interface.items_tree if s.name=='Command')
    mod[key]=1
    obj.update_tag()
    bpy.ops.object.modifier_apply(modifier=mod.name)
    obj.data.name='Blender² • source mesh and state point'
    assert len(obj.data.vertices)==9
    obj.modifiers.new('Blender²  |  Screen','NODES').node_group=screen
    return obj

def build(path):
    assert bpy.app.version==VERSION,bpy.app.version_string
    bpy.ops.wm.read_factory_settings(use_empty=True)
    bpy.context.preferences.filepaths.save_version=0
    scene=bpy.context.scene
    cmd=commands.build()
    renderer.build()
    pixels.build()
    tools.build()
    screen=display.build()
    stage(scene)
    obj=carrier(scene,cmd,screen)
    bpy.data.texts.new('START HERE.txt').write((ROOT/'config/controls.txt').read_text())
    dg=bpy.context.evaluated_depsgraph_get()
    mesh=obj.evaluated_get(dg).data
    print('Screen vertices',len(mesh.vertices),'faces',len(mesh.polygons))
    assert 'b2_readout' in mesh.attributes
    for tree in bpy.data.node_groups:
        assert all(l.is_valid for l in tree.links),tree.name
    print(len(bpy.data.node_groups),'groups',sum(len(g.nodes) for g in bpy.data.node_groups),'nodes')
    path.parent.mkdir(parents=True,exist_ok=True)
    bpy.ops.wm.save_as_mainfile(filepath=str(path.resolve()),compress=True)

if __name__=='__main__':
    ap=argparse.ArgumentParser()
    ap.add_argument('--out',type=Path,default=ROOT/'dist/Blender2.blend')
    build(ap.parse_args(sys.argv[sys.argv.index('--')+1:] if '--' in sys.argv else []).out)
