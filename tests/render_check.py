"""Blender dependency graph checks for the camera, clipping and raycasting.

Run with --factory-startup to build the renderer, or load a project and check
the shipped groups in place. Temporary modifiers never touch the real carrier.
"""
import math
import sys
from math import cos, sin
from pathlib import Path

import bpy
from mathutils import Vector

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
from src.nodes import Graph, CFG
from src import renderer as r

CORNERS = [(-1,-1,-1), (1,-1,-1), (1,1,-1), (-1,1,-1),
           (-1,-1,1), (1,-1,1), (1,1,1), (-1,1,1)]
QUADS = [(0,3,2,1), (4,5,6,7), (0,1,5,4), (1,2,6,5), (2,3,7,6), (3,0,4,7)]
DEFAULT = (CFG['yaw'], CFG['pitch'], CFG['distance'])
EPS = 1e-5


def reference(point, settings):
    yaw, pitch, distance = settings
    # Inverse orbit using successive Z and X rotations rather than GN's basis.
    x, y, z = point
    right = cos(yaw) * x + sin(yaw) * y
    flat = -sin(yaw) * x + cos(yaw) * y
    up = sin(pitch) * flat + cos(pitch) * z
    depth = distance + cos(pitch) * flat - sin(pitch) * z
    x = r.CX + r.FOCAL * right / depth
    y = r.CY + r.FOCAL * up / depth
    return Vector((x, y, .021 + .092 * r.NEAR / depth))


def render_fixture():
    g = Graph('T12–15 probe', dict(**r.SCENE, X='FLOAT', Y='FLOAT'), r.GEOM)
    scene = {key:g.i[key] for key in r.SCENE}
    geo = g.call('B2_Render', scene).outputs[0]
    hit = g.call('B2_Pick', dict(**scene, X=g.i['X'], Y=g.i['Y'])).outputs
    for key in ('Face', 'Object'):
        geo = g.store(geo, 'probe_' + key, hit[key])
    return g.finish(dict(Geometry=geo))


def in_bounds(mesh):
    assert len(mesh.vertices) > 0
    for v in mesh.vertices:
        x, y, z = v.co
        assert r.X0-EPS <= x <= r.X1+EPS and r.Y0-EPS <= y <= r.Y1+EPS and .01-EPS <= z < .12, tuple(v.co)


def surface(mesh):
    return [mesh.vertices[i].co.copy() for p in mesh.polygons if len(p.vertices)==3 for i in p.vertices]


def evaluate_tests(obj, modifier):
    results = {}
    def passed(test, detail):
        results[test] = detail
        print('PASS', test, detail)

    def fixture(verts, faces, owner):
        mesh = obj.data
        mesh.clear_geometry()
        mesh.from_pydata(verts, [], faces)
        mesh.update()
        for name, values, domain in [('b2_object', owner, 'POINT'), ('b2_selected', [0]*len(faces), 'FACE')]:
            if name not in mesh.attributes:
                mesh.attributes.new(name, 'INT', domain)
            mesh.attributes[name].data.foreach_set("value", values)

    fields = {s.name:s.identifier for s in modifier.node_group.interface.items_tree if s.in_out=='INPUT'}
    def evaluate(camera=DEFAULT, x=r.CX, y=r.CY):
        for key, v in zip(('Yaw','Pitch','Distance','X','Y'), (*camera,x,y)):
            modifier[fields[key]] = float(v)
        modifier[fields['Active']] = 1
        obj.update_tag()
        mesh = obj.evaluated_get(bpy.context.evaluated_depsgraph_get()).data
        in_bounds(mesh)
        return mesh

    def pick(camera=DEFAULT, x=r.CX, y=r.CY):
        mesh = evaluate(camera,x,y)
        return tuple(mesh.attributes['probe_'+key].data[0].value for key in ('Object','Face'))

    fixture(CORNERS, QUADS, [1]*8)
    camera = bpy.context.scene.camera
    outer = camera.matrix_world.copy() if camera else None
    yaw, pitch, dist = DEFAULT
    mesh = evaluate()
    initial = surface(mesh)
    assert len(initial) == 18
    for name in ['Active','Grid','X axis','Y axis']:
        faces = [p for p in mesh.polygons if mesh.materials[p.material_index].name=='B2 · '+name]
        assert faces and all(p.area>0 for p in faces), name
    for settings in ((yaw+.3,pitch,dist), (yaw,pitch,dist-1)):
        assert (surface(evaluate(settings))[0]-initial[0]).length > .01
    assert [tuple(v.co) for v in obj.data.vertices] == CORNERS
    assert not camera or camera.matrix_world == outer
    passed("T12", "Orbit and zoom move projected polygons independently. Input vertices and host camera unchanged.")

    errors = []
    for settings in (DEFAULT, (-.37,.7,9), (2.12,-.19,11)):
        actual = surface(evaluate(settings))
        expected = [reference(p,settings) for p in CORNERS]
        assert len(actual)==18
        # All but the one hidden corner are visible at these poses.
        assert sum(min((q-p).length for q in actual)<EPS for p in expected)==7
        errors.extend(min((q-p).length for q in expected) for p in actual)
    assert max(errors)<EPS
    passed("T13", f"Three camera poses, {len(errors)} triangle corners, max XYZ error {max(errors):.3g}.")

    for settings in ((0.,0.,4.), (.7,.6,4.), (3.2,-1.38,24.), (0.,0.,1.55)):
        evaluate(settings)
    # One slanted face crosses the near plane at y=-0.1, x=-0.05.
    fixture([(-.1,-.2,-.1), (.1,.2,-.1), (.1,.2,.1), (-.1,-.2,.1)], [(0,1,2,3)], [1]*4)
    clipped = surface(evaluate((0.,0.,.6)))
    assert len(clipped)==6, clipped
    assert abs(min(q.x for q in clipped)-(r.CX-1))<EPS
    assert abs(max(q.y for q in clipped)-(r.CY+2))<EPS
    # A quad spanning all four boundaries must still cover the whole viewport.
    fixture([(-8,0,-8), (8,0,-8), (8,0,8), (-8,0,8)], [(0,1,2,3)], [1]*4)
    clipped = surface(evaluate((0.,0.,8)))
    for x in [r.X0,r.X1]:
        for y in [r.Y0,r.Y1]:
            assert min(math.hypot(q.x-x,q.y-y) for q in clipped) < EPS
    passed("T14", "Finite bounded strokes and faces at zoom extremes. Near-plane intersections and all four screen corners verified.")

    # Deliberately store the farther cube first.
    fixture([(x,y+3,z) for x,y,z in CORNERS]+CORNERS,
            QUADS+[tuple(i+8 for i in q) for q in QUADS], [1]*8+[2]*8)
    assert pick((0.,0.,8.)) == (2,8)
    assert pick((math.pi,0.,8.)) == (1,4)
    assert pick(DEFAULT,r.X0+.2,r.Y1-.2) == (0,-1)
    assert pick(DEFAULT,r.X0-1,r.Y1+.1) == (0,-1)
    for i in (1,2,3):
        p = sum((Vector(CORNERS[k]) for k in QUADS[i]), Vector()) / 4
        xy = reference(p,DEFAULT)
        assert pick(DEFAULT,xy.x,xy.y)==(2,i+6), (i,pick(DEFAULT,xy.x,xy.y))
    # With the eye inside the near cube, the second cube remains visible.
    assert pick((0.,0.,.7)) == (1,2)
    fixture([], [], [])
    assert pick()==(0,-1)
    passed("T15", "Two overlapping cubes from opposite views, three face centers, miss, out of bounds and empty scene.")
    return results


def run():
    if 'B2_Render' not in bpy.data.node_groups:
        r.build()
    tree = render_fixture()
    mesh = bpy.data.meshes.new('Projection fixture')
    obj = bpy.data.objects.new('Projection fixture', mesh)
    bpy.context.scene.collection.objects.link(obj)
    try:
        modifier = obj.modifiers.new('Native render probe', 'NODES')
        modifier.node_group = tree
        return evaluate_tests(obj, modifier)
    finally:
        bpy.data.objects.remove(obj, do_unlink=True)
        bpy.data.meshes.remove(mesh)
        bpy.data.node_groups.remove(tree)


if __name__ == '__main__':
    run()
