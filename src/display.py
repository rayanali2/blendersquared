"""Live labels and statistics. Only the bezel and fixed interface are static."""
from src.nodes import Graph
from src.tools import ROWS, BUTTONS
from src.renderer import pigment, SCENE
from src.commands import GEO


def text_group():
    g=Graph('B2_Text',{'Label':'STRING','Ink':'MATERIAL'},GEO)
    curves=g.node('GeometryNodeStringToCurves',{'String':g.i[0],'Size':.302},align_x='RIGHT',align_y='MIDDLE').outputs[0]
    geo=g.node('GeometryNodeRealizeInstances',{0:curves}).outputs[0]
    geo=g.node('GeometryNodeFillCurve',{0:geo},mode='TRIANGLES').outputs[0]
    g.finish({'Geometry':g.node('GeometryNodeSetMaterial',{0:geo,2:g.i[1]}).outputs[0]})


def translate(g,geo,x,y,z=.215):
    return g.node('GeometryNodeTransform',{0:geo,'Translation':(x,y,z)}).outputs[0]


def number(g,v):
    return g.node('FunctionNodeValueToString',{0:v},data_type='INT').outputs[0]


def build():
    text_group()
    white=pigment('Data','E9EEF6')
    orange=pigment('Focus','FFAA58')
    blue=pigment('Row','365C87')
    g=Graph('B2_Row',dict(ID='INT',Active='INT'),GEO)
    active=g.cmp('EQUAL',g.i[0],g.i[1])
    def box(w,h,x,z,ink):
        a=g.node('GeometryNodeMeshGrid',{0:w,1:h,2:2,3:2}).outputs[0]
        return translate(g,g.node('GeometryNodeSetMaterial',{0:a,2:ink}).outputs[0],x,0,z)
    def label(value,x,ink):
        return translate(g,g.call('B2_Text',{0:value,1:ink}).outputs[0],x,0)
    band=box(3.3,.38,6.30,.201,blue)
    line=box(.047,.38,4.69,.204,orange)
    dot=box(.124,.124,5.01,.211,g.switch('MATERIAL',active,white,orange))
    row=g.join(dot,label('Mesh',5.96,white),label(number(g,g.i[0]),7.65,white))
    g.finish({'Geometry':g.switch('GEOMETRY',active,row,g.join(row,band,line))})

    g=Graph('B2_UI',dict(Geometry='GEOMETRY',Active='INT',Count='INT',Axis='INT'),GEO)
    model,active,count=g.i[0],g.i[1],g.i[2]
    rows=g.call('B2_List',{0:model}).outputs[0]
    parts=[]
    for i,y in enumerate(ROWS):
        ident=g.sample(rows,g.attr('b2_object'),i)
        item=g.call('B2_Row',{0:ident,1:active}).outputs[0]
        show=g.node('GeometryNodeSwitch',{0:g.cmp('LESS_THAN',i,count),2:item},input_type='GEOMETRY').outputs[0]
        parts.append(translate(g,show,0,y,0))
    sizes=g.node('GeometryNodeAttributeDomainSize',{0:model}).outputs
    face=g.node('GeometryNodeAttributeStatistic',{
        'Geometry':model,'Attribute':g.switch('INT',g.attr('b2_selected'),0,g.math('ADD',g.index,1))
    },domain='FACE').outputs['Max']
    face=g.math('SUBTRACT',face,1)
    picked=g.cmp('GREATER_EQUAL',face,0)
    mode=g.switch('STRING',picked,'Object','Face')
    mark=g.node('GeometryNodeMeshGrid',{0:.32,1:.038,2:2,3:2}).outputs[0]
    mark=g.node('GeometryNodeSetMaterial',{0:mark,2:orange}).outputs[0]
    axis_buttons=[b for b in BUTTONS if b['cmd'] in (21,22,23)]
    chosen=g.node('GeometryNodeIndexSwitch',data_type='FLOAT')
    chosen.index_switch_items.new()
    g.set(chosen,{0:g.i['Axis'],**{b['cmd']-20:b['x'] for b in axis_buttons}})
    parts.append(g.node('GeometryNodeTransform',{0:mark,'Translation':g.xyz(chosen.outputs[0],3.884,.215)}).outputs[0])
    parts.append(translate(g,g.call('B2_Text',{0:mode,1:orange}).outputs[0],1.52,4.126))
    stats=[active,sizes['Point Count'],sizes['Edge Count'],sizes['Face Count'],face,count]
    for i,v in enumerate(stats):
        value=number(g,v)
        if i==4:value=g.switch('STRING',picked,'-',value)
        a=g.call('B2_Text',{0:value,1:orange if i==0 else white}).outputs[0]
        # Attach the numeric source to the live glyphs for inspection and regression tests.
        a=g.store(g.store(a,'b2_metric',i+1),'b2_readout',v)
        parts.append(translate(g,a,7.65,-.95-i*.45))
    g.finish({'Geometry':g.join(*parts)})

    g=Graph('B2_Display',dict(**GEO,**{'Pixel Preview':'BOOLEAN','Model Only':'BOOLEAN'}),GEO)
    s=g.call('B2_Command_Read',{0:g.i[0]}).outputs
    view=g.call('B2_Render',{k:s[k] for k in SCENE}).outputs[0]
    pixel=g.call('B2_Pixels',{k:s[k] for k in SCENE}).outputs[0]
    view=g.switch('GEOMETRY',g.i['Pixel Preview'],view,pixel)
    ui=g.call('B2_UI',{k:s[k] for k in ('Geometry','Active','Count','Axis')}).outputs[0]
    screen=g.join(view,ui)
    t=g.finish({'Geometry':g.switch('GEOMETRY',g.i['Model Only'],screen,s['Geometry'])})
    option=t.interface.items_tree['Pixel Preview']
    option.force_non_field=True
    option.description='Rasterize triangle coverage and resolve depth in Geometry Nodes at 136 by 100'
    option=t.interface.items_tree['Model Only']
    option.force_non_field=True
    option.description='Expose only the unprojected source meshes. Apply to an independent duplicate for export'
    t.is_modifier=True
    return t
