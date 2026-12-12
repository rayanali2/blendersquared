"""Build-time solids and static UI meshes. Runtime data belongs to B2_Display."""

from math import cos, sin, pi, hypot

import bpy


def material(code):
    """Flat Workbench color matched to emission under Standard."""
    name = "B2 • " + code
    if name in bpy.data.materials:
        return bpy.data.materials[name]
    m = bpy.data.materials.new(name)
    rgb = [v / 255 for v in bytes.fromhex(code)]
    color = tuple(c / 12.92 if c <= 0.04045 else ((c + 0.055) / 1.055) ** 2.4 for c in rgb) + (1,)
    m.diffuse_color = color
    m.use_nodes = True
    tree = m.node_tree
    tree.nodes.clear()
    out = tree.nodes.new("ShaderNodeOutputMaterial")
    out.location.x = 260
    emit = tree.nodes.new("ShaderNodeEmission")
    emit.inputs["Color"].default_value = color
    tree.links.new(emit.outputs[0], out.inputs[0])
    return m


def rounded(x, y, w, h, r, n=6):
    """CCW perimeter with a predictable number of vertices per corner."""
    if r <= 0:
        return [(x + i * w / 2, y + j * h / 2) for i, j in ((1, 1), (-1, 1), (-1, -1), (1, -1))]
    r = min(r, w * 0.4999, h * 0.4999)
    return [
        (x + i * (w / 2 - r) + r * cos(a), y + j * (h / 2 - r) + r * sin(a))
        for k, (i, j) in enumerate(((1, 1), (-1, 1), (-1, -1), (1, -1)))
        for a in ((k + t / n) * pi / 2 for t in range(n + 1))
    ]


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
        self.flat(
            color,
            z,
            (
                (x + radius * cos(a), y + radius * sin(a))
                for a in (2 * pi * k / n for k in range(n))
            ),
        )

    def stroke(self, color, z, w, xy, caps=True):
        for (x, y), (u, v) in zip(xy, xy[1:]):
            dx, dy = u - x, v - y
            r = w / (2 * hypot(dx, dy))
            a, b = -dy * r, dx * r
            self.flat(color, z, [(x - a, y - b), (u - a, v - b), (u + a, v + b), (x + a, y + b)])
        if caps:
            for x, y in xy:
                self.dot(color, z, x, y, w / 2, 10)

    def label(self, s, x, y, size, color, align="LEFT", z=0.18, spacing=1.0):
        self.type.append((s, x, y, size, color, align, z, spacing))

    def lettering(self, collection):
        fonts = []
        for s, x, y, size, color, align, z, space in self.type:
            f = bpy.data.curves.new("B2 glyphs", "FONT")
            f.align_x = align
            f.align_y = "CENTER"
            f.size = size
            f.resolution_u = 4
            f.space_character = space
            f.body = s
            obj = bpy.data.objects.new("B2 glyphs", f)
            collection.objects.link(obj)
            fonts.append((obj, color, x, y, z))
        dg = bpy.context.evaluated_depsgraph_get()
        for obj, color, x, y, z in fonts:
            evaluated = obj.evaluated_get(dg)
            mesh = evaluated.to_mesh()
            # Bfont tessellation sometimes produces collinear filler triangles.
            faces = [tuple(p.vertices) for p in mesh.polygons if p.area > 1e-9]
            used = sorted({i for face in faces for i in face})
            index = dict(
                zip(
                    used,
                    self.vertices(
                        (mesh.vertices[i].co.x + x, mesh.vertices[i].co.y + y, z) for i in used
                    ),
                )
            )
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
        mesh.polygons.foreach_set("material_index", self.indices)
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
                m.face(color, (last[i - 1], last[i], ring[i], ring[i - 1]))
        last = ring
    m.face(lid, last)


def monitor(collection):
    # Rings run back to front, then turn inwards around the recessed display.
    m = Mesh()
    loft(
        m,
        [
            (None, -1.06, 15.90, 8.93, 0.52, -0.06),
            ("2D3642", -1.01, 16.20, 9.23, 0.46, -0.06),
            ("3B4551", -0.91, 16.49, 9.52, 0.41, -0.06),
            ("485564", -0.73, 16.75, 9.78, 0.37, -0.06),
            ("5B6878", -0.57, 16.85, 9.88, 0.37, -0.06),
            ("647285", 0.03, 16.85, 9.88, 0.37, -0.06),
            ("A4B1BE", 0.09, 16.80, 9.83, 0.35, -0.06),
            ("59626F", 0.12, 16.73, 9.76, 0.32, -0.06),
            ("11161C", 0.13, 16.67, 9.70, 0.30, -0.06),
            ("20252D", 0.16, 16.61, 9.64, 0.27, -0.06),
            ("10141A", 0.16, 16.11, 9.11, 0.05, 0),
            ("05070A", -0.02, 16.01, 9.01, 0.02, 0),
        ],
        "07090C",
        "353E48",
    )
    # Flush indicator, center badge, inset rear heat vents.
    m.rect("303942", 0.169, 7.72, -4.688, 0.26, 0.082, 0.04)
    m.rect("83E3CD", 0.174, 7.72, -4.688, 0.17, 0.033, 0.016)
    m.label("B L E N D E R", -0.068, -4.69, 0.186, "8994A2", "CENTER")
    m.label("2", 0.60, -4.638, 0.123, "8994A2", "CENTER")
    for i in range(-25, 26):
        m.rect("17212A", -1.069, i * 0.228, 3.7, 0.095, 0.58, 0.046)
    m.finish("Monitor • machined chassis", collection)

    m = Mesh()
    loft(
        m,
        [
            (None, -1.64, 3.17, 2.60, 0.40, -1.25),
            ("435163", -1.57, 3.38, 2.82, 0.42, -1.25),
            ("202933", -1.20, 3.38, 2.82, 0.42, -1.25),
            ("2F3946", -0.99, 3.50, 2.94, 0.47, -1.25),
        ],
        "151B25",
        "333E4A",
    )
    loft(
        m,
        [
            (None, -6.36, 2.26, 1.04, 0.16, 1.20),
            ("B1BDC9", -6.26, 1.98, 0.86, 0.13, 1.20),
            ("8E9CAC", -6.16, 1.90, 0.80, 0.12, 1.20),
            ("728399", -4.97, 1.64, 0.69, 0.10, 1.54),
            ("536379", -2.38, 1.64, 0.69, 0.10, 1.54),
            ("39495F", -2.28, 1.55, 0.60, 0.08, 1.54),
        ],
        "435366",
        "536379",
        True,
    )
    loft(
        m,
        [
            (None, -6.58, 5.67, 3.35, 0.33, 0.65),
            ("1A212A", -6.52, 5.67, 3.35, 0.33, 0.65),
            ("546173", -6.51, 5.98, 3.53, 0.38, 0.65),
            ("8A98AA", -6.39, 5.98, 3.53, 0.38, 0.65),
            ("C2CDDA", -6.35, 5.93, 3.50, 0.35, 0.65),
            ("A4B0C2", -6.30, 5.75, 3.44, 0.34, 0.65),
        ],
        "8898AD",
        "232C37",
        True,
    )
    m.finish("Monitor • hinged pedestal", collection)


TEXT, MUTED, ORANGE = "E9EEF6", "AAB6C6", "FFAA58"
BLUE, MINT, RED = "84BCFF", "83E3CD", "FF888A"
PANEL, LINE, BAR = "252A31", "151A20", "20252C"


def icon(m, cmd, x, y, color):
    """Line icons on a normalized 20-unit square."""
    k = 0.014

    def line(*points, width=1.9):
        m.stroke(color, 0.172, k * width, [(x + a * k, y + b * k) for a, b in points])

    def oval(rx, ry, start=0, end=360):
        angles = [(start + (end - start) * i / 24) * pi / 180 for i in range(25)]
        line(*((rx * cos(a), ry * sin(a)) for a in angles))

    if cmd in (2, 8):
        if cmd == 8:
            m.flat(
                color, 0.17, [(x + k * a, y + k * b) for a, b in [(0, 10), (-9, 5), (0, 0), (9, 5)]]
            )
        line((0, 10), (-9, 5), (-9, -5), (0, -10), (9, -5), (9, 5), (0, 10))
        line((-9, 5), (0, 0), (9, 5))
        line((0, 0), (0, -10))
        if cmd == 8:
            line((-9, -1), (0, -6), (9, -1))
    elif cmd == 20:
        oval(10, 10)
        oval(4, 10)
        line((-10, 0), (10, 0))
    elif cmd == 19:
        line((-4, 4), (-4, -9), (9, -9), (9, 4), (-4, 4))
        line((-7, -4), (-9, -4), (-9, 9), (4, 9), (4, 7))
    elif cmd in (5, 17):
        s = 1 if cmd == 5 else -1
        line((-10 * s, 0), (10 * s, 0))
        line((3 * s, 7), (10 * s, 0), (3 * s, -7))
    elif cmd in (6, 1):
        if cmd == 6:
            oval(9, 9, 82, 386)
            line((3, 2), (8, 5), (11, 0))
        else:
            oval(9, 9, -174, 94)
            line((-12, 5), (-9, -1), (-3, 3))
    elif cmd in (7, 18):
        for s in (-1, 1):
            line((s * 2, s * 2), (s * 9, s * 9))
            t = 9 if cmd == 7 else 2
            d = -6 if cmd == 7 else 6
            line((s * t, s * (t + d)), (s * t, s * t), (s * (t + d), s * t))
    elif cmd == 9:
        line((-9, 9), (-9, -9), (9, -9), (9, 9), (-9, 9))
        line((-9, 0), (9, 0))
        line((0, 9), (0, -9))
    elif cmd == 10:
        line((-7, 4), (-6, -9), (6, -9), (7, 4))
        line((-9, 6), (9, 6))
        line((-3, 9), (3, 9))
        for i in (-2, 2):
            line((i, 2), (i, -5))
    elif cmd in (11, 13, 15, 16):
        s = 1 if cmd in (11, 15) else -1
        if cmd in (11, 13):
            line((-5 * s, 8), (4 * s, 0), (-5 * s, -8), width=2.5)
        else:
            line((-8, -5 * s), (0, 4 * s), (8, -5 * s), width=2.5)
    elif cmd in (12, 14):
        line((-8, 0), (8, 0), width=2.5)
        if cmd == 12:
            line((0, -8), (0, 8), width=2.5)
    else:
        raise ValueError(cmd)
