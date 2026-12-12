"""Optional 136 × 100 native scan conversion of the inner model.

Each projected triangle emits a bounded set of candidate fragments. Coverage
and inverse-depth interpolation happen in nodes before the display quads exist.
"""
from src.nodes import Graph
from src import renderer as r

W, H, LIMIT = 136, 100, 400000
DX, DY = (r.X1-r.X0)/W, (r.Y1-r.Y0)/H


def components(g, p):
    return g.node("ShaderNodeSeparateXYZ", {0:p}).outputs


def abc(g):
    return [g.attr("b2_"+key, "FLOAT_VECTOR") for key in "abc"]


def boxes():
    g = Graph('B2_PixelBounds', r.GEOM, dict(**r.GEOM, Count='FLOAT'))
    geo = g.node('GeometryNodeMeshToPoints', {0:g.i[0]}, mode='FACES').outputs[0]
    a, b, c = abc(g)
    v, m = g.vec, g.math

    def corner(op):
        ext = components(g, v(op, a, v(op,b,c)))
        def index(i, origin, step, n):
            raw = m('FLOOR', m('DIVIDE', m('SUBTRACT',ext[i],origin),step))
            return m('MAXIMUM',0,m('MINIMUM',n-1,raw))
        return index(0,r.X0,DX,W), index(1,r.Y0,DY,H)

    x, y = corner("MINIMUM")
    u, v = corner("MAXIMUM")
    width = m("ADD",1,m("SUBTRACT",u,x))
    count = m("MULTIPLY",width,m("ADD",1,m("SUBTRACT",v,y)))
    for name, value in (("px_x",x),("px_y",y),("px_width",width),("px_count",count)):
        geo = g.store(geo,name,value)
    total = g.node('GeometryNodeAttributeStatistic',{'Geometry':geo,'Attribute':g.attr('px_count')},
                   'Candidate fragments before allocation',domain='POINT').outputs['Sum']
    g.finish(dict(Geometry=geo, Count=total))


def coverage():
    g = Graph('B2_Coverage', dict(**r.GEOM,Active='INT'), r.GEOM)
    v,m = g.vec,g.math
    candidates,index = g.node("GeometryNodeDuplicateElements",
        {0:g.i[0], 'Amount':g.attr('px_count')},'One sample per bounding-box cell',domain='POINT').outputs
    width = g.attr('px_width')
    x = m('ADD',g.attr('px_x'),m('MODULO',index,width))
    y = m('ADD',g.attr('px_y'),m('FLOOR',m('DIVIDE',index,width)))
    cell = m('ADD',x,m('MULTIPLY',W,y))
    px = m('ADD',r.X0+DX/2,m('MULTIPLY',x,DX))
    py = m('ADD',r.Y0+DY/2,m('MULTIPLY',y,DY))
    p = g.xyz(px,py,0)
    a,b,c = abc(g)

    def cross(x,y):
        return components(g,v('CROSS_PRODUCT',x,y))[2]

    def edge(x,y):
        return cross(v('SUBTRACT',y,x),v('SUBTRACT',p,x))

    area = cross(v('SUBTRACT',b,a),v('SUBTRACT',c,a))
    covered = m('GREATER_THAN',area,1e-10)
    z = 0.
    border = False
    # Polygon fans have an exterior BC edge. CA and AB only bound the
    # polygon on its last and first triangle respectively.
    for x1,x2,opposite,outer in ((b,c,a,True),(c,a,b,g.attr('px_last')),(a,b,c,g.attr('px_first'))):
        signed = edge(x1,x2)
        weight = m('DIVIDE',signed,area)
        covered = g.bool('AND',covered,m('GREATER_THAN',weight,-1e-5))
        z = m('ADD',z,m('MULTIPLY',weight,components(g,opposite)[2]))
        close = m('LESS_THAN',signed,m('MULTIPLY',DX*1.08,v('DISTANCE',x1,x2)))
        border = g.bool('OR',border,g.bool('AND',close,outer))

    active = g.cmp('EQUAL',g.attr('b2_object'),g.i['Active'])
    ink = g.switch('INT',g.bool('AND',active,border),g.attr('b2_shade'),6)
    geo = g.store(candidates,'px_id',m('ADD',cell,1))
    geo = g.store(geo,'px_ink',ink)
    geo = g.store(geo,'px_inside',covered,'BOOLEAN')
    geo = r.put(g,geo,g.xyz(px,py,z))
    geo = g.node('GeometryNodeSeparateGeometry',{0:geo,1:g.attr('px_inside','BOOLEAN')},
                 'Covered pixel centers',domain='POINT').outputs[0]
    g.finish(dict(Geometry=geo))


def resolve():
    g = Graph('B2_DepthResolve', r.GEOM, r.GEOM)
    depth = components(g,g.pos)[2]
    geo = g.node('GeometryNodeSortElements', {0:g.i[0],'Sort Weight':g.math('MULTIPLY',-1,depth)},
                 'Largest reciprocal depth first',domain='POINT').outputs[0]
    rank = g.node('GeometryNodeAccumulateField', {0:1,1:g.attr('px_id')},
                  'Earlier fragments at this pixel',domain='POINT',data_type='INT').outputs['Trailing']
    winners = g.node('GeometryNodeSeparateGeometry',{0:geo,1:g.cmp('EQUAL',rank,0)},
                     'Keep the nearest fragment only',domain='POINT').outputs[0]
    unit = g.node("GeometryNodeMeshGrid",{0:DX,1:DY,2:2,3:2}).outputs[0]
    quads = r.instance(g,winners,unit)
    quads = r.palette(g,quads,g.attr('px_ink'),[
        ('Pixel shadow','667184'),('Pixel graphite','7D8CA2'),('Pixel slate','96A6BA'),
        ('Pixel silver','B2C1D1'),('Pixel highlight','D4DCE6'),('Pixel face','FFA86D'),
        ('Pixel outline','FF932F')])
    g.finish(dict(Geometry=quads))


def build():
    boxes()
    coverage()
    resolve()
    g = Graph('B2_Pixels',r.SCENE,r.GEOM)
    frame = r.call_camera(g)
    grid = g.call('B2_Grid',frame).outputs[0]
    faces = g.call('B2_Shade', dict(Geometry=g.i['Geometry'], **frame)).outputs[0]
    screen = g.call('B2_Frustum', dict(Geometry=faces, **frame)).outputs[0]
    local = g.node('GeometryNodeCurveOfPoint', {0:g.index}).outputs['Index in Curve']
    size = g.node('GeometryNodeSplineLength').outputs['Point Count']
    screen = g.store(screen,'px_first',g.cmp('EQUAL',local,1))
    screen = g.store(screen,'px_last',g.cmp('EQUAL',local,g.math('SUBTRACT',size,2)))
    triangles = g.call("B2_Fill", {0:screen}).outputs[0]
    bounds,count = g.call("B2_PixelBounds",{0:triangles}).outputs[:2]
    samples = g.call("B2_Coverage",{0:bounds,1:g.i['Active']}).outputs[0]
    image = g.call("B2_DepthResolve",{0:samples}).outputs[0]
    fallback = g.call('B2_Render',{k:g.i[k] for k in r.SCENE}).outputs[0]
    output = g.switch('GEOMETRY',g.math('GREATER_THAN',count,LIMIT),g.join(grid,image),fallback)
    output.node.label = 'Vector fallback above 400k candidates'
    return g.finish(dict(Geometry=output))
