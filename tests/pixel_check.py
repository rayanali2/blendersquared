"""Native coverage and depth tests for the optional 136 × 100 model rasterizer."""
from pathlib import Path
import statistics
import sys
from time import perf_counter

import bpy

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
from src import pixels as px, renderer as r
from tests.render_check import CORNERS, QUADS, DEFAULT, in_bounds


def run():
    if 'B2_Render' not in bpy.data.node_groups:
        r.build()
    tree = bpy.data.node_groups.get('B2_Pixels') or px.build()
    mesh = bpy.data.meshes.new('Pixel tests')
    obj = bpy.data.objects.new('Pixel tests', mesh)
    bpy.context.scene.collection.objects.link(obj)
    mod = obj.modifiers.new('Native rasterization', 'NODES')
    mod.node_group = tree
    fields = {s.name:s.identifier for s in tree.interface.items_tree if s.in_out=='INPUT'}

    def fixture(vertices, faces, owners):
        mesh.clear_geometry()
        mesh.from_pydata(vertices, [], faces)
        mesh.update()
        if 'b2_object' not in mesh.attributes:
            mesh.attributes.new('b2_object','INT','POINT')
        mesh.attributes['b2_object'].data.foreach_set('value',owners)

    def evaluate(yaw=0.,pitch=0.,distance=8.):
        for key,val in zip(('Yaw','Pitch','Distance'),(yaw,pitch,distance)):
            mod[fields[key]]=float(val)
        mod[fields['Active']]=1
        obj.update_tag()
        return obj.evaluated_get(bpy.context.evaluated_depsgraph_get()).data

    def inspect(output):
        in_bounds(output)
        ids = output.attributes['px_id'].data
        owner = output.attributes['b2_object'].data
        result = {}
        for face in output.polygons:
            assert len(face.vertices)==4
            idx = face.vertices[0]
            cell = ids[idx].value
            if not cell:
                continue
            assert cell not in result and 1<=cell<=px.W*px.H
            x, y, z = face.center
            row,col = divmod(cell-1,px.W)
            assert abs(x-r.X0-(col+.5)*px.DX)<1e-5
            assert abs(y-r.Y0-(row+.5)*px.DY)<1e-5
            assert abs(face.area-px.DX*px.DY)<1e-6
            result[cell] = x-r.CX, y-r.CY, z, owner[idx].value
        return result

    try:
        print('Blender',bpy.app.version_string,'grid',px.W,px.H,'pitch',px.DX,px.DY)
        square = [(-1,0,-1),(1,0,-1),(1,0,1),(-1,0,1)]
        fixture(square,[(0,1,2,3)],[1]*4)
        image = inspect(evaluate())
        assert len(image)==34*34 and all(max(abs(x),abs(y))<1.25 for x,y,_,_ in image.values())
        print('PASS square: 1,156 unique covered centers, including shared diagonal')

        # Two intersecting planes with the same center depth change order at x=0.
        # Derive the winning depth analytically for every visible sample.
        for order in ((1,2),(2,1)):
            vertices = [(2*x, x if owner==1 else -x, 2*z) for owner in order for x,_,z in square]
            fixture(vertices,[(0,1,2,3),(4,5,6,7)],[k for k in order for _ in range(4)])
            image = inspect(evaluate())
            assert len(image)>4000
            errors = []
            for x,y,z,owner in image.values():
                assert owner==(1 if x<0 else 2), (x,y,owner)
                depth = 8/(1+.5*abs(x)/r.FOCAL)
                errors.append(abs(z-(.021+.092*r.NEAR/depth)))
            assert max(errors)<1e-6
            print('PASS crossing planes', order, 'pixels',len(image),'max screen-Z error',max(errors))

        fixture([(x*8,y,z*8) for _ in range(16) for x,y,z in square],
                [tuple(range(4*k,4*k+4)) for k in range(16)], [k+1 for k in range(16) for _ in range(4)])
        output = evaluate()
        assert any(len(p.vertices)==3 for p in output.polygons) and 'px_id' not in output.attributes
        print('PASS vector fallback at 435,200 candidates')

        fixture(CORNERS,QUADS,[1]*8)
        image = inspect(evaluate(*DEFAULT))
        assert len(image)>1500
        times=[]
        yaw,pitch,distance = DEFAULT
        for i in range(46):
            start=perf_counter()
            output=evaluate(yaw+(.08 if i%2 else -.08),pitch,distance)
            count=len(output.polygons)
            elapsed=1000*(perf_counter()-start)
            assert count>1500
            if i>=6:
                times.append(elapsed)
        print('Native cube B2_Pixels, default visible cells',len(image))
        print('40 background depsgraph evaluations after 6 warmups, alternating yaw +/-0.08 rad')
        print('median %.3f ms, p95 %.3f ms' % (statistics.median(times),sorted(times)[37]))
    finally:
        bpy.data.objects.remove(obj,do_unlink=True)
        bpy.data.meshes.remove(mesh)


if __name__=='__main__':
    run()
