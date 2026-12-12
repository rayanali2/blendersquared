"""Physical terminal and live Geometry Nodes screen for the first computer slice."""
import bpy
from src.nodes import Graph
from src.shell import Mesh, monitor, icon, material
from src.renderer import SCENE

BUTTONS = [
    dict(cmd=i+1, x=-6.125, y=y, w=3.26, h=.645)
    for i, y in enumerate((2.48, 1.73, .98, .23))
] + [
    dict(cmd=5, x=-6.125, y=-.77, w=3.26, h=.73),
    dict(cmd=6, x=-.425, y=-3.245, w=7.15, h=.73),
]

TEXT, MUTED, DIM = 'EEF3F9', 'B6C1D3', '94A5BE'
PANEL, WELL, RULE, STRIP = '222934', '181E28', '3B4656', '141A23'
BLUE, MINT, ORANGE, RED = 'A2BCFF', '7AE9CB', 'FFB166', 'FF908A'
GEO = dict(Geometry='GEOMETRY')
PROMPTS = ('Cube / Grow', 'Cube / Subdivide', 'Sphere / Grow', 'Sphere / Subdivide')
TRACE_Y = (1.97, 1.37, .77, .17)
BYTE_X = (4.14, 5.18, 6.22, 7.26)
PC_X, OP_X, SCORE_X, TOKEN_X = 4.48, 5.06, 5.87, 6.44
LEFT = -7.71
RIGHT = 7.72
VIEW_X = -.425
VIEW_Y = .1125


def stage():
    scene = bpy.context.scene
    scene.world = bpy.data.worlds.new('Night desk')
    scene.world.color = (.022, .033, .059)
    scene.render.engine = 'BLENDER_WORKBENCH'
    scene.render.resolution_x = 2240
    scene.render.resolution_y = 1520
    scene.render.resolution_percentage = 100
    scene.view_settings.view_transform = 'Standard'
    scene.render.image_settings.file_format = 'PNG'
    scene.render.filepath = '//preview.png'
    camera = bpy.data.cameras.new('Orthographic display')
    lens = bpy.data.objects.new('Monitor camera', camera)
    scene.collection.objects.link(lens)
    scene.camera = lens
    lens.location = (0, -.80, 28)
    camera.type = 'ORTHO'
    camera.ortho_scale = 17.95
    lens.hide_select = True

    def flat(s):
        s.light = 'FLAT'
        s.color_type = 'MATERIAL'
        s.background_type = 'WORLD'
        s.show_object_outline = s.show_shadows = False
        s.show_specular_highlight = s.show_cavity = False

    flat(scene.display.shading)
    for area in bpy.context.screen.areas:
        if area.type == 'PROPERTIES':
            area.spaces.active.context = 'MODIFIER'
        elif area.type == 'VIEW_3D':
            space = area.spaces.active
            space.shading.type = 'SOLID'
            flat(space.shading)
            space.overlay.show_overlays = False
            space.show_gizmo = space.show_region_toolbar = space.show_region_ui = False
            space.clip_start = .05
            space.clip_end = 100
            rv = space.region_3d
            rv.view_location = (0, -.8, 0)
            rv.view_rotation = (1, 0, 0, 0)
            rv.view_distance = 14.2
            rv.view_perspective = 'ORTHO'


def bezel():
    hardware = bpy.data.collections.new('Display • chassis and stand')
    c = bpy.data.collections.new('Interface • fixed labels and chrome')
    bpy.context.scene.collection.children.link(hardware)
    bpy.context.scene.collection.children.link(c)
    monitor(hardware)
    details = Mesh()
    # Perforated lower fascia, vented side plates and the inset pedestal badge.
    for side in (-1, 1):
        for i in range(24):
            for row in (-1, 1):
                details.dot('343C47', .174, side*(4.59+i*.093), -4.692+row*.038, .021, 8)
        for i in range(18):
            y = 3.63-i*.153
            ids = details.vertices([(side*8.43,y+v,z) for v,z in
                                    ((0,-.46),(.057,-.46),(.057,-.10),(0,-.10))])
            details.face('263143',ids if side>0 else ids[::-1])
    details.rect('53657C', -.836, 0, -5.942, .744, .151, .064)
    for i in range(7):
        details.rect('B7C6D9', -.827, (i-3)*.082, -5.942, .034, .07, .012)
    details.finish('Terminal • grilles and trim', hardware)
    m = Mesh()
    m.rect('343D4C', 0., 0, 0, 16, 9)
    # Panels are coplanar with no overlap. The model is entirely behind the chrome.
    m.rect(PANEL, .13, -6.125, -.085, 3.75, 7.41)
    m.rect(PANEL, .13, 5.7, -.085, 4.6, 7.41)
    m.rect(WELL, .13, VIEW_X, 3.2725, 7.65, .695)
    m.rect(WELL, .13, VIEW_X, -3.245, 7.65, 1.09)
    for x in (-4.25, 3.4):
        m.rect(STRIP, .14, x, -.085, .025, 7.41)
    m.rect(STRIP, .14, 0, 4.06, 16, .88)
    m.rect(STRIP, .14, 0, -4.145, 16, .71)
    # Processor mark with a recessed die.
    x, y = -7.48, 4.06
    m.rect(BLUE, .153, x, y, .385, .385, .07)
    m.rect(STRIP, .157, x, y, .247, .247, .035)
    m.rect(MINT, .161, x, y, .128, .128, .012)
    for d in (-1, 1):
        for k in (-.107, 0, .107):
            m.rect(BLUE, .154, x+k, y+d*.232, .039, .079, .012)
            m.rect(BLUE, .154, x+d*.232, y+k, .079, .039, .012)
    m.label('Blender²', -7.03, y, .441, TEXT)
    m.label('Computer', -5.27, y, .441, BLUE)
    m.rect(RULE, .156, -3.04, y, .014, .40)
    m.label('Tiny language model', -2.76, y, .308, MUTED)
    # A small node-link diagram at the right of the masthead.
    for dy in (-.118, .118):
        m.stroke(MINT, .158, .024, [(4.74,y+dy), (5.012,y)])
        m.dot(MINT, .162, 4.74, y+dy, .063)
    m.dot(MINT, .162, 5.012, y, .068)
    m.label('Geometry Nodes', 5.24, y, .318, TEXT)

    m.label('Prompt presets', LEFT, 3.268, .341, TEXT)
    for i, label in enumerate(PROMPTS):
        b = BUTTONS[i]
        x, y, w, h = (b[k] for k in ('x','y','w','h'))
        m.rect('465165', .144, x, y, w, h, .085)
        m.rect('303A49', .15, x, y, w-.02, h-.02, .079)
        icon(m, 20 if i >= 2 else 2, -7.445, y, BLUE)
        m.label(label, -7.17, y, .292, TEXT)
    b = BUTTONS[4]
    x, y, w, h = (b[k] for k in ('x','y','w','h'))
    m.rect(BLUE, .15, x, y, w, h, .085)
    m.flat(STRIP, .16, [(x-.56,y+.122), (x-.56,y-.122), (x-.361,y)])
    m.label('Boot', x-.24, y, .37, STRIP)
    m.rect(RULE, .153, -6.125, -1.434, 3.25, .015)
    m.label('Mesh data', LEFT, -1.79, .326, TEXT)
    for i, caption in enumerate(('Vertices','Faces','X width','Scale')):
        m.label(caption, LEFT, -2.235-.383*i, .286, MUTED)

    m.label('Installed app', -3.98, 3.268, .323, TEXT)
    m.label('Firmware trace', 3.676, 3.268, .341, TEXT)
    m.rect(WELL, .145, 5.7, 2.644, 4.59, .468)
    for label, x in [('STEP',3.847), ('PC',PC_X), ('OP',OP_X), ('SCORE',SCORE_X)]:
        m.label(label, x, 2.644, .215, MUTED, 'CENTER', spacing=1.07)
    m.label('TOKEN', TOKEN_X, 2.644, .215, MUTED, spacing=1.07)
    for y in TRACE_Y:
        m.rect(RULE, .144, 5.7, y-.3, 4.12, .011)
    m.label('Instructions', 3.676, -.563, .287, MUTED)
    m.label('Status', 3.676, -1.06, .287, MUTED)
    m.rect(RULE, .144, 5.7, -1.461, 4.12, .015)
    m.label('Program bytes', 3.676, -1.877, .326, TEXT)
    for i, x in enumerate(BYTE_X):
        m.rect('465468', .145, x, -2.698, .874, .895, .098)
        m.rect(WELL, .15, x, -2.698, .85, .871, .089)
        m.label(('Begin','Shape','Action','End')[i], x, -3.412, .246, MUTED, 'CENTER')
    y = -4.145
    m.rect('364254', .15, -7.433, y, .573, .417, .055)
    m.label('F3', -7.433, y, .287, TEXT, 'CENTER')
    m.label('BC Click', -6.989, y, .303, BLUE)
    m.rect(RULE, .15, -5.562, y, .014, .312)
    m.label('Arm before each click', -5.34, y, .284, MUTED)
    m.label('Choose a prompt, boot, then use the generated button.', RIGHT, y, .28, TEXT, 'RIGHT')
    m.finish('Terminal • prompts and labels', c)


def ui_parts():
    for anchor in ('LEFT', 'RIGHT', 'CENTER'):
        g = Graph('BC_Text_'+anchor, dict(Text='STRING', Size='FLOAT', Ink='MATERIAL'), GEO)
        curves = g.node('GeometryNodeStringToCurves', {'String':g.i[0], 'Size':g.i[1]},
                        align_x=anchor, align_y='MIDDLE').outputs[0]
        real = g.node('GeometryNodeRealizeInstances',{0:curves}).outputs[0]
        faces = g.node('GeometryNodeFillCurve',{0:real},mode='TRIANGLES').outputs[0]
        g.finish(dict(Geometry=g.node('GeometryNodeSetMaterial',{0:faces,2:g.i[2]}).outputs[0]))
    g = Graph('BC_Rounded_Rect', dict(Width='FLOAT',Height='FLOAT',Ink='MATERIAL'), GEO)
    curve = g.node('GeometryNodeCurvePrimitiveQuadrilateral',{0:g.i[0],1:g.i[1]}).outputs[0]
    rounding = g.node('GeometryNodeFilletCurve',{'Curve':curve,'Radius':.08}).outputs[0]
    fill = g.node('GeometryNodeFillCurve',{0:rounding},mode='NGONS').outputs[0]
    g.finish(dict(Geometry=g.node('GeometryNodeSetMaterial',{0:fill,2:g.i[2]}).outputs[0]))


def pick(g, value, labels, fallback='?'):
    text = fallback
    for code, label in labels.items():
        text = g.switch('STRING',g.cmp('EQUAL',value,code),text,label)
    return text


def number(g, val, precision=None):
    if precision is None:
        return g.node('FunctionNodeValueToString',{0:val},data_type='INT').outputs[0]
    return g.node('FunctionNodeValueToString',{0:val,1:precision},data_type='FLOAT').outputs[0]


def place(g, geo, x, y, z):
    pos = (x,y,z) if isinstance(y,(float,int)) else g.xyz(x,y,z)
    return g.node('GeometryNodeTransform',{0:geo,'Translation':pos}).outputs[0]


def text(g, value, x, y, size, ink, align='RIGHT', metric=0, raw=0):
    color = material(ink) if isinstance(ink,str) else ink
    geo = g.call('BC_Text_'+align,{0:value,1:size,2:color}).outputs[0]
    if metric:
        geo = g.store(g.store(geo, 'bc_metric', metric), 'bc_readout', raw)
    return place(g,geo,x,y,.198)


def box(g, btn, color, z=.154, pad=0, y=None):
    geo = g.call('BC_Rounded_Rect',{0:btn['w']-pad,1:btn['h']-pad,2:color}).outputs[0]
    return place(g,geo,btn['x'],btn['y'] if y is None else y,z)


def state(g, name):
    return g.sample(g.i[0],g.attr('bc_'+name))


def prompt_group():
    g = Graph('BC_Prompt_Highlight',GEO,GEO)
    p,a = state(g,'p'),state(g,'a')
    valid = True
    for val in (p,a):
        valid = g.bool('AND',valid,g.bool('OR',g.cmp('EQUAL',val,0),g.cmp('EQUAL',val,1)))
    idx = g.math('ADD',g.math('MULTIPLY',2,p),a)
    y = g.math('SUBTRACT',BUTTONS[0]['y'],g.math('MULTIPLY',.75,idx))
    band = g.join(box(g,BUTTONS[0],material(BLUE),y=y),
                  box(g,BUTTONS[0],material('364F7B'),.157,.038,y))
    active = g.node('GeometryNodeSwitch',{0:valid,2:band},input_type='GEOMETRY').outputs[0]
    g.finish(dict(Geometry=active))


def trace_group():
    g = Graph('BC_Trace_Row',dict(Step='INT',PC='INT',Score='INT',Byte='INT',Index='INT',Opcode='INT'),GEO)
    step,pc,score,token,idx = g.i[:5]
    valid = g.cmp('GREATER_THAN',step,0)
    def show(v):
        return g.switch('STRING',valid,'-',v)
    name = pick(g,token,{0:'BOS',1:'APP_BEGIN',2:'CUBE',3:'SPHERE',4:'GROW',5:'SUBDIVIDE',6:'APP_END'})
    color = g.switch('MATERIAL',g.bool('OR',g.cmp('EQUAL',idx,1),g.cmp('EQUAL',idx,2)),
                     material(MUTED),material(MINT))
    pieces = [
        text(g,show(number(g,step)),3.847,0,.275,MUTED,'CENTER'),
        text(g,show(number(g,pc)),PC_X,0,.275,TEXT,'CENTER'),
        text(g,show(pick(g,g.i['Opcode'],{11:'EMIT'})),OP_X,0,.241,BLUE,'CENTER'),
        text(g,show(number(g,score)),SCORE_X,0,.278,TEXT,'CENTER'),
        text(g,show(name),TOKEN_X,0,.249,color,'LEFT'),
    ]
    g.finish(dict(Geometry=g.join(*pieces)))
    g = Graph('BC_Trace_Display', GEO, GEO)
    rows = []
    for i in range(4):
        step, pc, score, byte = [state(g, key+str(i)) for key in ('step','pc','r','t')]
        row = g.call('BC_Trace_Row',{0:step,1:pc,2:score,3:byte,4:i,5:state(g,'op'+str(i))}).outputs[0]
        rows.append(place(g,row,0,TRACE_Y[i],0))
        code = g.switch('STRING',g.cmp('GREATER_THAN',step,0),'-',number(g,byte))
        rows.append(text(g,code,BYTE_X[i],-2.698,.541,MINT if i in (1,2) else TEXT,'CENTER',7+i,byte))
    error = state(g,'error')
    steps = state(g,'steps')
    status = pick(g,error,{0:g.switch('STRING',g.cmp('GREATER_THAN',steps,0),'Waiting for boot','Halted'),
                          1:'Invalid prompt',2:'CPU fault',3:'Invalid byte count',4:'Invalid program'},'Fault')
    color = g.switch('MATERIAL',g.cmp('EQUAL',error,0),material(RED),material(MINT))
    rows += [text(g,number(g,steps),RIGHT,-.563,.31,TEXT,metric=5,raw=steps),
             text(g,status,RIGHT,-1.06,.299,color,metric=6,raw=error)]
    g.finish(dict(Geometry=g.join(*rows)))


def app_group():
    g = Graph('BC_Installed_App',dict(**GEO,Model='GEOMETRY'),GEO)
    action = state(g,'action')
    shape = state(g,'shape')
    valid = g.bool('OR',g.cmp('EQUAL',action,4),g.cmp('EQUAL',action,5))
    title = g.switch('STRING',valid,'No app',pick(g,shape,{2:'Cube',3:'Icosphere'}))
    pieces = [text(g,title,3.118,3.268,.316,ORANGE)]
    b = BUTTONS[5]
    # The same parsed action both shows and names this runtime-generated control.
    color = g.switch('MATERIAL',valid,material(RULE),material(MINT))
    caption = pick(g,action,{4:'Grow',5:'Subdivide'},'Boot to install an app')
    ink = g.switch('MATERIAL',valid,material(MUTED),material(STRIP))
    pieces.append(box(g,b,color))
    pieces.append(text(g,caption,b['x'],b['y'],.373,ink,'CENTER',4,action))
    model = g.i['Model']
    counts = g.node('GeometryNodeAttributeDomainSize',{0:model}).outputs
    bounds = g.node('GeometryNodeBoundBox',{0:model}).outputs
    extent = g.vec('SUBTRACT',bounds['Max'],bounds['Min'])
    width, _, height = g.node('ShaderNodeSeparateXYZ',{0:extent}).outputs
    # Both unit-radius icospheres and side-two cubes span two units along Z.
    for i,val in enumerate((counts['Point Count'],counts['Face Count'],width,g.math('DIVIDE',height,2))):
        raw = val if i<2 else g.math('ROUND',g.math('MULTIPLY',val,1000))
        value = number(g,val,None if i<2 else 3)
        value = g.switch('STRING',valid,'-',value)
        pieces.append(text(g,value,-4.553,-2.235-.383*i,.303,TEXT if i<2 else ORANGE,metric=(1,2,3,11)[i],raw=raw))
    g.finish(dict(Geometry=g.join(*pieces)))


def build():
    stage()
    bezel()
    ui_parts()
    prompt_group()
    trace_group()
    app_group()
    g = Graph('BC_Screen',GEO,GEO)
    src = g.i[0]
    s = g.call('B2_Command_Read',{0:src}).outputs
    view = g.call('B2_Render',{k:s[k] for k in SCENE}).outputs[0]
    view = g.node('GeometryNodeTransform',{0:view,'Translation':(VIEW_X+.375,VIEW_Y,0),
                  'Scale':(.75,.75,1)},'Fit live perspective inside the terminal').outputs[0]
    layers = [view,g.call('BC_Prompt_Highlight',{0:src}).outputs[0],
              g.call('BC_Trace_Display',{0:src}).outputs[0],
              g.call('BC_Installed_App',{0:src,1:s['Geometry']}).outputs[0]]
    tree = g.finish(dict(Geometry=g.join(*layers)))
    tree.is_modifier = True
    return tree
