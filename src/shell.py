"""Build-time solids and static UI meshes. Runtime data belongs to B2_Display."""
import json
from math import cos, sin, pi, hypot
from pathlib import Path

import bpy


def material(code):
    """Flat Workbench color matched to emission under Standard."""
    name = 'B2 • ' + code
    if name in bpy.data.materials:
        return bpy.data.materials[name]
    m = bpy.data.materials.new(name)
    rgb = [v / 255 for v in bytes.fromhex(code)]
    color = tuple(c / 12.92 if c <= .04045 else ((c + .055) / 1.055) ** 2.4
                  for c in rgb) + (1,)
    m.diffuse_color = color
    m.use_nodes = True
    tree = m.node_tree
    tree.nodes.clear()
    out = tree.nodes.new('ShaderNodeOutputMaterial')
    out.location.x = 260
    emit = tree.nodes.new('ShaderNodeEmission')
    emit.inputs['Color'].default_value = color
    tree.links.new(emit.outputs[0], out.inputs[0])
    return m


def rounded(x, y, w, h, r, n=6):
    """CCW perimeter with a predictable number of vertices per corner."""
    if r <= 0:
        return [(x + i*w/2, y + j*h/2) for i, j in ((1,1),(-1,1),(-1,-1),(1,-1))]
    r = min(r, w*.4999, h*.4999)
    return [(x + i*(w/2-r) + r*cos(a), y + j*(h/2-r) + r*sin(a))
            for k, (i, j) in enumerate(((1,1),(-1,1),(-1,-1),(1,-1)))
            for a in ((k + t/n)*pi/2 for t in range(n+1))]


class Mesh:
    """Batch geometry by role so static glyphs don't fill the host outliner."""
    def __init__(self):
        self.verts = []
        self.faces = []
        self.colors = {}
        self.indices = []
        self.type = []

    def vertices(self, points):
        start = len(self.verts)
        self.verts.extend(points)
        return tuple(range(start, len(self.verts)))

    def face(self, color, indices):
        self.faces.append(indices)
        self.indices.append(self.colors.setdefault(color, len(self.colors)))

    def flat(self, color, z, xy):
        self.face(color, self.vertices((x, y, z) for x, y in xy))

    def rect(self, color, z, x, y, w, h, r=0):
        self.flat(color, z, rounded(x, y, w, h, r))

    def dot(self, color, z, x, y, radius, n=20):
        self.flat(color, z, ((x+radius*cos(a), y+radius*sin(a))
                             for a in (2*pi*k/n for k in range(n))))

    def stroke(self, color, z, w, xy, caps=True):
        for (x, y), (u, v) in zip(xy, xy[1:]):
            dx, dy = u-x, v-y
            r = w/(2*hypot(dx, dy))
            a, b = -dy*r, dx*r
            self.flat(color, z, [(x-a, y-b), (u-a, v-b), (u+a, v+b), (x+a, y+b)])
        if caps:
            for x, y in xy:
                self.dot(color, z, x, y, w/2, 10)

    def label(self, s, x, y, size, color, align='LEFT', z=.18, spacing=1.):
        self.type.append((s, x, y, size, color, align, z, spacing))

    def lettering(self, collection):
        fonts = []
        for s, x, y, size, color, align, z, space in self.type:
            f = bpy.data.curves.new('B2 glyphs', 'FONT')
            f.align_x = align
            f.align_y = 'CENTER'
            f.size = size
            f.resolution_u = 4
            f.space_character = space
            f.body = s
            obj = bpy.data.objects.new('B2 glyphs', f)
            collection.objects.link(obj)
            fonts.append((obj, color, x, y, z))
        dg = bpy.context.evaluated_depsgraph_get()
        for obj, color, x, y, z in fonts:
            evaluated = obj.evaluated_get(dg)
            mesh = evaluated.to_mesh()
            # Bfont tessellation sometimes produces collinear filler triangles.
            faces = [tuple(p.vertices) for p in mesh.polygons if p.area > 1e-9]
            used = sorted({i for face in faces for i in face})
            index = dict(zip(used, self.vertices(
                (mesh.vertices[i].co.x+x, mesh.vertices[i].co.y+y, z) for i in used)))
            for face in faces:
                self.face(color, tuple(index[i] for i in face))
            evaluated.to_mesh_clear()
        for obj, *_ in fonts:
            f = obj.data
            bpy.data.objects.remove(obj, do_unlink=True)
            bpy.data.curves.remove(f)

    def finish(self, name, collection):
        if self.type:
            self.lettering(collection)
        mesh = bpy.data.meshes.new(name)
        mesh.from_pydata(self.verts, [], self.faces)
        for code in self.colors:
            mesh.materials.append(material(code))
        mesh.polygons.foreach_set('material_index', self.indices)
        mesh.update()
        obj = bpy.data.objects.new(name, mesh)
        collection.objects.link(obj)
        obj.hide_select = True
        return obj


def loft(m, rings, lid, base, vertical=False):
    """Join rounded rectangular sections into one bevelled solid."""
    last = None
    for color, depth, w, h, r, offset in rings:
        xy = rounded(0, offset, w, h, r, n=10)
        if vertical:
            ring = m.vertices((x, depth, -y) for x, y in xy)
        else:
            ring = m.vertices((x, y, depth) for x, y in xy)
        if last is None:
            m.face(base, ring[::-1])
        else:
            for i in range(len(ring)):
                m.face(color, (last[i-1], last[i], ring[i], ring[i-1]))
        last = ring
    m.face(lid, last)


def monitor(collection):
    # Rings run back to front, then turn inwards around the recessed display.
    m = Mesh()
    loft(m, [
        (None,     -1.06, 15.90, 8.93, .52, -.06),
        ('2D3642', -1.01, 16.20, 9.23, .46, -.06),
        ('3B4551',  -.91, 16.49, 9.52, .41, -.06),
        ('485564',  -.73, 16.75, 9.78, .37, -.06),
        ('5B6878',  -.57, 16.85, 9.88, .37, -.06),
        ('647285',   .03, 16.85, 9.88, .37, -.06),
        ('A4B1BE',   .09, 16.80, 9.83, .35, -.06),
        ('59626F',   .12, 16.73, 9.76, .32, -.06),
        ('11161C',   .13, 16.67, 9.70, .30, -.06),
        ('20252D',   .16, 16.61, 9.64, .27, -.06),
        ('10141A',   .16, 16.11, 9.11, .05,    0),
        ('05070A',  -.02, 16.01, 9.01, .02,    0),
    ], '07090C', '353E48')
    # Flush indicator, center badge, inset rear heat vents.
    m.rect('303942', .169, 7.72, -4.688, .26, .082, .04)
    m.rect('83E3CD', .174, 7.72, -4.688, .17, .033, .016)
    m.label('B L E N D E R', -.068, -4.69, .186, '8994A2', 'CENTER')
    m.label('2', .60, -4.638, .123, '8994A2', 'CENTER')
    for i in range(-25, 26):
        m.rect('17212A', -1.069, i*.228, 3.7, .095, .58, .046)
    m.finish('Monitor • machined chassis', collection)

    m = Mesh()
    loft(m, [
        (None,     -1.64, 3.17, 2.60, .40, -1.25),
        ('435163', -1.57, 3.38, 2.82, .42, -1.25),
        ('202933', -1.20, 3.38, 2.82, .42, -1.25),
        ('2F3946',  -.99, 3.50, 2.94, .47, -1.25),
    ], '151B25', '333E4A')
    loft(m, [
        (None,     -6.36, 2.26, 1.04, .16, 1.20),
        ('B1BDC9', -6.26, 1.98,  .86, .13, 1.20),
        ('8E9CAC', -6.16, 1.90,  .80, .12, 1.20),
        ('728399', -4.97, 1.64,  .69, .10, 1.54),
        ('536379', -2.38, 1.64,  .69, .10, 1.54),
        ('39495F', -2.28, 1.55,  .60, .08, 1.54),
    ], '435366', '536379', True)
    loft(m, [
        (None,     -6.58, 5.67, 3.35, .33, .65),
        ('1A212A', -6.52, 5.67, 3.35, .33, .65),
        ('546173', -6.51, 5.98, 3.53, .38, .65),
        ('8A98AA', -6.39, 5.98, 3.53, .38, .65),
        ('C2CDDA', -6.35, 5.93, 3.50, .35, .65),
        ('A4B0C2', -6.30, 5.75, 3.44, .34, .65),
    ], '8898AD', '232C37', True)
    m.finish('Monitor • hinged pedestal', collection)


TEXT, MUTED, ORANGE = 'E9EEF6', 'AAB6C6', 'FFAA58'
BLUE, MINT, RED = '84BCFF', '83E3CD', 'FF888A'
PANEL, LINE, BAR = '252A31', '151A20', '20252C'


def icon(m, cmd, x, y, color):
    """Line icons on a normalized 20-unit square."""
    k = .014
    def line(*points, width=1.9):
        m.stroke(color, .172, k*width, [(x+a*k, y+b*k) for a, b in points])
    def oval(rx, ry, start=0, end=360):
        angles = [(start+(end-start)*i/24)*pi/180 for i in range(25)]
        line(*((rx*cos(a), ry*sin(a)) for a in angles))
    if cmd in (2, 8):
        if cmd == 8:
            m.flat(color, .17, [(x+k*a,y+k*b) for a,b in [(0,10),(-9,5),(0,0),(9,5)]])
        line((0,10),(-9,5),(-9,-5),(0,-10),(9,-5),(9,5),(0,10))
        line((-9,5),(0,0),(9,5))
        line((0,0),(0,-10))
        if cmd == 8:
            line((-9,-1),(0,-6),(9,-1))
    elif cmd == 20:
        oval(10,10)
        oval(4,10)
        line((-10,0),(10,0))
    elif cmd == 19:
        line((-4,4),(-4,-9),(9,-9),(9,4),(-4,4))
        line((-7,-4),(-9,-4),(-9,9),(4,9),(4,7))
    elif cmd in (5, 17):
        s = 1 if cmd == 5 else -1
        line((-10*s,0),(10*s,0))
        line((3*s,7),(10*s,0),(3*s,-7))
    elif cmd in (6, 1):
        if cmd == 6:
            oval(9,9,82,386)
            line((3,2),(8,5),(11,0))
        else:
            oval(9,9,-174,94)
            line((-12,5),(-9,-1),(-3,3))
    elif cmd in (7, 18):
        for s in (-1,1):
            line((s*2,s*2),(s*9,s*9))
            t = 9 if cmd == 7 else 2
            d = -6 if cmd == 7 else 6
            line((s*t,s*(t+d)),(s*t,s*t),(s*(t+d),s*t))
    elif cmd == 9:
        line((-9,9),(-9,-9),(9,-9),(9,9),(-9,9))
        line((-9,0),(9,0))
        line((0,9),(0,-9))
    elif cmd == 10:
        line((-7,4),(-6,-9),(6,-9),(7,4))
        line((-9,6),(9,6))
        line((-3,9),(3,9))
        for i in (-2,2):
            line((i,2),(i,-5))
    elif cmd in (11,13,15,16):
        s = 1 if cmd in (11,15) else -1
        if cmd in (11,13):
            line((-5*s,8),(4*s,0),(-5*s,-8),width=2.5)
        else:
            line((-8,-5*s),(0,4*s),(8,-5*s),width=2.5)
    elif cmd in (12,14):
        line((-8,0),(8,0),width=2.5)
        if cmd == 12:
            line((0,-8),(0,8),width=2.5)
    else:
        raise ValueError(cmd)


def button(m, cmd, label, x, y, w, h):
    if cmd in (21,22,23):
        m.dot((RED,'9CDC8B',BLUE)[cmd-21],.16,x,y,.16,28)
        m.label(label[-1],x,y,.245,BAR,'CENTER')
        return
    if cmd==24:
        m.rect('39424D',.16,x,y,w,h,.075)
        m.label('+ Plane',x,y,.302,TEXT,'CENTER')
        return
    left = x - w/2
    is_view = cmd in (11,12,13,14,15,16)
    color = {2: ORANGE, 20: ORANGE, 19: ORANGE, 8: MINT, 9: MINT,
             10: RED, 1: MUTED}.get(cmd, BLUE)
    bg = {2:'524031', 20:'524031', 10:'453336'}.get(cmd, '343C47')
    m.rect('47515D', .15, x, y, w, h, .076)
    m.rect(bg, .16, x, y-.006, w-.022, h-.03, .067)
    if is_view:
        icon(m, cmd, x+.46, y, BLUE)
        m.label(label.split()[0], x-.16, y, .308, TEXT, 'CENTER')
    else:
        icon(m, cmd, left+.284, y, color)
        # Primitive actions add geometry. An explicit plus sign clarifies intent.
        if cmd in (2, 20):
            label = 'Add ' + label
        m.label(label, left+.555, y, .291 if cmd in (2,20) else .315, TEXT)


def header(m):
    m.rect(BAR, .14, 0, 4.125, 16, .75)
    m.rect(LINE, .15, 0, 3.762, 16, .024)
    # Three nested, offset corner strokes form a small isometric app mark.
    x, y = -7.56, 4.125
    m.flat('FFB673', .16, [(x-.23,y+.116),(x,y),(x+.23,y+.116),(x,y+.238)])
    m.flat('F08838', .16, [(x-.23,y+.08),(x-.23,y-.111),(x-.02,y-.235),(x-.02,y-.025)])
    m.flat('FFD29A', .16, [(x+.02,y-.025),(x+.02,y-.235),(x+.23,y-.111),(x+.23,y+.08)])
    m.label('Blender²', -7.16, y-.006, .395, TEXT)
    m.rect('434C57', .15, -5.60, y, .018, .39)
    m.label('Modeling', -4.60, y, .328, TEXT, 'CENTER')
    m.rect(ORANGE, .16, -4.60, 3.786, 1.77, .048, .02)
    m.rect('434C57', .15, -3.60, y, .018, .39)
    m.label('Perspective', -3.29, y, .312, MUTED)
    m.label('Move',2.47,y,.29,MUTED,'CENTER')
    m.rect('434C57', .15, 1.86, y, .018, .39)
    m.rect('434C57', .15, 4.6, y, .018, .39)
    for sign in (-1, 1):
        m.stroke(MINT,.16,.024,[(5.02,y+.115*sign),(5.27,y)])
        m.dot(MINT,.17,5.02,y+.115*sign,.060)
    m.dot(MINT,.17,5.27,y,.065)
    m.label('Geometry Nodes', 5.49, y, .306, TEXT)


def panels(m):
    m.rect(PANEL, .14, -6.8, 0, 2.4, 7.5)
    m.rect(PANEL, .14, 6.3, 0, 3.4, 7.5)
    for x in (-5.615, 4.615):
        m.rect(LINE, .15, x, 0, .03, 7.5)
    for label, y, height in [('Scene Collection',3.407,.55), ('Mesh Statistics',-.463,.47)]:
        m.rect('303640', .15, 6.318, y, 3.364, height)
        m.stroke(MUTED,.17,.026,[(4.865,y+.040),(4.938,y-.040),(5.011,y+.040)])
        m.label(label, 5.153, y, .304, TEXT)
    for y in (3.108,-.222,-.713):
        m.rect(LINE, .16, 6.3, y, 3.4, .025)
    for i, label in enumerate(('Active ID','Vertices','Edges','Faces','Face index','Objects')):
        y = -.95-i*.45
        m.label(label, 4.92, y, .278, ORANGE if i==0 else MUTED)
    m.rect('39424D', .15, 6.3, -1.177, 2.85, .014)
    m.rect('39424D', .15, 6.3, -2.524, 2.85, .014)
    m.rect(BAR, .14, 0, -4.125, 16, .75)
    m.rect(LINE, .15, 0, -3.762, 16, .024)
    m.rect('485465', .16, -7.512, -4.125, .56, .42, .07)
    m.label('F3', -7.512, -4.125, .297, TEXT, 'CENTER')
    m.label('B2 Click', -7.075, -4.125, .308, ORANGE)
    m.flat(TEXT, .16, [(4.967,-3.932),(5.049,-4.30),(5.12,-4.171),(5.268,-4.157)])
    m.stroke(TEXT,.17,.051,[(5.079,-4.124),(5.202,-4.30)])
    m.label('Pick face in view', 5.415, -4.125, .298, TEXT)


def build():
    root = Path(__file__).resolve().parents[1]
    layout = json.loads((root/'config'/'ui_layout.json').read_text())
    collection = bpy.data.collections.new('B2 • Display hardware')
    bpy.context.scene.collection.children.link(collection)
    monitor(collection)
    m = Mesh()
    m.rect('383D45', 0, 0, 0, 16, 9)
    header(m)
    panels(m)
    for spec in layout:
        button(m, **spec)
    m.finish('Screen • frame and controls', collection)
