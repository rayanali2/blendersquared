# SPDX-License-Identifier: GPL-3.0-or-later
"""Stock Blender CLI. Runs in a disposable, script-disabled Blender process."""
import argparse
import bisect
import hashlib
import json
import math
from pathlib import Path
import random
import sys
import traceback
import bpy
from mathutils import Vector
from mathutils.bvhtree import BVHTree

META = "GN Regression • replay.json"

class Failure(Exception):
    def __init__(self, status, message):
        self.status = status
        super().__init__(message)

def require(test, status, message):
    if not test:
        raise Failure(status, message)

def digest(data):
    return hashlib.sha256(json.dumps(data, sort_keys=True, allow_nan=False,
                                     separators=(',', ':')).encode()).hexdigest()

def read_file(path):
    require(path.is_file(), 'missing_dependency', f'Missing fixture {path}')
    bpy.ops.wm.open_mainfile(filepath=str(path), load_ui=False, use_scripts=False)
    bpy.context.preferences.filepaths.save_version = 0

def signature(group):
    return [(s.identifier, s.name, s.in_out, s.socket_type) for s in group.interface.items_tree
            if s.item_type == 'SOCKET']

def freeze(x):
    if hasattr(x, "to_list"):return x.to_list()
    if isinstance(x, bpy.types.ID):
        return (x.id_type, x.name_full)
    if hasattr(x, 'items'):
        return {k:freeze(v) for k,v in x.items()}
    if hasattr(x,'__iter__') and not isinstance(x,str):
        return [freeze(v) for v in x]
    return x

def properties(m):
    return {k:freeze(v) for k,v in m.properties.inputs.items()}

def components(n, edges):
    parent=list(range(n))
    def root(i):
        while parent[i]!=i:
            parent[i]=parent[parent[i]]
            i=parent[i]
        return i
    for a,b in edges:
        parent[root(a)]=root(b)
    return len({root(i) for i in range(n)})

def evaluate(path, case, side):
    # Reopen on every evaluation. No RNA/data-block references survive this function.
    read_file(path)
    bad='missing_dependency'
    missing=[lib.filepath for lib in bpy.data.libraries if lib.is_missing]
    missing += [x.name_full for x in bpy.data.user_map().keys() if x.is_missing]
    require(not missing,bad,f'Unresolved links {missing}')
    obj=bpy.context.scene.objects.get(case['object'])
    require(obj is not None,bad,'Missing scene object '+case['object'])
    obj.hide_set(False)
    m=obj.modifiers.get(case['modifier'])
    require(m and m.type=='NODES' and m.node_group,bad,'Missing GN modifier or group')
    require(m.show_viewport,'evaluation_error','Target modifier disabled in viewport')
    groups={}
    for tag in ('old','new'):
        matches=[g for g in bpy.data.node_groups if g.name==case[tag] and g.type=='GEOMETRY']
        require(len(matches)==1,bad,'Missing or ambiguous group '+case[tag])
        groups[tag]=matches[0]
    for group in groups.values():
        require(signature(group)==signature(m.node_group),'incompatible_sockets',
                f'Different identifier, name, direction or type in {group.name}')
    bpy.context.scene.frame_set(case['frame'])
    target=groups[side]
    require(any(n.type=='GROUP_OUTPUT' and n.is_active_output for n in target.nodes),
            'evaluation_error',target.name+' has no active Group Output')
    require(all(link.is_valid for link in target.links),'evaluation_error','Invalid node links')
    require(all(n.type!='UNDEFINED' for n in target.nodes),'missing_dependency','Unavailable node type')
    saved=properties(m)
    stack=[(s.type,s.name,s.show_viewport) for s in obj.modifiers]
    if m.node_group!=groups[side]:
        m.node_group=groups[side]
    require(saved==properties(m),'incompatible_sockets','Swap changed stored modifier inputs')
    obj.update_tag()
    dg=bpy.context.evaluated_depsgraph_get()
    ev=obj.evaluated_get(dg)
    warnings=[]
    for modifier in ev.modifiers:
        for w in getattr(modifier,'node_warnings',[]):
            warnings.append([w.type,w.message])
            require(w.type!='ERROR','evaluation_error',w.message)
    require(saved==properties(m),'incompatible_sockets','Input values changed during evaluation')
    mesh=ev.to_mesh(preserve_all_data_layers=True,depsgraph=dg)
    require(mesh is not None,'evaluation_error','No convertible mesh output')
    try:
        v=[tuple(p.co) for p in mesh.vertices]
        require(all(math.isfinite(x) for p in v for x in p),'evaluation_error','Non-finite vertex')
        edges=[tuple(e.vertices) for e in mesh.edges]
        faces=[tuple(f.vertices) for f in mesh.polygons]
        mesh.calc_loop_triangles()
        tris=[tuple(t.vertices) for t in mesh.loop_triangles if t.area>0]
        bounds=[[op(values) for values in zip(*v)] for op in (min,max)] if v else None
        stats=dict(vertices=len(v),edges=len(edges),faces=len(faces),triangles=len(tris),
                   components=components(len(v),edges),bounds=bounds,empty=not v,
                   mesh_sha256=digest([v,edges,faces]),inputs=saved,stack=stack,warnings=warnings)
        return dict(v=v,e=edges,f=faces,t=tris,stats=stats)
    finally:
        ev.to_mesh_clear()

def distance(a,b,n,threshold):
    """Area-weighted triangle samples plus all surface vertices. Directed, local units."""
    if not a['t'] or not b['t']:
        return dict(max_estimate=None, rms=None, probes=0),set()
    tree=BVHTree.FromPolygons(b['v'],b['t'],all_triangles=True)
    v=list(map(Vector,a['v']))
    total=0.
    weights=[]
    for i,j,k in a['t']:
        total+=((v[j]-v[i]).cross(v[k]-v[i])).length
        weights.append(total)
    rng=random.Random(84727)
    def points():
        for i in sorted({i for tri in a['t'] for i in tri}):
            yield v[i],(i,)
        for j in range(n):
            tri=a['t'][min(len(weights)-1,bisect.bisect_right(weights,total*((j+rng.random())/n)))]
            u=math.sqrt(rng.random())
            t=rng.random()
            yield v[tri[0]]*(1-u)+v[tri[1]]*(u*(1-t))+v[tri[2]]*(u*t),tri
    changed=set()
    changed_corners=set()
    peak=ss=0.
    count=0
    for p,indices in points():
        d=tree.find_nearest(p)[3]
        require(d is not None and math.isfinite(d),'evaluation_error','Invalid closest point')
        peak=max(peak,d)
        ss+=d*d
        count+=1
        if d>threshold:
            changed.update(indices)
            if len(indices)==1:changed_corners.add(indices[0])
    return dict(max_estimate=peak,rms=math.sqrt(ss/count),probes=count),changed_corners or changed

def compare(a,b,c):
    sa,sb=a['stats'],b['stats']
    tol=c['tolerances']
    why=[]
    if sa['empty']!=sb['empty']:
        why.append('empty')
    if bool(a['t'])!=bool(b['t']):
        why.append('surface_presence')
    elif not a['t'] and not sa['empty'] and not sb['empty']:
        raise Failure('evaluation_error','Nonempty point/edge-only or degenerate outputs have no surface')
    delta=None
    if sa['bounds'] and sb['bounds']:
        delta=max(abs(x-y) for u,w in zip(sa['bounds'],sb['bounds']) for x,y in zip(u,w))
        if delta>tol['bounds']:
            why.append('bounds')
    metrics=dict(bounds_delta=delta)
    for tag,src,dst in [('old_to_new',a,b),('new_to_old',b,a)]:
        record,src['changed']=distance(src,dst,c['samples'],tol['distance'])
        metrics[tag]=record
        if (record['max_estimate'] or 0)>tol['distance']:
            why.append(tag)
    if 'components' in c.get('checks',[]) and sa['components']!=sb['components']:
        why.append('components')
    return metrics,why

def save_diff(path,c,a,b,report):
    from difference import write
    write(path,c,a,b,report,META)

def run(item,out):
    row=dict(case=item.stem,status='evaluation_error',difference=None,signature=None,
             blender=bpy.app.version_string,build=bpy.app.build_hash.decode())
    try:
        if item.suffix=='.blend':
            read_file(item)
            c=json.loads(bpy.data.texts[META].as_string())['case']
            fixture=item
        else:
            c=json.loads(item.read_text())
            fixture=(item.parent/c['fixture']).resolve()
        c.setdefault('samples',2048)
        c.setdefault('frame',1)
        c.setdefault('tolerances',{'distance':1e-5,'bounds':1e-5})
        require(type(c['samples'])==int and 1<=c['samples']<=1000000 and
                type(c['frame'])==int and all(0<=c['tolerances'][k]<math.inf for k in ('distance','bounds'))
                and set(c.get('checks',[]))<={'components'},'invalid_case','Invalid limits or checks')
        a=evaluate(fixture,c,'old')
        b=evaluate(fixture,c,'new')
        row.update(old=a['stats'],new=b['stats'])
        metrics,reasons=compare(a,b,c)
        sig=digest([row['build'],{k:v for k,v in c.items() if k not in ('fixture','accepted_signature','expected')},
                    a['stats'],b['stats']])
        accepted=bool(reasons and c.get('accepted_signature')==sig)
        row.update(metrics=metrics,reasons=reasons,signature=sig,accepted=accepted,
                   status='different' if reasons and not accepted else 'pass')
        if reasons and not accepted:
            dest=out/(item.stem+'.difference.blend')
            require(dest.resolve()!=fixture and (not dest.exists() or not dest.samefile(fixture)),
                    'invalid_case','Refusing to overwrite fixture')
            save_diff(dest,c,a,b,row)
            row['difference']=str(dest)
    except Exception as exc:
        row.update(status=getattr(exc,'status','evaluation_error'),error=str(exc))
        if not isinstance(exc,Failure):traceback.print_exc()
    print(row['case'],row['status'],row.get('reasons',row.get('error')),flush=True)
    return row

def main():
    p=argparse.ArgumentParser()
    p.add_argument('input',type=Path)
    p.add_argument('--out',required=True,type=Path)
    args=p.parse_args(sys.argv[sys.argv.index('--')+1:])
    sys.path.insert(0,str(Path(__file__).resolve().parent))
    out=args.out.resolve()
    out.mkdir(parents=True,exist_ok=True)
    items=sorted(args.input.glob('*.json')) if args.input.is_dir() else [args.input]
    if not items or any(i.resolve()==out/'summary.json' for i in items):
        p.error('Empty suite or output conflicts with input')
    # No report or repro may overwrite a fixture referenced anywhere in this run.
    protected={i.resolve() for i in items}
    for i in items:
        if i.suffix=='.json':
            try:protected.add((i.parent/json.loads(i.read_text())['fixture']).resolve())
            except (OSError,KeyError,TypeError,ValueError):pass
    for dest in [out/'summary.json']+[out/(i.stem+'.difference.blend') for i in items]:
        if dest.resolve() in protected or dest.is_symlink() or (dest.exists() and dest.stat().st_nlink>1):
            p.error(f'Output path is protected: {dest}')
    rows=[run(i.resolve(),out) for i in items]
    (out/'summary.json').write_text(json.dumps(rows,indent=2,allow_nan=False)+'\n')
    code=max(0 if x['status']=='pass' else 2 if x['status']=='different' else 3 for x in rows)
    if code:sys.exit(code)
if __name__=='__main__':
    main()
