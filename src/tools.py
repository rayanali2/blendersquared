"""Native tool wrappers. No modal operator, scripts, handlers or drivers in the file."""
from src.nodes import Graph, ROOT, CFG
import json
BUTTONS=json.loads((ROOT/'config/ui_layout.json').read_text())

def asset(t,desc,wait=False):
    t.is_tool=t.is_mode_object=t.is_type_mesh=True
    t.use_wait_for_click=wait
    t.asset_mark()
    t.asset_data.description=desc
    return t

def pointer():
    g=Graph('B2_Pointer',{},dict(X='FLOAT',Y='FLOAT',Valid='BOOLEAN'))
    m=g.node('GeometryNodeToolMousePosition').outputs
    v=g.node('GeometryNodeViewportTransform').outputs
    mult=g.node('FunctionNodeMatrixMultiply',{0:v[0],1:v[1]}).outputs[0]
    inv=g.node('FunctionNodeInvertMatrix',{0:mult}).outputs
    def ndc(i):
        return g.math('SUBTRACT',g.math('DIVIDE',g.math('MULTIPLY',2,m[i]),m[i+2]),1)
    x,y=ndc(0),ndc(1)
    def point(z):
        return g.node('FunctionNodeProjectPoint',{0:g.xyz(x,y,z),1:inv[0]}).outputs[0]
    a=point(-1)
    ray=g.vec('SUBTRACT',point(.5),a)
    def split(v):return g.node('ShaderNodeSeparateXYZ',{0:v}).outputs
    dz=split(ray)[2]
    t=g.math('DIVIDE',g.math('MULTIPLY',-1,split(a)[2]),dz)
    hit=split(g.vec('ADD',a,g.vec('SCALE',ray,t)))
    valid=g.bool('AND',inv[1],g.bool('AND',g.cmp('GREATER_EQUAL',t,0,'FLOAT'),g.cmp('LESS_THAN',dz,-.000001,'FLOAT')))
    return g.finish(dict(X=hit[0],Y=hit[1],Valid=valid))

def rect(g,x,y,left,right,bottom,top):
    def inside(a,l,r):
        return g.bool('AND',g.cmp('GREATER_EQUAL',a,l,'FLOAT'),g.cmp('LESS_THAN',a,r,'FLOAT'))
    return g.bool('AND',inside(x,left,right),inside(y,bottom,top))

ROWS=[2.8-i*.4 for i in range(8)]
def listing():
    # One representative point per ID, sorted by ID. Survives gaps after deletion.
    g=Graph('B2_List',{'Geometry':'GEOMETRY'},{'Geometry':'GEOMETRY'})
    ids=g.attr('b2_object')
    prev=g.node('GeometryNodeAccumulateField',{'Value':1,'Group ID':ids},data_type='INT',domain='POINT').outputs['Trailing']
    unique=g.node('GeometryNodeSeparateGeometry',{0:g.i[0],1:g.cmp('EQUAL',prev,0)},domain='POINT').outputs[0]
    sorted_geo=g.node('GeometryNodeSortElements',{0:unique,'Sort Weight':ids},domain='POINT').outputs[0]
    return g.finish({'Geometry':sorted_geo})

def dispatch():
    g=Graph('B2_Buttons',{'X':'FLOAT','Y':'FLOAT'},{'Command':'INT'})
    cmd=0
    for b in BUTTONS:
        x,y,w,h=(b[k] for k in ['x','y','w','h'])
        hit=rect(g,g.i[0],g.i[1],x-w/2,x+w/2,y-h/2,y+h/2)
        cmd=g.switch('INT',hit,cmd,b['cmd'])
        cmd.node.label=b['label']
    g.finish({'Command':cmd})
    g=Graph('B2_Dispatch',{'Geometry':'GEOMETRY','X':'FLOAT','Y':'FLOAT'},{'Command':'INT','ID':'INT'})
    geo,x,y=g.i[0],g.i[1],g.i[2]
    state=g.call('B2_Command_Read',{0:geo}).outputs
    pick=g.call('B2_Pick',{**{k:state[k] for k in ('Geometry','Yaw','Pitch','Distance','Active')},'X':x,'Y':y}).outputs
    cmd=g.call('B2_Buttons',{0:x,1:y}).outputs[0]
    view=rect(g,x,y,*CFG['viewport'])
    row=g.math('FLOOR',g.math('DIVIDE',g.math('SUBTRACT',ROWS[0]+.20,y),.40))
    inside=rect(g,x,y,4.65,7.95,ROWS[-1]-.2,ROWS[0]+.2)
    valid=g.bool('AND',inside,g.cmp('LESS_THAN',row,state['Count']))
    table=g.call('B2_List',{0:state['Geometry']}).outputs[0]
    obj=g.sample(table,g.attr('b2_object'),row)
    cmd=g.switch('INT',valid,cmd,3)
    cmd=g.switch('INT',view,cmd,g.switch('INT',g.cmp('GREATER_EQUAL',pick['Face'],0),0,4))
    return g.finish({'Command':cmd,'ID':g.switch('INT',view,obj,pick['Face'])})

def build():
    listing()
    pointer()
    dispatch()
    g=Graph('B2 Click',{'Geometry':'GEOMETRY'},{'Geometry':'GEOMETRY'})
    m=g.call('B2_Pointer').outputs
    cmd,ident=g.call('B2_Dispatch',{0:g.i[0],1:m[0],2:m[1]}).outputs
    commit=g.call('B2_ApplyCommand',{0:g.i[0],1:g.switch('INT',m['Valid'],0,cmd),2:ident}).outputs[0]
    asset(g.finish({'Geometry':commit}),'Click the monitor to edit one object, pick a face or adjust the inner camera.',True)
    for b in BUTTONS+[dict(cmd=3,label='Select Object'),dict(cmd=4,label='Select Face')]:
        inputs={'Geometry':'GEOMETRY'}
        if b['cmd'] in [3,4]:inputs['ID']='INT'
        title={5:'Move Positive',17:'Move Negative',7:'Grow',18:'Shrink',11:'Orbit Right',13:'Orbit Left',12:'Zoom In',14:'Zoom Out',15:'Tilt Up',16:'Tilt Down',2:'Add Cube',20:'Add Sphere'}.get(b['cmd'],b['label'])
        g=Graph('B2 '+title,inputs,{'Geometry':'GEOMETRY'})
        if b['cmd']==3:
            next(s for s in g.tree.interface.items_tree if s.name=='ID').default_value=1
        edited=g.call('B2_ApplyCommand',{0:g.i[0],1:b['cmd'],2:g.i.get('ID',0)}).outputs[0]
        asset(g.finish({'Geometry':edited}),'Blender² • '+title)
