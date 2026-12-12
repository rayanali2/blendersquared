"""Rasterize triangles from the GN monitor using a private depth buffer."""

import bpy


def triangles(mesh):
    colors = []
    for mat in mesh.materials:
        if mat:
            colors.append(tuple(c for c in mat.diffuse_color[:3]) + (1.0,))
        else:
            colors.append((0.3, 0.4, 0.5, 1.0))
    pos = [(v.co.x / 8, v.co.y / 4.5, -v.co.z) for v in mesh.vertices]
    coords, inks = [], []
    for tri in mesh.loop_triangles:
        if tri.area > 1e-10:
            coords.extend(pos[i] for i in tri.vertices)
            inks.extend([colors[tri.material_index]] * 3)
    return coords, inks


class Screen:
    def __init__(self, scene, unit):
        self.scene = scene
        self.unit = unit
        self.frame = self.image = self.handler = None
        self.lines = []

    def update(self, panel, shapes):
        if bpy.app.background:
            return
        self.frame = triangles(panel)
        self.lines = [
            tuple(shape.xyz[i] / self.unit)
            for shape in shapes
            for edge in shape.edges
            for i in edge
        ]
        if self.handler is None:
            add = bpy.types.SpaceView3D.draw_handler_add
            self.handler = add(self.draw, (), "WINDOW", "POST_PIXEL"), add(
                self.wire, (), "WINDOW", "POST_VIEW"
            )

    def close(self):
        if self.handler:
            for h in self.handler:
                bpy.types.SpaceView3D.draw_handler_remove(h, "WINDOW")
        self.handler = self.frame = self.image = None

    def visible(self):
        return bpy.context.scene == self.scene and bpy.context.mode == "OBJECT"

    def wire(self):
        if not self.visible() or not self.lines or self.scene.b2_bridge.monitor:
            return
        import gpu
        from gpu_extras.batch import batch_for_shader

        s = gpu.shader.from_builtin("UNIFORM_COLOR")
        batch = batch_for_shader(s, "LINES", {"pos": self.lines})
        s.bind()
        s.uniform_float("color", (0.05, 0.91, 1.0, 1.0))
        batch.draw(s)

    def draw(self):
        if not self.visible() or not self.scene.b2_bridge.monitor:
            return
        import gpu
        from gpu_extras.batch import batch_for_shader
        from gpu_extras.presets import draw_texture_2d

        if self.frame:
            from mathutils import Matrix

            image = gpu.types.GPUOffScreen(1920, 1080)
            depth = gpu.state.depth_test_get()
            mask = gpu.state.depth_mask_get()
            try:
                with image.bind(), gpu.matrix.push_pop(), gpu.matrix.push_pop_projection():
                    gpu.matrix.load_identity()
                    gpu.matrix.load_projection_matrix(Matrix.Identity(4))
                    gpu.state.depth_test_set("LESS_EQUAL")
                    gpu.state.depth_mask_set(True)
                    gpu.state.active_framebuffer_get().clear(color=(0, 0, 0, 1), depth=1)
                    shader = gpu.shader.from_builtin("SMOOTH_COLOR")
                    batch = batch_for_shader(
                        shader, "TRIS", {"pos": self.frame[0], "color": self.frame[1]}
                    )
                    shader.bind()
                    batch.draw(shader)
            finally:
                gpu.state.depth_mask_set(mask)
                gpu.state.depth_test_set(depth)
            self.image = image
            self.frame = None
        r = bpy.context.region
        right = next(
            (a.width for a in bpy.context.area.regions if a.type == "UI" and a.width > 5), 0
        )
        left = next(
            (a.width for a in bpy.context.area.regions if a.type == "TOOLS" and a.width > 5), 0
        )
        w = r.width - right - left
        width = min(w - 24, (r.height - 92) * 16 / 9)
        if width > 80:
            h = width * 9 / 16
            draw_texture_2d(
                self.image.texture_color, ((w - width) / 2 + left, (r.height - h) / 2), width, h
            )
