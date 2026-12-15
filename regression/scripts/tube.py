# SPDX-License-Identifier: GPL-3.0-or-later
"""Exact upstream #84 comparison, including explicit per-endpoint assertions."""
import bpy, sys, json, hashlib, tempfile
from pathlib import Path
from urllib.request import urlopen

ROOT=Path(__file__).resolve().parents[1]
API='https://projects.blender.org/api/v1/repos/blender/blender-assets'
ASSET='work/bundled/nodes/geometry_nodes_essentials.blend'
PINS={
    'old':('fd26937c79842726b843953d8293d34c148dc653','271744b2e20dd6ba0b9428ddd3acc61c4319695548aa7f3acd174ec1c950e402',887489),
    'new':('d14ab62af57d0901f3fc80ed95b48e27bdcecde8','ff740f8f0b756c8b50da90ea4375320f217f78d43dc115e4c9dfb440c37fe512',889640),
}
NAMES={side:'Curve to Tube '+sha[:8] for side,(sha,*_) in PINS.items()}

def load(folder):
    for side,(sha,digest,length) in PINS.items():
        p=folder/(side+'.blend')
        if '--source-dir' not in sys.argv:
            pointer=urlopen(f'{API}/raw/{ASSET}?ref={sha}',timeout=60).read(512).decode()
            assert digest in pointer and f'size {length}' in pointer
            p.write_bytes(urlopen(f'{API}/media/{ASSET}?ref={sha}',timeout=90).read(length+1))
        assert p.stat().st_size==length and hashlib.sha256(p.read_bytes()).hexdigest()==digest
        with bpy.data.libraries.load(str(p),link=False) as (src,dst):
            dst.node_groups=['Curve to Tube']
        group=dst.node_groups[0]
        group.name=NAMES[side]
        group.use_fake_user=True
        print(sha,digest,length,group.asset_data.license,len(group.nodes),'nodes',flush=True)

def curve(name,coords,closed=False):
    d=bpy.data.curves.new(name,'CURVE')
    d.dimensions='3D'
    for pts in coords:
        s=d.splines.new('POLY')
        s.points.add(len(pts)-1)
        for p,v in zip(s.points,pts):p.co=(*v,1)
        s.use_cyclic_u=closed
    obj=bpy.data.objects.new(name,d)
    bpy.context.scene.collection.objects.link(obj)
    return obj

def triangle_pair(gap):
    return [[(-1,-.5,0),(-gap,0,0),(-1,.5,0)],[(1,.5,0),(gap,0,0),(1,-.5,0)]]

def cap(name,gap):
    data=bpy.data.meshes.new(name)
    data.from_pydata(sum(triangle_pair(gap),[]),[],[(0,1,2),(3,4,5)])
    obj=bpy.data.objects.new(name,data)
    bpy.context.scene.collection.objects.link(obj)
    return obj

def manifest(name,mode):
    why='different' if mode in ('missing','start','end','round') else 'pass'
    folder=ROOT/('tests/probes' if mode in ('start','end','round') else 'cases')
    folder.mkdir(exist_ok=True)
    c=dict(fixture=('../' if folder.name=='cases' else '../../')+'fixtures/tube.blend',
           object=name,modifier='Tube',frame=1,samples=4096,
           tolerances=dict(distance=1e-5,bounds=1e-5),expected=why,**NAMES)
    if mode in ('missing','off','flat'):c['checks']=['components']
    (folder/('tube-'+mode+'.json')).write_text(json.dumps(c,indent=2)+'\n')

def make():
    bpy.ops.wm.read_factory_settings(use_empty=True)
    bpy.context.preferences.filepaths.save_version=0
    with tempfile.TemporaryDirectory() as d:
        load(Path(sys.argv[sys.argv.index('--source-dir')+1]) if '--source-dir' in sys.argv else Path(d))
    narrow=curve('Two triangular splines',triangle_pair(.09),True)
    wide=curve('Separated profile',triangle_pair(.4),True)
    close_cap=cap('Cap source',.09)
    wide_cap=cap('Separated cap source',.4)
    for i,mode in enumerate(('missing','off','flat','valid','start','end','round')):
        obj=curve('Path • '+mode,[[(0,0,0),(0,0,2)]])
        m=obj.modifiers.new('Tube','NODES')
        m.node_group=bpy.data.node_groups[NAMES['old']]
        settings={4:'Round' if mode=='round' else 'Custom',3:wide if mode=='valid' else narrow,
                  5:1.,36:False,31:False,39:mode!='off',13:True,
                  10:{'flat':'Flat','round':'Round'}.get(mode,'Custom'),
                  21:wide_cap if mode=='valid' else close_cap if mode=='start' else None,
                  22:wide_cap if mode=='valid' else close_cap if mode=='end' else None}
        for k,v in settings.items():
            getattr(m.properties.inputs,'Socket_'+str(k)).value=v
        obj.update_tag()
        if i:obj.hide_set(True)
        else:
            obj.select_set(True)
            bpy.context.view_layer.objects.active=obj
        manifest(obj.name,mode)
    for o in (narrow,wide,close_cap,wide_cap):
        o.hide_set(True)
        o.hide_render=True
    bpy.data.texts.new('Tube • controls').write(
        'Unhide one Path object in the Outliner. The original Tube modifier exposes Caps, Caps Type, '
        'Caps Start, Caps End and Caps Merge. Use the node tree selector to change revision. '
        'Missing = no cap meshes. Off = Caps disabled. Valid = two separated triangular caps. '
        'Start and End have a single valid cap source. Round uses the native circular profile.')
    area=next(a for a in bpy.context.screen.areas if a.type=='VIEW_3D')
    area.spaces.active.region_3d.view_location=(0,0,1)
    area.spaces.active.region_3d.view_distance=4
    bpy.ops.wm.save_as_mainfile(filepath=str(ROOT/'fixtures/tube.blend'),compress=True)

def verify():
    sys.path.insert(0,str(ROOT/'extension'))
    from runner import evaluate,compare
    for file in sorted([*ROOT.glob('cases/tube-*.json'),*ROOT.glob('tests/probes/tube-*.json')]):
        c=json.loads(file.read_text())
        a,b=[evaluate(ROOT/'fixtures/tube.blend',c,k) for k in ('old','new')]
        metrics,reasons=compare(a,b,c)
        print(file.stem, 'old / new')
        for tag,s in [('old',a),('new',b)]:
            st=s['stats']
            tips=[sorted(round(x,4) for x,y,z in s['v'] if abs(z-h)<1e-5 and abs(x)<.12 and abs(y)<1e-5)
                  for h in (0,2)]
            print(tag,[st[k] for k in ('vertices','edges','faces','components')],'inner X at z=0,2',tips)
            if file.stem=='tube-missing':
                assert tips==([[0.],[0.]] if tag=='old' else [[-.09,.09],[-.09,.09]])
                assert st['components']==(1 if tag=='old' else 2)
            if file.stem in ('tube-start','tube-end'):
                caps=[round(s['v'][face[0]][2],5) for face in s['f']
                      if max(s['v'][j][2] for j in face)-min(s['v'][j][2] for j in face)<1e-5]
                print('Cap faces at Z',caps)
                end=2 if file.stem=='tube-end' else 0
                assert caps==[end if tag=='new' else 2-end]*2
            if tag=='new' and file.stem in ('tube-start','tube-end'):
                assert tips[1 if file.stem=='tube-start' else 0]==[-.09,.09]
                assert st['faces']==8
        print(metrics,reasons,flush=True)
        assert bool(reasons)==(c['expected']=='different')
    print('PASS upstream tube and cap checks')

if __name__=='__main__':
    make()
    verify()
