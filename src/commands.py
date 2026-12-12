"""Compile atomic Geometry Nodes transitions for the single editable carrier.

Group inputs are the source mesh, one command number, and an optional object ID
or current face index. The single isolated point never enters an edit operation.
"""
from math import radians
from src.nodes import CFG, Graph

GEO = {"Geometry":"GEOMETRY"}
META = {"Active":"INT", "Axis":"INT", "Count":"INT", "Next":"INT",
        "Yaw":"FLOAT", "Pitch":"FLOAT", "Distance":"FLOAT"}
CAM = {k:META[k] for k in ("Yaw", "Pitch", "Distance")}
RESET = {"Active":1, "Axis":0, "Count":1, "Next":2, **{k:CFG[k.lower()] for k in CAM}}


def size(g, mesh):
    return g.node("GeometryNodeAttributeDomainSize", {0:mesh}).outputs


def integer(g, op, a, b):
    return g.node("FunctionNodeIntegerMath", {0:a,1:b}, operation=op).outputs[0]


def read_write():
    g = Graph("B2_Command_Read", GEO, {**GEO,**META})
    layers = g.node("GeometryNodeSeparateGeometry", {
        "Geometry":g.i["Geometry"], "Selection":g.cmp("EQUAL",g.attr("b2_kind"),1)
    }, "Isolate state point", domain="POINT").outputs
    state = {}
    for key, kind in META.items():
        field = g.attr("b2_"+key.lower(), kind)
        state[key] = g.sample(layers["Selection"],field,typ=kind)
    g.finish({"Geometry":layers["Inverted"], **state})

    g = Graph("B2_Command_Write", {**GEO,**META}, GEO)
    sentinel = g.node("GeometryNodeMeshLine", {"Count":1}, "One metadata point").outputs[0]
    sentinel = g.store(sentinel,"b2_kind",1)
    sentinel = g.store(sentinel,"b2_object",0)
    for key,kind in META.items():
        sentinel = g.store(sentinel,"b2_"+key.lower(),g.i[key],kind)
    g.finish({"Geometry":g.join(g.i["Geometry"],sentinel)})


def cube(g):
    return g.node("GeometryNodeMeshCube", {"Size":(2,2,2)}).outputs[0]


def owner(g, mesh, ident):
    return g.store(mesh,"b2_object",ident)


def mark(g, mesh, selected=0):
    return g.store(mesh,"b2_selected",selected,domain="FACE")


def initial():
    g = Graph("B2_Reset",{},GEO)
    first = mark(g,owner(g,cube(g),1))
    return g.finish({"Geometry":g.call("B2_Command_Write",{"Geometry":first,**RESET}).outputs[0]})


def separate(g, mesh, ident):
    sel = g.cmp("EQUAL", g.attr("b2_object"), ident)
    n = g.node("GeometryNodeSeparateGeometry", {"Geometry":mesh,"Selection":sel},
               "Isolate owner", domain="POINT")
    return n.outputs["Selection"], n.outputs["Inverted"]


def create():
    g = Graph("B2_Edit_Add", {**GEO,"Next":"INT","Active":"INT","Command":"INT"}, GEO)
    # A deterministic 4 x 4 placement cycle. The allocator itself never wraps.
    slot = integer(g,"MODULO",integer(g,"SUBTRACT",g.i["Next"],1),16)
    def axis(index):
        n = g.node("GeometryNodeIndexSwitch",data_type="FLOAT")
        n.index_switch_items.new()
        n.index_switch_items.new()
        g.set(n,{0:index, 1:0, 2:2.4, 3:-2.4, 4:4.8})
        return n.outputs[0]
    offset = g.xyz(axis(integer(g,"MODULO",slot,4)), axis(integer(g,"DIVIDE",slot,4)), 0)
    ico = g.node("GeometryNodeMeshIcoSphere",{"Radius":1,"Subdivisions":2}).outputs[0]
    primitive = g.switch("GEOMETRY",g.cmp("EQUAL",g.i["Command"],20),cube(g),ico)
    plane = g.node("GeometryNodeMeshGrid",{0:2.,1:2.,2:2,3:2}).outputs[0]
    primitive = g.switch("GEOMETRY",g.cmp("EQUAL",g.i["Command"],24),primitive,plane)
    source, _ = separate(g,g.i["Geometry"],g.i["Active"])
    clone = g.cmp("EQUAL",g.i["Command"],19)
    new = g.node("GeometryNodeSetPosition",{
        "Geometry":g.switch("GEOMETRY",clone,primitive,source),
        "Offset":g.switch("VECTOR",clone,offset,(2.4,0,0))
    }).outputs[0]
    new = owner(g,new,g.i["Next"])
    return g.finish({"Geometry":mark(g,g.join(g.i["Geometry"],new))})


def select():
    g = Graph("B2_Edit_Select", {**GEO,"Active":"INT","ID":"INT","By Face":"BOOLEAN"},
              {**GEO,"Active":"INT"})
    mesh, ident = g.i["Geometry"], g.i["ID"]
    # Each face's vertices have one common owner. Sample on FACE before changing
    # topology. Sample Index is unclamped: invalid indices return the default 0.
    hit = g.sample(mesh,g.attr("b2_object"),ident,domain="FACE")
    target = g.switch("INT",g.i["By Face"],ident,hit)
    owner_mesh, _ = separate(g,mesh,target)
    valid = g.cmp("GREATER_THAN",size(g,owner_mesh)["Point Count"],0)
    sel = g.bool("AND",g.i["By Face"],g.cmp("EQUAL",g.index,ident))
    result = g.switch("GEOMETRY",valid,mesh,mark(g,mesh,sel))
    return g.finish({"Geometry":result, "Active":g.switch("INT",valid,g.i["Active"],target)})


def transform():
    g = Graph("B2_Edit_Transform",{**GEO,"Active":"INT","Command":"INT","Axis":"INT"},GEO)
    mesh, cmd = g.i["Geometry"],g.i["Command"]
    selected = g.cmp("EQUAL",g.attr("b2_object"),g.i["Active"])
    pivot = g.node("GeometryNodeAttributeStatistic", {
        "Geometry":mesh,"Selection":selected,"Attribute":g.pos
    }, "Mean of selected vertices", domain="POINT", data_type="FLOAT_VECTOR").outputs["Mean"]
    rotation = g.node("ShaderNodeVectorRotate", {
        "Vector":g.pos,"Center":pivot,"Axis":(0,0,1),"Angle":radians(15)
    }, "Z +15°", rotation_type="AXIS_ANGLE").outputs[0]
    scale = g.switch("FLOAT",g.cmp("EQUAL",cmd,7),1/1.2,1.2)
    scaled = g.vec("ADD",pivot,g.vec("SCALE",g.vec("SUBTRACT",g.pos,pivot),scale))
    dx = g.switch("FLOAT",g.cmp("EQUAL",cmd,5),-0.5,0.5)
    direction = g.switch("VECTOR",g.cmp("EQUAL",g.i["Axis"],1),(1,0,0),(0,1,0))
    direction = g.switch("VECTOR",g.cmp("EQUAL",g.i["Axis"],2),direction,(0,0,1))
    moved = g.vec("ADD",g.pos,g.vec("SCALE",direction,dx))
    pos = g.switch("VECTOR",g.bool("OR",g.cmp("EQUAL",cmd,5),g.cmp("EQUAL",cmd,17)),scaled,moved)
    pos = g.switch("VECTOR",g.cmp("EQUAL",cmd,6),pos,rotation)
    result = g.node("GeometryNodeSetPosition",{
        "Geometry":mesh,"Selection":selected,"Position":pos}).outputs[0]
    return g.finish({"Geometry":result})


def topology():
    g = Graph("B2_Edit_Topology",{**GEO,"Active":"INT","Extrude":"BOOLEAN"},GEO)
    mesh, active = g.i["Geometry"],g.i["Active"]
    part, other = separate(g,mesh,active)
    selected = g.cmp("EQUAL",g.attr("b2_selected"),1)
    extrusion = g.node("GeometryNodeExtrudeMesh",{
        "Mesh":part,"Selection":selected,"Offset Scale":0.6,"Individual":False
    }, "0.6 along face normal",mode="FACES").outputs
    top = mark(g,extrusion["Mesh"],extrusion["Top"])
    sub = g.node("GeometryNodeSubdivideMesh", {"Mesh":part,"Level":1}).outputs[0]
    changed = g.switch("GEOMETRY",g.i["Extrude"],mark(g,sub),top)
    # Explicitly restore all new point IDs before recombining islands.
    combined = g.join(other,owner(g,changed,active))
    any_face = g.node("GeometryNodeAttributeStatistic",{
        "Geometry":part,"Attribute":selected
    }, "Require an active face for extrusion",domain="FACE").outputs["Max"]
    skip = g.bool("AND",g.i["Extrude"],g.cmp("LESS_THAN",any_face,0.5,typ="FLOAT"))
    return g.finish({"Geometry":g.switch("GEOMETRY",skip,combined,mesh)})


def camera():
    g = Graph("B2_Edit_Camera", {**CAM,"Command":"INT"},CAM)
    def change(key, forward, reverse, delta, lower=None, upper=None):
        step = g.switch("FLOAT",g.cmp("EQUAL",g.i["Command"],forward),0,delta)
        step = g.switch("FLOAT",g.cmp("EQUAL",g.i["Command"],reverse),step,-delta)
        value = g.math("ADD",g.i[key],step)
        if lower is not None:
            value = g.math("MINIMUM",upper,g.math("MAXIMUM",lower,value))
        return value
    return g.finish({"Yaw":change("Yaw",11,13,radians(15)),
                     "Pitch":change("Pitch",15,16,radians(10),radians(-80),radians(80)),
                     "Distance":change("Distance",12,14,-1,4,24)})


def budget():
    g = Graph("B2_Within_Budget", {**GEO,"Count":"INT"},{"Allowed":"BOOLEAN"})
    counts = size(g,g.i["Geometry"])
    v = g.cmp("LESS_EQUAL",counts["Point Count"],CFG["max_vertices"])
    f = g.cmp("LESS_EQUAL",counts["Face Count"],CFG["max_faces"])
    n = g.cmp("LESS_EQUAL",g.i["Count"],CFG["max_objects"])
    return g.finish({"Allowed":g.bool("AND",g.bool("AND",v,f),n)})


def build():
    read_write()
    reset = initial()
    add = create()
    pick = select()
    move = transform()
    edit = topology()
    view = camera()
    fits = budget()
    g = Graph("B2_ApplyCommand", {**GEO,"Command":"INT","ID":"INT"}, GEO)
    original, cmd = g.i["Geometry"], g.i["Command"]
    state = g.call("B2_Command_Read",{"Geometry":original}).outputs
    mesh, active = state["Geometry"],state["Active"]

    def match(*codes):
        def is_command(code):
            test=g.cmp("EQUAL",cmd,code)
            test.node.label=f"Command = {code}"
            return test
        yes = is_command(codes[0])
        for c in codes[1:]:
            yes = g.bool("OR",yes,is_command(c))
        return yes

    args = {"Geometry":mesh, "Active":active}
    selection = g.call(pick,{**args,"ID":g.i["ID"],"By Face":match(4)}).outputs
    addition = g.call(add,{**args,"Next":state["Next"],"Command":cmd}).outputs[0]
    cameras = g.call(view,{"Command":cmd,**{k:state[k] for k in CAM}}).outputs
    axis = g.switch("INT",match(21,22,23),state["Axis"],integer(g,"SUBTRACT",cmd,21))
    moved = g.call(move,{**args,"Command":cmd,"Axis":axis}).outputs[0]
    edited = g.call(edit,{**args,"Extrude":match(8)}).outputs[0]
    deleted = g.node("GeometryNodeDeleteGeometry", {
        "Geometry":mesh, "Selection":g.cmp("EQUAL",g.attr("b2_object"),active)
    }, "Remove active object",domain="POINT").outputs[0]

    # Branch switches are lazy. Only the chosen operation runs on this mesh.
    valid = g.cmp("GREATER_THAN",active,0)
    creating = g.bool("OR",match(2,20,24),g.bool("AND",valid,match(19)))
    selecting = match(3,4)
    removing = g.bool("AND",valid,match(10))
    result = g.switch("GEOMETRY",selecting,mesh,selection["Geometry"])
    result = g.switch("GEOMETRY",creating,result,addition)
    result = g.switch("GEOMETRY",match(5,6,7,17,18),result,moved)
    result = g.switch("GEOMETRY",g.bool("AND",valid,match(8,9)),result,edited)
    result = g.switch("GEOMETRY",removing,result,deleted)

    updated = g.switch("INT",selecting,active,selection["Active"])
    updated = g.switch("INT",creating,updated,state["Next"])
    updated = g.switch("INT",removing,updated,0)
    count = integer(g,"ADD",state["Count"],g.switch("INT",creating,0,1))
    count = integer(g,"SUBTRACT",count,g.switch("INT",removing,0,1))
    next_id = integer(g,"ADD",state["Next"],g.switch("INT",creating,0,1))
    packed = g.call("B2_Command_Write",{
        "Geometry":result, "Active":updated, "Axis":axis, "Next":next_id, "Count":count,
        **{k:cameras[k] for k in CAM}
    }).outputs[0]
    allowed = g.call(fits,{"Geometry":result,"Count":count}).outputs[0]
    commit = g.switch("GEOMETRY",allowed,original,packed)
    commit = g.switch("GEOMETRY",match(1),commit,g.call(reset).outputs[0])
    commit = g.switch("GEOMETRY",match(0),commit,original)
    tree = g.finish({"Geometry":commit})
    for socket in tree.interface.items_tree:
        if socket.name in ("Command","ID"):
            socket.force_non_field = True
    tree.is_modifier = True
    return tree
