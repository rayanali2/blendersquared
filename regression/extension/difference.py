# SPDX-License-Identifier: GPL-3.0-or-later
"""Write a review scene, keeping the actual live object and its full stack."""
import bpy
import json
from mathutils import Vector, Euler

def write(path,c,a,b,report,meta):
    scene=bpy.context.scene
    obj=scene.objects[c['object']]
    for g in (c['old'],c['new']):
        bpy.data.node_groups[g].use_fake_user=True
    for o in bpy.context.view_layer.objects:
        o.select_set(False)
        o.hide_set(True)
    collection=bpy.data.collections.new("GN Review | snapshots in local space")
    scene.collection.children.link(collection)
    def add(name,v,e,f,color):
        mesh=bpy.data.meshes.new(name)
        mesh.from_pydata(v,e,f)
        mesh.update()
        o=bpy.data.objects.new(name,mesh)
        collection.objects.link(o)
        o.color=(*color,1.)
        return o
    old=add("01  Before • ghost",a['v'],a['e'],a['f'],(.035,.65,1))
    old.display_type='WIRE'
    old.show_in_front=True
    new=add("02  After • evaluated",b['v'],b['e'],b['f'],(.22,.31,.44))
    bounds=[v for s in (a,b) for v in (s['stats']['bounds'] or [])]
    low,high=[Vector([fn(x) for x in zip(*bounds)]) for fn in (min,max)]
    span=max((high-low).length,1e-5)
    # Plain wire objects vanish when viewport overlays are off. A beveled
    # curve keeps the ghost visible even in an uncluttered solid view.
    if a['e']:
        wire=bpy.data.curves.new('Before edges','CURVE')
        wire.dimensions='3D'
        wire.bevel_depth=span*.002
        wire.bevel_resolution=0
        for i,j in a['e'][::max(1,(len(a['e'])+29999)//30000)]:
            line=wire.splines.new('POLY')
            line.points.add(1)
            line.points[0].co=(*a['v'][i],1)
            line.points[1].co=(*a['v'][j],1)
        guide_lines=bpy.data.objects.new('Before • cyan edges',wire)
        collection.objects.link(guide_lines)
        guide_lines.color=(.035,.74,1.,1.)
        guide_lines.show_in_front=True
        old.hide_set(True)
    for s,title,color in [(a,'03  Before • changed', (1,.12,.03)),(b,'04  After • changed',(1,.64,.045))]:
        ids=sorted(s['changed'])
        if not ids and any(k in report['reasons'] for k in ('empty','components','surface_presence','bounds')):
            ids=list(range(len(s['v'])))
        attr=(old if s is a else new).data.attributes.new('gn_changed','BOOLEAN','POINT')
        if not attr:continue
        for i in ids:attr.data[i].value=True
        # Mark affected corners. Keep the complete masks even if visualization is thinned.
        v,f=[],[]
        for i in ids[::max(1,(len(ids)+399)//400)]:
            p=Vector(s['v'][i])
            j=len(v)
            v.extend([p+Vector(axis)*span*.012 for axis in
                      [(1,0,0),(0,1,0),(-1,0,0),(0,-1,0),(0,0,1),(0,0,-1)]])
            for k in range(4):
                f.extend([(j+k,j+(k+1)%4,j+4),(j+(k+1)%4,j+k,j+5)])
        if v:
            mark=add(title,v,[],f,color)
            mark.show_in_front=True
    text=bpy.data.texts.get(meta) or bpy.data.texts.new(meta)
    text.clear()
    text.write(json.dumps({'case':dict(c,fixture='.'),'result':report},indent=2))
    guide=bpy.data.texts.new('READ ME • GN Review')
    guide.write(f"""Cyan wire = before. Solid = after. Red / amber markers indicate affected corners.
Use the Outliner eyes to isolate each snapshot. gn_changed is a point attribute.
Unhide {obj.name} for the editable input. Both groups remain local in this fixture.
Modifier: {c['modifier']}. Frame: {c['frame']}. Review snapshots use local coordinates.
To recompute, pass this .blend directly to runner.py instead of the input JSON.
See {meta} for checks, measurements and settings.
""")
    for area in bpy.context.screen.areas:
        if area.type!='VIEW_3D':continue
        s=area.spaces.active
        s.shading.type='SOLID'
        s.shading.color_type='OBJECT'
        s.shading.background_type='VIEWPORT'
        s.shading.background_color=(.018,.023,.032)
        s.shading.show_object_outline=False
        s.overlay.show_overlays=False
        s.region_3d.view_rotation=Euler((1.12,0,.37)).to_quaternion()
        s.region_3d.view_location=(high+low)*.5
        s.region_3d.view_perspective='ORTHO'
        s.region_3d.view_distance=span*1.28
    bpy.context.view_layer.objects.active=new
    new.select_set(True)
    bpy.ops.wm.save_as_mainfile(filepath=str(path),copy=True,compress=True,relative_remap=True)
